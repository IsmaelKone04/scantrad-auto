# 💬 Scantrad Auto

**Traduction automatisée de manhua / manhwa, 100 % locale, gratuite et open source.**

Déposez un chapitre (CBZ, ZIP ou PDF), choisissez la langue, et récupérez-le traduit :
les bulles sont détectées (YOLOv8), le texte est lu (PaddleOCR), traduit (MarianMT ou DeepL),
le texte original est effacé (inpainting LaMa) et la traduction est réécrite dans les bulles.

> ⚠️ **Usage personnel uniquement.** Cet outil est destiné à la lecture privée d'œuvres
> que vous possédez légalement. Ne redistribuez pas d'œuvres traduites sans l'accord des ayants droit.

---

## ✨ Fonctionnalités

- 📥 **Upload** par glisser-déposer (CBZ / ZIP / PDF, jusqu'à 500 Mo) avec progression réelle
- 🌏 **Langues** : Chinois → Français · Chinois → Anglais · Anglais → Français
- 🤖 **Deux moteurs** : Helsinki-NLP (local, gratuit, par défaut) ou DeepL (clé API optionnelle)
- 🀄 Gestion du **chinois vertical** (colonnes lues de droite à gauche)
- 📊 **Progression en direct** étape par étape (détection, OCR, traduction, rendu…)
- 📖 **Lecteur intégré** (défilement vertical, lazy-loading, plein écran, bascule VO ↔ traduction)
- ⬇️ **Export** CBZ ou PDF
- 🔁 Reprise automatique des jobs interrompus (crash, redémarrage)
- 🔒 Protection optionnelle par jeton d'accès si vous exposez l'application

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────┐
│  app  (conteneur léger)             :8000       │
│  ┌───────────────┐   ┌───────────────────────┐  │
│  │ Frontend React │ ← │ API FastAPI           │  │
│  │ (build statique)│   │ upload · jobs · lecteur│ │
│  └───────────────┘   └───────────┬───────────┘  │
└──────────────────────────────────┼──────────────┘
                     volume partagé │ /data
          SQLite (WAL) · fichiers · │ cache modèles
┌──────────────────────────────────┼──────────────┐
│  worker  (conteneur IA)          ▼              │
│  extraction → bulles (YOLOv8) → OCR (PaddleOCR) │
│  → traduction (MarianMT/DeepL) → inpainting     │
│  (LaMa) → rendu texte (Pillow) → CBZ/PDF        │
└─────────────────────────────────────────────────┘
```

**2 conteneurs, zéro service externe** : la base SQLite sert aussi de file d'attente —
pas de Redis, pas de Celery, pas de Minio. Détails et justifications dans
[RAPPORT_TECHNIQUE.md](RAPPORT_TECHNIQUE.md).

## 🚀 Démarrage rapide

Prérequis : [Docker Desktop](https://www.docker.com/products/docker-desktop/) (ou Docker + Compose). C'est tout.

```bash
# 1. Cloner le dépôt
git clone https://github.com/ismaelkone04/scantrad-auto.git
cd scantrad-auto

# 2. (Optionnel) personnaliser la configuration
cp .env.example .env

# 3. Construire et lancer (⏳ le build du worker télécharge PyTorch & co.)
docker compose up -d --build

# 4. (Recommandé) pré-télécharger les modèles IA (~2 Go, une seule fois)
docker compose exec worker python -m worker.download_models

# 5. Ouvrir l'application
# → http://localhost:8000
```

Sans l'étape 4, les modèles sont téléchargés automatiquement au premier job
(qui sera donc plus long). Ils sont conservés dans le volume Docker.

## ⚙️ Configuration

Toutes les options ont un défaut raisonnable — voir [`.env.example`](.env.example). Les principales :

| Variable | Défaut | Rôle |
|---|---|---|
| `SCANTRAD_ACCESS_TOKEN` | *(vide)* | Si défini, protège toute l'API/UI par jeton |
| `SCANTRAD_DEEPL_API_KEY` | *(vide)* | Active le moteur DeepL (plan gratuit OK) |
| `SCANTRAD_MAX_UPLOAD_MB` | `500` | Taille max d'un chapitre |
| `SCANTRAD_RENDER_DPI` | `200` | Résolution d'extraction des PDF |
| `SCANTRAD_JOB_MAX_ATTEMPTS` | `2` | Essais par job avant erreur définitive |

## ⏱️ Performance

Sur CPU (4 cœurs), comptez **7 à 14 s par page** avec LaMa, soit 5–10 min pour un
chapitre de 40 pages. Le détail par étape est dans le
[rapport technique](RAPPORT_TECHNIQUE.md#5-performance-estimations-cpu).

## 🧑‍💻 Développement local

```bash
# Backend (Python ≥ 3.11)
cd server
pip install -r requirements.txt -r requirements-dev.txt
pytest                         # 49 tests
ruff check .                   # lint
uvicorn app.main:app --reload  # API sur :8000

# Frontend (Node ≥ 20) — proxy /api vers :8000 intégré
cd web
npm install
npm test                       # vitest
npm run dev                    # UI sur :5173
```

Le worker IA nécessite les dépendances lourdes (`requirements-worker.txt`) :
le plus simple est de le lancer via Docker même en développement.

## 🤝 Contribuer

Les contributions sont bienvenues ! Lisez [CONTRIBUTING.md](CONTRIBUTING.md) —
notamment le guide « ajouter un moteur de traduction » (≈ 30 lignes de code).

## 📄 Licence

[MIT](LICENSE). La police incluse (Comic Neue) est sous
[SIL Open Font License 1.1](server/worker/fonts/OFL-ComicNeue.txt).
Modèles IA : PaddleOCR (Apache 2.0), YOLOv8/ultralytics (AGPL — téléchargé à l'exécution,
non redistribué), MarianMT Helsinki-NLP (CC-BY 4.0 / Apache 2.0), LaMa (Apache 2.0).
