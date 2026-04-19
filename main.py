from flask import Flask, jsonify, request
from flask_cors import CORS
import requests
from datetime import datetime, timedelta
import hashlib
import time

app = Flask(__name__)
CORS(app)

# IDs Télérama pour les chaînes françaises
CHAINES_TELERAMA = {
    "TF1":              "192",
    "France 2":         "4",
    "France 3":         "80",
    "Canal+":           "34",
    "France 5":         "47",
    "M6":               "118",
    "Arte":             "111",
    "C8":               "445",
    "W9":               "119",
    "TMC":              "195",
    "TFX":              "446",
    "France 4":         "481",
    "CStar":            "458",
    "Gulli":            "482",
    "BFM TV":           "481",
    "CNews":            "226",
    "TF1 Séries Films": "1404",
    "L'Équipe":         "1401",
    "6ter":             "1403",
    "RMC Story":        "1402",
    "RMC Découverte":   "1400",
    "LCI":              "112",
    "France Info":      "2111",
    "Canal+ Cinéma":    "33",
    "Canal+ Séries":    "1563",
    "Paris Première":   "30",
    "Comédie+":         "31",
    "Série Club":       "32",
    "TCM Cinéma":       "140",
    "OCS City":         "1730",
    "OCS Géants":       "1731",
    "Ciné+ Premier":    "46",
    "Ciné+ Classic":    "103",
}

def get_telerama_programmes(id_chaines, date_str):
    """Appel l'API Télérama et retourne les programmes"""
    # Paramètres publics de l'API Télérama (mobile app)
    API_KEY = "apitel-5304b49c90511"
    
    # Signature HMAC-SHA1 (connue publiquement via reverse engineering)
    import hmac
    params_str = f"api_cle={API_KEY}&dates={date_str}&id_chaines={id_chaines}&nb_par_page=100"
    secret = "3d9882822f5b8e342bc48e7f5ef2fa65"
    signature = hmac.new(secret.encode(), params_str.encode(), hashlib.sha1).hexdigest()
    
    url = (
        f"https://api.telerama.fr/v1/programmes/telechargement"
        f"?api_cle={API_KEY}&dates={date_str}&id_chaines={id_chaines}"
        f"&nb_par_page=100&appareil=android_tablette&api_signature={signature}"
    )
    
    headers = {
        "User-Agent": "Telerama/6.0 (Android; Mobile)",
        "Accept": "application/json"
    }
    
    resp = requests.get(url, headers=headers, timeout=15)
    return resp.json()

@app.route("/")
def index():
    return jsonify({"status": "Steven EPG proxy OK — source: Télérama"})

@app.route("/debug")
def debug():
    """Test direct API Télérama"""
    try:
        date = request.args.get("date", datetime.now().strftime("%Y-%m-%d"))
        data = get_telerama_programmes("192", date)  # TF1 seulement
        return jsonify({"raw": data})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/programmes")
def programmes():
    date = request.args.get("date", datetime.now().strftime("%Y-%m-%d"))
    chaines_param = request.args.get("chaines", "")
    categorie = request.args.get("categorie", "").lower()

    # Sélection des IDs
    if chaines_param:
        noms = [c.strip() for c in chaines_param.split(",")]
        ids = [CHAINES_TELERAMA[n] for n in noms if n in CHAINES_TELERAMA]
    elif categorie == "film":
        # Chaînes cinéma prioritaires
        ids = [CHAINES_TELERAMA[n] for n in [
            "TF1", "France 2", "M6", "Arte", "Canal+",
            "TCM Cinéma", "Ciné+ Premier", "Ciné+ Classic",
            "Canal+ Cinéma", "TF1 Séries Films"
        ]]
    else:
        # Grandes chaînes par défaut
        ids = [CHAINES_TELERAMA[n] for n in [
            "TF1", "France 2", "France 3", "M6", "Arte",
            "Canal+", "C8", "W9", "TMC", "France 5"
        ]]

    if not ids:
        return jsonify({"date": date, "programmes": {}})

    # Appel Télérama (toutes les chaînes en une requête)
    try:
        id_chaines = ",".join(ids)
        data = get_telerama_programmes(id_chaines, date)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    # Parser la réponse
    resultats = {}
    emissions_raw = data.get("donnees", data.get("data", []))
    if isinstance(emissions_raw, dict):
        emissions_raw = emissions_raw.get("programmes", [])

    # Mapping ID → nom
    id_to_name = {v: k for k, v in CHAINES_TELERAMA.items()}

    for em in emissions_raw:
        chaine_id = str(em.get("Id_Chaine", em.get("chaine", {}).get("id", "")))
        nom_chaine = id_to_name.get(chaine_id, f"Chaîne {chaine_id}")
        
        # Filtrer par catégorie si demandé
        cat = (em.get("Rubrique_Libelle") or em.get("genre") or em.get("cat") or "").lower()
        if categorie == "film" and "film" not in cat and "téléfilm" not in cat and "cinéma" not in cat:
            continue

        # Horaires
        debut_str = em.get("Date_Debut") or em.get("start") or ""
        fin_str = em.get("Date_Fin") or em.get("end") or ""
        
        # Convertir en timestamp UTC si c'est une string
        debut_ts = None
        fin_ts = None
        if isinstance(debut_str, str) and debut_str:
            try:
                from datetime import timezone
                dt = datetime.strptime(debut_str[:19], "%Y-%m-%d %H:%M:%S")
                debut_ts = int(dt.replace(tzinfo=timezone.utc).timestamp()) - 3600  # UTC+1
            except: pass
        elif isinstance(debut_str, int):
            debut_ts = debut_str
            
        if isinstance(fin_str, str) and fin_str:
            try:
                from datetime import timezone
                dt = datetime.strptime(fin_str[:19], "%Y-%m-%d %H:%M:%S")
                fin_ts = int(dt.replace(tzinfo=timezone.utc).timestamp()) - 3600
            except: pass
        elif isinstance(fin_str, int):
            fin_ts = fin_str

        entry = {
            "titre":     em.get("Titre") or em.get("name") or em.get("titre") or "",
            "debut":     debut_ts,
            "fin":       fin_ts,
            "debut_str": debut_str,
            "desc":      em.get("resume_court") or em.get("desc") or "",
            "categorie": em.get("Rubrique_Libelle") or cat,
        }

        if nom_chaine not in resultats:
            resultats[nom_chaine] = []
        resultats[nom_chaine].append(entry)

    return jsonify({"date": date, "programmes": resultats})

@app.route("/chaines")
def chaines():
    return jsonify({"chaines": sorted(CHAINES_TELERAMA.keys())})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
