# OCR des tickets de caisse

Transforme un ticket (PDF ou photo) en lignes structurées : magasin, date, articles (libellé lisible, quantité, prix unitaire, montant), total. Pas encore d'écriture en base : la sortie `ParsedReceipt` est le contrat que la couche BDD consommera.

## Fonctionnement : cascade d'extraction

```
PDF ──► couche texte native (pdfplumber) ──┐
         └─ inutilisable (scan) ─► rendu image ─┐
photo ─► rotation EXIF + redimensionnement ─────┴─► modèle vision (transcription brute)
                                                     │
                       texte brut ◄──────────────────┘
                          │
                          ▼
              LLM : développe les abréviations, structure les lignes (FR / EN)
                          │
                          ▼
              contrôles : Σ lignes = total, quantité × prix = montant
```

- **Étape 1 — texte.** Un PDF natif (e-ticket d'appli de magasin) est lu directement : gratuit, instantané, exact. Le modèle vision n'est appelé que pour les photos et les PDF scannés. La couche texte est jugée inutilisable si : moins de 40 caractères, glyphes non mappés, texte illisible, ou moins de 2 prix détectés.
- **Étape 2 — normalisation.** Le LLM développe les abréviations (`BRIOCH.TRANCH` → « Brioche tranchée ») et classe chaque ligne : `item`, `discount` (remise), `deposit` (consigne), `other` (sac, frais).
- **Contrôles.** Ils signalent, ils ne bloquent jamais :
  - total : articles + consignes + autres − remises ≈ total du ticket (±0,01) ;
  - ligne : quantité × prix unitaire ≈ montant (±0,02) ;
  - anti-hallucination : chaque `raw` renvoyé par le LLM doit se retrouver dans le texte extrait.

Les alertes sont dans `ParsedReceipt.warnings`, le détail du total dans `ParsedReceipt.check`.

## Installation

```bash
uv add pdfplumber pypdfium2 pillow openai
uv add --dev pytest reportlab
uv add pillow-heif   # optionnel : photos HEIC d'iPhone
```

Variables d'environnement (voir `.env.example`) :

| Variable | Défaut | Rôle |
|---|---|---|
| `OCR_LLM_API_KEY` | — (obligatoire) | clé du fournisseur |
| `OCR_LLM_BASE_URL` | endpoint OpenAI-compatible de Gemini | URL du fournisseur |
| `OCR_TEXT_MODEL` | `gemini-2.5-flash` | modèle de normalisation |
| `OCR_VISION_MODEL` | `gemini-2.5-flash` | modèle de transcription |
| `OCR_MAX_IMAGE_SIDE` | `2560` | plus grand côté envoyé, en px |
| `OCR_PDF_RENDER_SCALE` | `2.5` | résolution du rendu des PDF scannés |
| `OCR_VISION_MODE` | `two_step` | photos et scans : `two_step` ou `single_call` (voir plus bas) |

**Fournisseur.** Gemini (clés gratuites) pour le dev uniquement. Les conditions de l'offre gratuite permettent à Google d'utiliser les contenus envoyés : n'envoyer que des tickets de l'équipe, jamais ceux d'utilisateurs. Le passage à Scaleway se fait sans changer le code : `OCR_LLM_BASE_URL`, `OCR_LLM_API_KEY` et les deux noms de modèles. Pixtral 12B est en fin de vie chez Scaleway depuis le 01/10/2026 ; son remplaçant est `mistral-small-3.2-24b-instruct-2506`, qui lit aussi les images (voir `.env.example`).

## Utilisation

```bash
# un ticket → JSON
uv run python -m app.ocr extract ticket.pdf -o out.json
uv run python -m app.ocr extract ticket.pdf --raw           # étape 1 seule (texte brut)
uv run python -m app.ocr extract ticket.pdf --force-vision  # ignore la couche texte (comparaison)
```

Depuis le code :

```python
from app.ocr import ReceiptPipeline

pipe = ReceiptPipeline.from_settings()
receipt = await pipe.extract(Path("ticket.jpg"))
await pipe.aclose()
```

## Deux modes pour les photos et les scans

Les PDF natifs passent toujours par leur couche texte puis un appel texte. Pour les photos et les PDF scannés :

| Mode | Appels | Ce qu'on gagne | Ce qu'on perd |
|---|---|---|---|
| `two_step` (défaut) | vision (transcription) → texte (normalisation) | même normaliseur que les PDF natifs, erreurs de lecture et d'interprétation séparables, contrôle anti-hallucination sur le texte | ~2× la latence, un peu plus de jetons |
| `single_call` | un appel vision qui rend directement le JSON | un appel, le modèle voit l'image en développant les abréviations | pas de texte pour vérifier les `raw` : seul le contrôle du total protège des lignes inventées |

```bash
uv run python -m app.ocr extract photo.jpg --mode single_call
uv run python -m app.ocr eval dataset/receipts --mode compare -o compare.json
```

`--mode compare` passe chaque photo / scan dans les deux modes (les PDF natifs une seule fois) et affiche côte à côte, sur les tickets passés par la vision : précision, rappel, quantités, montants, libellés, contrôle du total, appels, jetons et secondes par ticket. C'est la mesure à reporter dans la matrice de choix.

## Dataset et évaluation

Arborescence (un dossier par ticket) :

```
dataset/receipts/<id>/
  source.pdf | source.jpg | source.png | source.heic
  truth.json
```

À viser : ≥ 30 tickets — e-tickets PDF, PDF scannés, photos (à plat, froissées, de biais, peu de lumière), quelques tickets en anglais. **Masquer avant de committer** : numéro de carte fidélité, chiffres de carte bancaire, noms.

Procédure pour chaque nouveau ticket :

1. `uv run python -m app.ocr init-truth dataset/receipts/<id>` écrit un brouillon `truth.json` à partir de la sortie du pipeline.
2. Corriger **chaque ligne** à la main (libellé, quantité, prix, total), puis passer `"verified": true`.
3. `uv run python -m app.ocr eval dataset/receipts -o report.json`

`eval` ignore les tickets non vérifiés : on ne mesure pas le modèle contre son propre brouillon. Indicateurs :

| Indicateur | Signification |
|---|---|
| `routes` | combien de tickets passent par le texte PDF / la vision |
| `line_precision` / `line_recall` | lignes trouvées à tort / lignes manquées |
| `quantity_acc`, `line_total_acc` | quantités et montants exacts sur les lignes appariées |
| `label_similarity` | qualité du développement des abréviations (0–1) |
| `receipt_total_ok` | total du ticket correctement lu |
| `total_check_pass` | tickets dont la somme des lignes retombe sur le total |
| `llm_calls_per_receipt`, `tokens_per_receipt`, `seconds_per_receipt` | coût et latence moyens |

## Structure

```
app/ocr/
  schemas.py           contrats (RawReceipt, ReceiptLine, ParsedReceipt, TruthReceipt)
  config.py            réglages depuis l'environnement
  llm_client.py        client OpenAI-compatible minimal (remplaçable par l'abstraction SCRUM-103)
  extractors/
    base.py            interface Extractor (équivalent du backend OCR interchangeable de Facturia)
    pdf_text.py        texte natif, reconstruction des lignes par position
    vision.py          photos et PDF scannés → transcription
  normalizer.py        LLM : abréviations + structuration
  checks.py            contrôles arithmétiques
  pipeline.py          cascade
  evaluation.py        scores contre truth.json
  __main__.py          CLI
```

Le module n'importe rien du reste du backend : il peut être extrait dans son propre dépôt si besoin.

## Endpoint pour l'app mobile

`POST /api/v1/fridge/scan-receipt` (module `app/modules/receipts`) : le téléphone envoie la photo en `multipart/form-data` (champ `file`), le backend appelle `ReceiptPipeline.extract()` (Gemini) et renvoie les articles trouvés. Rien n'est écrit en base : l'app laisse l'utilisateur choisir, puis crée chaque article avec `POST /households/{id}/inventory`. La photo n'est pas conservée (fichier temporaire supprimé après la lecture).

Réponse : `items` (`name`, `quantity`, `unit`, `unit_price`, `total_price`, `raw`), `store`, `purchase_date`, `currency`, `total` et `warnings`. Seules les lignes `kind = item` sont renvoyées (pas les remises, consignes ni frais).

| Code | Cas |
|---|---|
| 400 | pas une image, format non géré, image vide |
| 413 | image de plus de 15 Mo |
| 422 | ticket illisible (`ExtractionError`) |
| 429 | quota du fournisseur dépassé |
| 502 | fournisseur injoignable ou réponse JSON invalide |
| 503 | `OCR_LLM_API_KEY` absente |

Les variables `OCR_*` du tableau d'installation sont lues par `app.core.config.Settings`, donc un fichier `.env` suffit (`OCR_LLM_API_KEY`, `OCR_LLM_BASE_URL`, `OCR_TEXT_MODEL`, `OCR_VISION_MODEL`, `OCR_VISION_MODE`, `OCR_TIMEOUT_S`). La route est aussi servie avec `FAKE_DATA=true`.

## Hors périmètre (pour l'instant)

- Écriture en base, rattachement au catalogue d'aliments (SCRUM-79).
- Tâche Celery : le endpoint ci-dessous appelle le pipeline directement, dans la requête.
- Contrôle de cohérence complet (SCRUM-125), qui s'appuiera sur `check` et `warnings`.

## Tests

```bash
uv run pytest tests/ocr
```

Aucun appel réseau : les PDF sont générés à la volée et le LLM est simulé.
