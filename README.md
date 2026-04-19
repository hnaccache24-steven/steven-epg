# Steven EPG Proxy

Proxy Flask pour récupérer les programmes TV français (epg.best) et les exposer en JSON à Steven.

## Endpoints

- `GET /` — statut
- `GET /chaines` — liste des chaînes disponibles
- `GET /programmes?date=2026-04-19&chaines=TF1,M6&categorie=film`

## Déploiement Render

1. Push ce dossier sur GitHub
2. Créer un Web Service sur render.com en pointant sur ce repo
3. Runtime : Python, Start command : `gunicorn main:app`
