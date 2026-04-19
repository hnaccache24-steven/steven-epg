from flask import Flask, jsonify, request
from flask_cors import CORS
import requests
from datetime import datetime, timedelta

app = Flask(__name__)
CORS(app)

EPG_BASE = "https://epg.best/api"

# Cache des IDs de chaînes (chargé au démarrage)
_channels_cache = {}

def load_channels():
    """Charge la liste des chaînes depuis epg.best et filtre sur la France"""
    global _channels_cache
    try:
        resp = requests.get(f"{EPG_BASE}/channels", timeout=15)
        data = resp.json()
        # data est un dict pays -> liste de chaînes
        # On cherche la France
        fr_channels = data.get("France", data.get("fr", []))
        if not fr_channels:
            # Parfois c'est une liste plate avec un champ country
            all_ch = data if isinstance(data, list) else []
            fr_channels = [c for c in all_ch if c.get("country", "").lower() in ("fr", "france")]
        
        for ch in fr_channels:
            tvg_id = ch.get("tvg_id") or ch.get("id") or ""
            name = ch.get("name") or ch.get("channel_name") or ""
            if tvg_id and name:
                _channels_cache[name.lower()] = tvg_id
        return True
    except Exception as e:
        print(f"Erreur chargement chaînes: {e}")
        return False

@app.route("/")
def index():
    return jsonify({"status": "Steven EPG proxy OK", "chaines_cachees": len(_channels_cache)})

@app.route("/debug/channels")
def debug_channels():
    """Retourne les données brutes de l'API epg.best pour debug"""
    try:
        resp = requests.get(f"{EPG_BASE}/channels", timeout=15)
        return jsonify(resp.json())
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/debug/programmes")
def debug_programmes():
    """Test brut de l'API programmes"""
    try:
        date = request.args.get("date", datetime.now().strftime("%Y-%m-%d"))
        channel = request.args.get("channel", "TF1.fr")
        resp = requests.get(
            f"{EPG_BASE}/programmes",
            params={"date": date, "channels[]": channel, "per_page": 5},
            timeout=15
        )
        return jsonify(resp.json())
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/programmes")
def programmes():
    date = request.args.get("date", datetime.now().strftime("%Y-%m-%d"))
    chaines_param = request.args.get("chaines", "")
    categorie = request.args.get("categorie", "").lower()

    # Mapping nom FR → IDs epg.best (IDs confirmés)
    CHAINES_MAP = {
        "TF1":              "TF1.fr",
        "France 2":         "France2.fr",
        "France 3":         "France3.fr",
        "Canal+":           "CanalPlus.fr",
        "France 5":         "France5.fr",
        "M6":               "M6.fr",
        "Arte":             "Arte.fr",
        "C8":               "C8.fr",
        "W9":               "W9.fr",
        "TMC":              "TMC.fr",
        "TFX":              "TFX.fr",
        "France 4":         "France4.fr",
        "CStar":            "CStar.fr",
        "Gulli":            "Gulli.fr",
        "BFM TV":           "BFMTV.fr",
        "CNews":            "CNews.fr",
        "TF1 Séries Films": "TF1SeriesFilms.fr",
        "RMC Story":        "RMCStory.fr",
        "RMC Découverte":   "RMCDecouverte.fr",
        "L'Équipe":         "LEquipe.fr",
        "6ter":             "6ter.fr",
        "France 24":        "France24.fr",
        "TV5 Monde":        "TV5Monde.fr",
        "Paris Première":   "ParisPremiere.fr",
        "OCS":              "OCS.fr",
        "TCM Cinéma":       "TCMCinema.fr",
        "Ciné+ Premier":    "CinePlusPremier.fr",
        "Ciné+ Classic":    "CinePlusClassic.fr",
        "Canal+ Cinéma":    "CanalPlusCinema.fr",
        "Canal+ Séries":    "CanalPlusSeries.fr",
        "Comédie+":         "ComediePlus.fr",
        "Disney Channel":   "DisneyChannel.fr",
    }

    if chaines_param:
        noms = [c.strip() for c in chaines_param.split(",")]
        chaines_ids = [CHAINES_MAP[n] for n in noms if n in CHAINES_MAP]
    else:
        if categorie == "film":
            chaines_ids = [
                "TF1.fr", "France2.fr", "M6.fr", "Arte.fr", "Canal+.fr",
                "TCMCinema.fr", "CinePlusPremier.fr", "CinePlusClassic.fr",
                "OCS.fr", "TF1SeriesFilms.fr", "CanalPlusCinema.fr"
            ]
        else:
            chaines_ids = [
                "TF1.fr", "France2.fr", "France3.fr", "M6.fr", "Arte.fr",
                "Canal+.fr", "C8.fr", "W9.fr", "TMC.fr", "France5.fr"
            ]

    # Appel epg.best — un channel à la fois pour éviter les bugs de paramètres multiples
    resultats = {}
    for cid in chaines_ids[:10]:  # max 10 chaînes
        try:
            resp = requests.get(
                f"{EPG_BASE}/programmes",
                params={"date": date, "channels[]": cid, "per_page": 20},
                timeout=10
            )
            data = resp.json()
            programmes_data = data.get("data", {})
            
            for chaine_id, emissions in programmes_data.items():
                nom_chaine = next((k for k, v in CHAINES_MAP.items() if v == chaine_id), chaine_id)
                filtrees = []
                for em in emissions:
                    cat = (em.get("category") or "").lower()
                    if categorie == "film" and "film" not in cat and "movie" not in cat and "cinema" not in cat:
                        continue
                    filtrees.append({
                        "titre":     em.get("title", ""),
                        "debut":     em.get("start_utc"),
                        "fin":       em.get("stop_utc"),
                        "desc":      em.get("desc", ""),
                        "categorie": em.get("category", ""),
                    })
                if filtrees:
                    resultats[nom_chaine] = filtrees
        except Exception as e:
            print(f"Erreur pour {cid}: {e}")
            continue

    return jsonify({"date": date, "programmes": resultats})

@app.route("/chaines")
def chaines():
    return jsonify({"chaines": list({
        "TF1", "France 2", "France 3", "Canal+", "M6", "Arte",
        "C8", "W9", "TMC", "France 5", "OCS", "TCM Cinéma",
        "Ciné+ Premier", "Ciné+ Classic", "Canal+ Cinéma"
    })})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
