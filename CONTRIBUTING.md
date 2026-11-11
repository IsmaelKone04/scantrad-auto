# Contribuer à Scantrad Auto

Merci de votre intérêt ! Ce guide couvre l'installation de développement,
les règles de qualité et les extensions les plus courantes.

## 🧰 Mise en place

1. **Forkez** le dépôt puis clonez votre fork.
2. Backend : `cd server && pip install -r requirements.txt -r requirements-dev.txt`
3. Frontend : `cd web && npm install`
4. Lancez `pytest` (dans `server/`) et `npm test` (dans `web/`) : tout doit être vert avant de commencer.

Pour tester l'application complète : `docker compose up -d --build`.

## ✅ Règles de qualité (vérifiées par la CI)

- **Python** : `ruff check .` sans erreur ; tests `pytest` verts ; docstrings sur les fonctions publiques ; logs via `logging.getLogger(__name__)` ; jamais de secret en dur.
- **TypeScript** : mode `strict`, **aucun `any`** ; `npm run build` doit passer.
- **Tests** : toute nouvelle fonctionnalité arrive avec ses tests. Les tests ne doivent **jamais** télécharger de modèle IA (utilisez l'injection de dépendances, voir `tests/test_pipeline.py`).
- **Commits** : messages clairs à l'impératif (« Ajoute le moteur X », « Corrige le tri des colonnes »).

## 🔀 Processus

1. Créez une branche : `git checkout -b feat/mon-sujet`
2. Codez + testez.
3. Ouvrez une Pull Request vers `main` en décrivant le *pourquoi*.
4. La CI (lint, tests, builds) doit être verte pour la revue.

## 🌐 Ajouter un moteur de traduction (guide pas à pas)

Tout se passe dans `server/worker/translator.py` :

1. Ajoutez le nom du moteur dans `EngineName` (`server/core/schemas.py`) et dans
   le type frontend correspondant (`web/src/api/types.ts`).
2. Dans `Translator._ensure_engine()`, ajoutez une branche d'initialisation
   (clé API via `core/config.py` + variable `SCANTRAD_...`, jamais en dur).
3. Ajoutez une méthode `_translate_monmoteur(texts: list[str]) -> list[str]`
   qui **préserve la taille de la liste** et laisse les chaînes vides vides.
4. Branchez-la dans `translate_batch()`.
5. Déclarez le moteur dans `core/languages.py` (fonction `supported_pairs`)
   pour qu'il apparaisse dans l'interface.
6. Ajoutez des tests dans `tests/test_translator_logic.py` avec une doublure
   (voir `FakePipe`) — pas d'appel réseau réel.

## 🗣️ Ajouter une paire de langues

1. Déclarez la paire dans `core/languages.py`.
2. Si MarianMT propose un modèle direct, ajoutez-le dans `MARIAN_MODELS`
   (sinon le pivot par l'anglais est automatique).
3. Si la langue source est nouvelle, mappez-la dans `PADDLE_LANGS`
   (`worker/ocr_engine.py`) vers le code langue PaddleOCR.

## 🐛 Signaler un bug

Ouvrez une issue avec : étapes de reproduction, logs (`docker compose logs worker`),
format du fichier d'entrée, et si possible une page d'exemple libre de droits.
