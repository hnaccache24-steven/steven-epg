from flask import Flask, jsonify, request
from flask_cors import CORS
import requests
from datetime import datetime

app = Flask(__name__)
CORS(app)  # Autorise les appels depuis n'importe quel navigateur

EPG_BASE = "https://epg.best/api"

# Chaînes françaises disponibles (nom affiché → ID epg.best)
CHAINES_FR = {
    "TF1":              "TF1.fr",
    "France 2":         "France2.fr",
    "France 3":         "France3.fr",
    "Canal+":           "CanalPlus.fr",
    "France 5":         "France5.fr",
    "M6":               "M6.fr",
    "Arte":             "ARTE.fr",
    "C8":               "C8.fr",
    "W9":               "W9.fr",
    "TMC":              "TMC.fr",
    "TFX":              "TFX.fr",
    "TF1 Séries Films": "TF1SeriesFilms.fr",
    "France 4":         "France4.fr",
    "CStar":            "CStar.fr",
    "Gulli":            "Gulli.fr",
    "France 24":        "France24French.fr",
    "BFM TV":           "BFMTV.fr",
    "CNews":            "CNews.fr",
    "OCS":              "OCS.fr",
    "TCM Cinéma":       "TCMCinema.fr",
    "Ciné+ Premier":    "CinePlusPremier.fr",
    "Ciné+ Classic":    "CinePlusClassic.fr",
    "Canal+ Cinéma":    "CanalPlusCinema.fr",
    "Canal+ Séries":    "CanalPlusSeries.fr",
    "Comédie+":         "ComediePlus.fr",
    "Série Club":       "SerieClub.fr",
    "RMC Story":        "RMCStory.fr",
    "RMC Découverte":   "RMCDecouverte.fr",
    "6ter":             "6ter.fr",
    "L'Équipe":         "LEquipe.fr",
    "Paris Première":   "ParisPremiere.fr",
    "Planète+":         "PlanetePlus.fr",
    "Voyage":           "Voyage.fr",
    "Animaux":          "Animaux.fr",
    "Ushuaïa TV":       "UshuaiaTV.fr",
    "Disney Channel":   "DisneyChannel.fr",
    "Cartoon Network":  "CartoonNetwork.fr",
    "Nickelodeon":      "Nickelodeon.fr",
}

@app.route("/")
def index():
    return jsonify({"status": "Steven EPG proxy OK", "chaines": len(CHAINES_FR)})

@app.route("/programmes")
def programmes():
    """
    Retourne les programmes d'une ou plusieurs chaînes pour une date donnée.
    Params:
      - date (optionnel) : YYYY-MM-DD, défaut = aujourd'hui
      - chaines (optionnel) : liste séparée par virgules ex: TF1,M6,Canal+
                              défaut = toutes les chaînes
      - categorie (optionnel) : "film" pour ne retourner que les films
    """
    date = request.args.get("date", datetime.now().strftime("%Y-%m-%d"))
    chaines_param = request.args.get("chaines", "")
    categorie = request.args.get("categorie", "").lower()

    # Sélection des chaînes
    if chaines_param:
        noms = [c.strip() for c in chaines_param.split(",")]
        chaines_ids = [CHAINES_FR[n] for n in noms if n in CHAINES_FR]
    else:
        chaines_ids = list(CHAINES_FR.values())

    if not chaines_ids:
        return jsonify({"error": "Aucune chaîne valide trouvée"}), 400

    # Appel epg.best
    try:
        params = {"date": date, "per_page": 100}
        for cid in chaines_ids:
            params.setdefault("channels[]", [])
            if isinstance(params["channels[]"], list):
                params["channels[]"].append(cid)

        resp = requests.get(f"{EPG_BASE}/programmes", params=params, timeout=10)
        data = resp.json()
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    # Filtrage par catégorie si demandé
    resultats = {}
    programmes_data = data.get("data", {})

    for chaine_id, emissions in programmes_data.items():
        # Retrouver le nom lisible
        nom_chaine = next((k for k, v in CHAINES_FR.items() if v == chaine_id), chaine_id)
        filtrees = []
        for em in emissions:
            if categorie == "film" and "film" not in (em.get("category", "") or "").lower() and "movie" not in (em.get("category", "") or "").lower():
                continue
            filtrees.append({
                "titre":    em.get("title", ""),
                "debut":    em.get("start_utc"),
                "fin":      em.get("stop_utc"),
                "desc":     em.get("desc", ""),
                "categorie": em.get("category", ""),
            })
        if filtrees:
            resultats[nom_chaine] = filtrees

    return jsonify({"date": date, "programmes": resultats})

@app.route("/chaines")
def chaines():
    return jsonify({"chaines": list(CHAINES_FR.keys())})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
