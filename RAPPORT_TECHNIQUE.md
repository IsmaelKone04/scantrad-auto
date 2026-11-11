# 📋 Rapport Technique — Scantrad Auto

> **Projet** : application de traduction automatisée de manhua/manhwa (scantrad personnel)
> **Version** : 1.0.0 — Novembre 2026
> **Licence** : MIT — 100 % open source, budget zéro

---

## 1. Audit initial

### 1.1 État des lieux

Le dossier du projet contenait **un unique fichier** : le cahier des charges (`prompt_systeme_scantrad.md`). Aucun code n'avait encore été écrit. L'audit a donc porté sur la **conception** proposée par ce document, rédigé en début d'apprentissage.

### 1.2 Ce que le cahier des charges faisait bien

- Le **pipeline IA en 6 étapes** (extraction → détection de bulles → OCR → traduction → inpainting → rendu du texte → assemblage) est exactement la bonne décomposition du problème.
- Le choix des **modèles IA** est excellent et conservé tel quel : PaddleOCR (le meilleur OCR libre pour le chinois), YOLOv8 entraîné sur les bulles de BD, MarianMT/Helsinki-NLP (traduction locale gratuite), LaMa (inpainting état de l'art).
- La vision produit (upload → progression → lecteur → téléchargement) est claire et complète.

### 1.3 Ce qui posait problème

| Problème | Détail | Gravité |
|---|---|---|
| **Sur-architecture** | 7 conteneurs (PostgreSQL, Redis, Minio, Celery, Flower, FastAPI, Next.js) pour un outil **mono-utilisateur auto-hébergé**. Chaque service = de la RAM, des pannes possibles, de la configuration. | 🔴 Majeure |
| **Redondance queue/BDD** | Le frontend lit la progression en BDD (polling), mais Celery la suit AUSSI dans Redis : deux sources de vérité pour la même information. | 🟠 Importante |
| **Licence PyMuPDF** | PyMuPDF est sous licence **AGPL** : l'inclure dans un projet MIT est juridiquement incohérent pour de l'open source. | 🔴 Majeure |
| **Police Anime Ace** | Présentée comme « libre de droits » alors que sa licence (Blambot) restreint certains usages : non redistribuable sereinement dans un dépôt public. | 🟠 Importante |
| **Table `LanguagePair` + seed** | Des données de *configuration* (paires de langues supportées) stockées en BDD, nécessitant un script de seed — une classe d'erreurs entière (« j'ai oublié le seed ») pour rien. | 🟡 Modérée |
| **Modèle `User` vestigial** | Une table utilisateurs avec mots de passe hashés… sans aucun endpoint d'authentification spécifié. | 🟡 Modérée |

---

## 2. Décisions d'architecture (justifiées)

### 2.1 Vue d'ensemble : de 7 conteneurs à 2

```
AVANT (cahier des charges)                 APRÈS (v1.0)
┌──────────┐ ┌─────────┐ ┌────────┐       ┌──────────────────────┐
│ Next.js  │ │ FastAPI │ │ Celery │       │  app (FastAPI)       │
│ (node)   │ │         │ │ worker │       │  = API + frontend    │
└──────────┘ └─────────┘ └────────┘       │    React compilé     │
┌──────────┐ ┌─────────┐ ┌────────┐       └──────────┬───────────┘
│ Postgres │ │  Redis  │ │ Flower │                  │ volume partagé
└──────────┘ └─────────┘ └────────┘       ┌──────────┴───────────┐
┌──────────┐                              │  worker (pipeline IA)│
│  Minio   │     7 services               └──────────────────────┘
└──────────┘                                    2 services
```

### 2.2 Détail des remplacements

| Composant | Choix initial | Choix final | Justification |
|---|---|---|---|
| **BDD** | PostgreSQL 16 | **SQLite (mode WAL)** | Mono-utilisateur, écritures rares. WAL permet les lectures concurrentes API + worker. Sauvegarde = copier 1 fichier. Zéro service, zéro mot de passe. |
| **Stockage** | Minio (S3) | **Volume Docker** | S3 n'apporte rien en local : le système de fichiers fait exactement le même travail, sans service, sans credentials. |
| **File de tâches** | Celery + Redis + Flower | **La table `translation_jobs` EST la file** | Le worker réclame les jobs `pending` par un `UPDATE` conditionnel atomique. La progression est écrite là où le frontend la lit déjà : une seule source de vérité. Flower devient inutile (l'UI montre tout). |
| **Frontend** | Next.js 14 (serveur Node) | **React 18 + Vite, build statique servi par FastAPI** | Pas de rendu serveur nécessaire (app privée derrière login éventuel). Même origine ⇒ ni CORS, ni proxy. Un conteneur Node de moins en production. |
| **PDF** | PyMuPDF (AGPL ⚠️) | **pypdfium2** (lecture) + **Pillow** (écriture) | Licences permissives (BSD/Apache + HPND), compatibles MIT. Même qualité de rendu (PDFium est le moteur PDF de Chrome). |
| **Police** | Anime Ace 2.0 | **Comic Neue Bold (OFL 1.1)** | Vraie licence libre, redistribuable, style « comic » adapté aux bulles. Fichier + licence inclus dans le dépôt. |
| **Migrations** | Alembic | **`create_all()` au démarrage** | Schéma v1 à 2 tables sur SQLite jetable/copiable : Alembic est prématuré. Prévu en « travaux futurs » si support PostgreSQL multi-utilisateurs. |
| **Auth** | Table User + mots de passe | **Jeton d'accès optionnel** (`SCANTRAD_ACCESS_TOKEN`) | Usage local : ouvert par défaut. Exposition réseau : un jeton unique suffit (comparaison en temps constant). Un vrai multi-utilisateurs serait de la complexité morte. |
| **IA** | PaddleOCR, YOLOv8, MarianMT, DeepL opt., LaMa + repli OpenCV | **Identique** ✅ | Ces choix étaient les bons. |

### 2.3 Ce que cette simplification apporte concrètement

- **RAM au repos** : ~400 Mo (app + worker en veille) contre ~2,5 Go estimés pour les 7 services.
- **Démarrage** : `docker compose up -d` et c'est tout — pas de seed, pas de création de buckets Minio, pas d'attente de healthchecks en cascade.
- **Fiabilité** : chaque service supprimé est une panne impossible. Les jobs interrompus par un crash sont automatiquement remis en file au redémarrage du worker (`requeue_orphans`).
- **Lisibilité** : un contributeur lit 2 tables et 2 processus, pas 7 services et 3 protocoles.

---

## 3. Modélisation (Merise & UML)

### 3.1 MCD — Modèle Conceptuel de Données (Merise)

```mermaid
erDiagram
    CHAPITRE ||--o{ JOB_TRADUCTION : "fait l'objet de"
    PAIRE_LANGUES ||--o{ JOB_TRADUCTION : "paramètre"

    CHAPITRE {
        string nom_fichier_original
        string format "cbz | zip | pdf"
        int nb_pages
        datetime date_upload
    }
    JOB_TRADUCTION {
        string statut "pending | running | done | error"
        int progression_pct
        string etape_courante
        string moteur "helsinki | deepl"
        string format_sortie "cbz | pdf"
        datetime debut
        datetime fin
    }
    PAIRE_LANGUES {
        string langue_source "zh | en"
        string langue_cible "fr | en"
    }
```

> **Note Merise → implémentation** : l'entité conceptuelle `PAIRE_LANGUES` existe bien dans le modèle métier, mais comme ses occurrences sont **fixes et définies par le logiciel** (zh→fr, zh→en, en→fr), elle est implémentée en **configuration statique** (`core/languages.py`) et ses attributs sont dénormalisés dans `JOB_TRADUCTION`. C'est un choix classique : on ne crée pas de table pour des constantes.

### 3.2 MLD — Modèle Logique de Données (tel qu'implémenté)

```mermaid
erDiagram
    chapters ||--o{ translation_jobs : "chapter_id (FK, ON DELETE CASCADE)"

    chapters {
        string id PK "UUID"
        string original_filename
        string file_format
        string storage_path
        int page_count "nullable"
        string status
        datetime uploaded_at
    }
    translation_jobs {
        string id PK "UUID"
        string chapter_id FK "index"
        string source_lang
        string target_lang
        string translation_engine
        string output_format
        string status "index (file d'attente)"
        int progress_pct
        string current_step
        text error_message "nullable"
        int attempts
        string result_path "nullable"
        int result_size_bytes "nullable"
        datetime created_at
        datetime started_at "nullable"
        datetime finished_at "nullable"
    }
```

### 3.3 Diagramme de cas d'utilisation

```mermaid
graph TB
    subgraph Acteurs
        U(("👤 Utilisateur"))
        W(("⚙️ Worker IA"))
    end
    subgraph "Scantrad Auto"
        UC1["Uploader un chapitre<br/>(CBZ / ZIP / PDF)"]
        UC2["Lancer une traduction<br/>(langues, moteur, format)"]
        UC3["Suivre la progression"]
        UC4["Lire le chapitre traduit<br/>(+ bascule VO)"]
        UC5["Télécharger le résultat"]
        UC6["Supprimer un chapitre"]
        UC7["Exécuter le pipeline IA<br/>(6 étapes)"]
        UC8["Reprendre les jobs<br/>interrompus (crash)"]
    end
    U --> UC1
    U --> UC2
    U --> UC3
    U --> UC4
    U --> UC5
    U --> UC6
    W --> UC7
    W --> UC8
    UC2 -.->|« include » idempotence| UC3
    UC7 -.->|« include » progression| UC3
```

### 3.4 Diagramme de classes (pipeline IA)

```mermaid
classDiagram
    class TranslationPipeline {
        +run(pages, output_path, format, on_progress) Path
    }
    class BubbleDetector {
        -model YOLO
        +detect(image) list~Bubble~
        -_build_mask(crop) ndarray
    }
    class OCREngine {
        -ocr PaddleOCR
        +recognize(crop) str
        -_is_vertical_layout(lines) bool
        -_reorder_vertical_text(lines) str
    }
    class Translator {
        -pipes MarianMT[]
        +translate_batch(texts) list~str~
        -_translate_marian(texts) list~str~
        -_translate_deepl(texts) list~str~
    }
    class Inpainter {
        -lama SimpleLama
        +clean(image, mask) ndarray
    }
    class TextRenderer {
        -font_path Path
        +render(image, bbox, text) ndarray
        -_wrap_text(text, font, max_width) list~str~
    }
    class Assembler {
        +assemble(images, output_path, format) Path
    }
    class Bubble {
        +bbox tuple
        +crop ndarray
        +mask ndarray
        +confidence float
    }
    class WorkerRunner {
        +run_forever()
        -_run_job(job_id)
    }
    class jobqueue {
        +claim_next_job() str
        +update_progress(id, pct, step)
        +finish_job(id, result, error, max_attempts)
        +requeue_orphans() int
    }

    WorkerRunner --> jobqueue : file en BDD
    WorkerRunner --> TranslationPipeline : orchestre
    TranslationPipeline --> BubbleDetector
    TranslationPipeline --> OCREngine
    TranslationPipeline --> Translator
    TranslationPipeline --> Inpainter
    TranslationPipeline --> TextRenderer
    TranslationPipeline --> Assembler
    BubbleDetector ..> Bubble : produit
```

> Les étapes sont **injectées** dans `TranslationPipeline` (protocoles Python) : l'orchestration se teste avec des doublures, sans télécharger un seul modèle IA.

### 3.5 Diagramme de séquence — traduction complète

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant F as Frontend (React)
    participant A as API (FastAPI)
    participant DB as SQLite (WAL)
    participant W as Worker IA

    U->>F: Dépose chapitre.cbz
    F->>A: POST /api/chapters (XHR + progression)
    A->>A: Validation (extension, taille, contenu lisible)
    A->>DB: INSERT Chapter
    A-->>F: 201 Chapter

    U->>F: Clique « Traduire » (zh→fr, CBZ)
    F->>A: POST /api/jobs
    A->>DB: Job identique existant ? (idempotence)
    A->>DB: INSERT Job (status=pending)
    A-->>F: 201 Job

    loop Scrutation (2 s)
        W->>DB: UPDATE jobs SET status='running'<br/>WHERE status='pending' (atomique)
    end
    DB-->>W: Job réclamé

    W->>W: Extraction pages (pypdfium2 / zipfile)
    loop Chaque page
        W->>W: YOLOv8 → bulles · PaddleOCR → textes
        W->>DB: UPDATE progress_pct
    end
    W->>W: MarianMT : traduction du chapitre en 1 lot
    loop Chaque page
        W->>W: LaMa (inpainting) · Pillow (rendu texte)
        W->>DB: UPDATE progress_pct
    end
    W->>W: Assemblage CBZ/PDF
    W->>DB: UPDATE status='done', result_path

    loop Polling (2 s, auto-stop)
        F->>A: GET /api/jobs/id
        A->>DB: SELECT Job
        A-->>F: progression / statut
    end
    F-->>U: ✅ Terminé — Lire / Télécharger
    U->>F: 📖 Lire
    F->>A: GET /api/jobs/id/pages/n
    A-->>F: image (depuis le CBZ, à la volée)
```

### 3.6 Diagramme de séquence — gestion d'échec et reprise

```mermaid
sequenceDiagram
    participant W as Worker
    participant DB as SQLite
    Note over W: Pipeline lève une exception
    W->>DB: attempts < max ? → status='pending' (nouvel essai)
    W->>DB: sinon → status='error' + message
    Note over W: Crash / docker stop pendant un job
    W->>DB: (au redémarrage) requeue_orphans() :<br/>jobs 'running' → 'pending'
    Note over DB: Aucun job n'est jamais perdu
```

---

## 4. Travail accompli

### 4.1 Backend (`server/`)

- **API REST FastAPI** complète : upload en streaming avec plafond de taille, liste/détail/suppression des chapitres, création de jobs **idempotente**, suivi de progression, téléchargement, lecteur page à page (originale **et** traduite, images servies à la volée depuis le CBZ/PDF sans extraction).
- **File d'attente en BDD** (`worker/jobqueue.py`) : réclamation atomique, nouvelle tentative automatique (`attempts`/`max_attempts`), remise en file des jobs orphelins après crash.
- **Pipeline IA** (`worker/`) : les 6 étapes du cahier des charges, chacune dans son module, avec :
  - réordonnancement du **chinois vertical** (colonnes droite→gauche, documenté dans le code) ;
  - **pivot automatique zh→en→fr** quand aucun modèle direct n'existe ;
  - masque de bulle par seuillage d'Otsu + plus grand contour (repli rectangle) ;
  - inpainting **LaMa avec repli OpenCV Telea** ;
  - taille de police par **recherche dichotomique**, word-wrap sans coupure de mots, centrage ;
  - traduction de **tout le chapitre en un seul lot** (performance + contexte).
- **Robustesse** : une bulle ou une page qui échoue n'annule jamais le chapitre ; fichiers temporaires nettoyés même en cas d'erreur ; arrêt propre sur SIGTERM (fin du job en cours).

### 4.2 Frontend (`web/`)

React 18 + Vite + TypeScript **strict** (zéro `any`) + Tailwind CSS 4 : zone de drag & drop avec progression d'upload réelle (XHR), sélecteur langues/moteur/format, barre de progression par étapes, historique des jobs, lecteur vertical avec lazy-loading (`IntersectionObserver`), navigation clavier, plein écran, bascule **VO ↔ traduction**, téléchargement.

### 4.3 Sécurité (DevSecOps)

| Mesure | Implémentation |
|---|---|
| Anti **zip-slip** | Les noms d'archive ne sont jamais utilisés comme chemins : lecture en mémoire, écriture sous noms contrôlés (`0001.png`…) — testé (`test_zip_slip_protection`). |
| Anti **path-traversal** | Fichiers stockés sous UUID ; le nom original n'est qu'une métadonnée. Le fallback SPA vérifie `is_relative_to(webdist)`. |
| **Validation d'upload** | Extension, taille (streaming, plafond 500 Mo), contenu réellement lisible — un fichier corrompu est rejeté à l'upload, pas au moment du job. |
| **Authentification optionnelle** | Jeton unique comparé en **temps constant** (`hmac.compare_digest`) ; healthcheck seul endpoint ouvert. |
| **Conteneurs non-root** | `USER scantrad` dans les deux images. |
| **Aucun secret en dur** | Tout passe par les variables d'environnement ; `.env` ignoré par git. |
| **Licences propres** | PyMuPDF (AGPL) écarté, Anime Ace écartée — tout le dépôt est redistribuable sous MIT. |

### 4.4 Tests automatisés (56 au total)

- **Backend — 49 tests pytest** (tous verts) : extraction/lecture CBZ+PDF, zip-slip, API chapitres (upload, validations, pages, suppression, jeton d'accès), API jobs (idempotence, filtres, cycle téléchargement), file d'attente (réclamation atomique, retries, orphelins), orchestration du pipeline avec doublures (progression monotone, résilience aux pannes d'étapes), rendu de texte (centrage, débordement, repli police), logique OCR verticale, logique de traduction (pivot, lots, positions des textes vides).
- **Frontend — 7 tests vitest** : utilitaires d'affichage.
- Les modèles IA ne sont **jamais téléchargés pendant les tests** (injection de dépendances + chargement paresseux).

### 4.5 CI/CD (GitHub Actions — gratuit)

`/.github/workflows/ci.yml` : à chaque push/PR → lint `ruff` + `pytest` (Python 3.11) · `tsc` + `vitest` + build Vite (Node 20) · build Docker des 2 images avec cache. Sur `main`, si les secrets `DOCKERHUB_USERNAME`/`DOCKERHUB_TOKEN` sont configurés : push vers Docker Hub (tags `latest` + SHA du commit).

### 4.6 Vérifications effectuées en local

- ✅ 49/49 tests backend, lint ruff sans erreur.
- ✅ 7/7 tests frontend, TypeScript strict sans erreur.
- ✅ Image API construite ; conteneur démarré : `/api/health` OK, SPA servie, **upload réel d'un CBZ → job créé → page servie**.
- ✅ Image worker construite (voir README pour le premier téléchargement des modèles).

---

## 5. Performance (estimations CPU)

Sur un CPU moderne 4 cœurs, par page (~1000×1500 px, ~8 bulles) :

| Étape | Temps estimé |
|---|---|
| Détection bulles (YOLOv8n) | 0,5 – 1 s |
| OCR (PaddleOCR, 8 bulles) | 2 – 4 s |
| Traduction (MarianMT, amortie sur le chapitre) | ~0,5 s |
| Inpainting LaMa (8 bulles, par crop) | 4 – 8 s |
| Rendu + assemblage | < 0,5 s |
| **Total** | **≈ 7 – 14 s / page** |

Soit **5 à 10 minutes pour un chapitre de 40 pages**. L'inpainting par *crop de bulle* (et non pleine page) divise le coût LaMa par ~10. Le repli OpenCV (si LaMa indisponible) fait tomber l'inpainting sous la seconde. Premier lancement : + téléchargement des modèles (~2 Go, une seule fois, persisté dans le volume).

## 5bis. Incidents de build/exécution résolus (découverts par tests réels en conditions Docker)

Trois incidents distincts ont été trouvés et corrigés, deux d'entre eux uniquement
visibles en exécutant *réellement* le pipeline IA dans le conteneur (pas via les tests
unitaires avec doublures, qui ne font jamais tourner YOLO/torch pour de vrai).

### 5bis.1 — Conflit de dépendances `simple-lama-inpainting`

Lors du premier build de l'image `worker`, `pip` a échoué après plusieurs minutes de
*backtracking* (il retestait des dizaines de versions d'`ultralytics` une par une).

**Cause** : les métadonnées PyPI de `simple-lama-inpainting==0.1.2` (dernière version
publiée) épinglent `pillow<10.0.0`, en conflit direct et non résoluble avec notre
`pillow>=10.3.0`. Aucune version d'`ultralytics` ne pouvait réconcilier ce conflit —
pip perdait du temps à essayer avant d'abandonner.

**Vérification** : le code de `simple-lama-inpainting` (un simple wrapper PyTorch
autour du modèle LaMa) n'utilise aucune API Pillow retirée depuis la 9.x ; l'épinglage
est une contrainte de métadonnées obsolète, pas une incompatibilité réelle.

**Correctif** : installation séparée avec `pip install --no-deps simple-lama-inpainting==0.1.2`
(voir `Dockerfile` et la note dans `server/requirements-worker.txt`). Ses vraies
dépendances (torch, torchvision, fire) sont déjà fournies par ultralytics/paddleocr.
Filet de sécurité déjà en place : `Inpainter.clean()` capture tout échec d'import ou
d'exécution de LaMa et bascule automatiquement sur OpenCV (Telea) — l'application ne
peut donc jamais planter pour cette raison, même si l'hypothèse ci-dessus s'avérait
fausse un jour.

### 5bis.2 — Dépôt HuggingFace du détecteur de bulles renommé

**Découvert par** : un test de bout en bout réel (upload → job → worker) après le
premier build réussi de l'image `worker` — la détection de bulles échouait avec une
erreur `401 Repository Not Found`, alors que les 56 tests unitaires (qui utilisent des
doublures pour cette étape) passaient tous au vert sans la détecter.

**Cause** : le dépôt `ogkalu/comic-speech-bubble-detector` a été renommé en
`ogkalu/comic-speech-bubble-detector-yolov8m` sur HuggingFace Hub depuis la rédaction
du cahier des charges initial. Le fichier de poids (`comic-speech-bubble-detector.pt`)
est resté identique.

**Correctif** : mise à jour de la valeur par défaut dans `server/core/config.py` et
`.env.example` (`SCANTRAD_BUBBLE_MODEL_REPO`). Comme `BubbleDetector` lit toujours ce
nom depuis `Settings`, aucune autre modification de code n'était nécessaire.

### 5bis.3 — Incompatibilité binaire torch / torchvision

**Découvert par** : le même test de bout en bout, une fois le dépôt HuggingFace
corrigé — YOLO plantait au premier appel avec `RuntimeError: operator
torchvision::nms does not exist`, une erreur ABI classique quand torch et torchvision
ne sont pas une paire de versions compilées ensemble.

**Cause** : le `Dockerfile` installait `torch` seul depuis l'index CPU officiel
PyTorch (obtenant la dernière version, ex. `2.15.0+cpu`), puis `torchvision` était
installé plus tard par `pip` depuis PyPI standard, comme dépendance transitive
d'`ultralytics` — où la dernière version publiée (`0.29.2`, sans suffixe `+cpu`)
accuse un léger décalage de compilation par rapport à torch 2.15.

**Correctif** : `torch` et `torchvision` sont désormais installés **ensemble**, dans
la même commande, depuis le même index CPU (`pip install torch torchvision
--index-url https://download.pytorch.org/whl/cpu`), ce qui force pip à résoudre une
paire de wheels compilés ensemble (`torch 2.15.0+cpu` / `torchvision 0.29.2+cpu`).
Vérifié par import réel (`import torchvision` puis inférence YOLO) dans le conteneur
reconstruit — plus aucune erreur.

**Leçon retenue** : ces deux derniers incidents étaient invisibles dans la suite de
tests (qui isole volontairement la logique métier des vraies dépendances IA pour
rester rapide et déterministe) et n'ont été détectés qu'en faisant tourner le pipeline
réel dans le conteneur Docker construit — confirmant l'utilité du test d'intégration
manuel effectué avant la livraison finale (upload réel → job réel → inspection des
logs du worker).

## 6. Limites connues et travaux futurs

- Texte hors bulles (onomatopées, titres) non traité — YOLO ne détecte que les bulles.
- Alembic + PostgreSQL optionnel si besoin multi-utilisateurs un jour.
- GPU (CUDA) possible mais non câblé par défaut (budget zéro ⇒ CPU).
- Détection de l'orientation de lecture (manga droite→gauche) : l'ordre des bulles utilise une heuristique haut→bas / gauche→droite.
