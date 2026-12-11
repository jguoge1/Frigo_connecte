# Frig0 — Back end

API FastAPI du projet Frig0 (CAP PROJET 4A) : inventaire du frigo, dates de péremption, liste de courses, recettes, planning des repas, fichiers partagés, et réception des détections du kit caméra.

**Stack** : Python 3.12 · FastAPI · SQLModel (async, asyncpg) · Alembic · PostgreSQL · Celery + Redis · uv · ruff · pytest.

## Démarrage

Prérequis : [uv](https://docs.astral.sh/uv/). Selon le mode : rien de plus (données factices) ou [Docker Desktop](https://www.docker.com/products/docker-desktop/) (PostgreSQL + Redis).

```bash
uv sync                      # crée .venv et installe Python 3.12 si besoin
cp .env.example .env
```

> Sous Windows, ne pas cloner le dépôt dans un dossier OneDrive : la synchronisation verrouille les fichiers de `.venv` et casse `uv sync` (« Accès refusé »).

### Mode données factices (sans base) — pour le front

Dans `.env` : `FAKE_DATA=true`, puis :

```bash
uv run fastapi dev app/main.py
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --env-file .env.example
```

- Toutes les routes `/api/v1` répondent avec des données en mémoire (frigo, liste de courses, recettes, planning, fichiers, kit) au lieu des 501. Aucune base, aucun Redis.
- Même contrat que la vraie API : `tests/test_fake_api.py` échoue si une route factice diverge d'une vraie. Quand on modifie une route dans `app/modules/`, on modifie sa jumelle dans `app/fake/router.py`.
- Les ajouts, modifications et suppressions marchent mais sont perdus au redémarrage. `POST /fake/reset` remet les données de départ (utile entre deux tests du front).
- Identifiants fixes, utilisables en dur dans les tests du front :

| | id |
|---|---|
| Foyer « Coloc Frig0 » | `7d8a875c-b301-5ed5-886d-9f91cb404a33` |
| Utilisateur « Camille » | `811d428c-3fc9-5ee7-bc35-81cf4a9f0596` |
| Kit `FRIG0-KIT-0001` | `71f1b74b-49c1-5ede-87be-8dfa2d5203c6` |

- Les dates de péremption sont relatives au jour du démarrage : il y a toujours un produit périmé et des produits « à consommer vite ».
- `POST /api/v1/kit/detections` applique la règle V1 sur l'inventaire factice (déjà présent = sortie, sinon = entrée).
- Interdit en prod : l'API refuse de démarrer avec `ENVIRONMENT=prod` et `FAKE_DATA=true`.

Depuis un téléphone (Expo Go), lancer avec `--host 0.0.0.0` et appeler l'IP du PC (`http://192.168.x.x:8000`) ; pour Expo web, ajouter son origine à `CORS_ORIGINS`.

### Mode normal (PostgreSQL et Redis dans Docker)

Dans `.env` : `FAKE_DATA=false`, puis :

```bash
docker compose up -d         # PostgreSQL 18 + Redis (compose.yaml)
uv run alembic upgrade head  # crée le schéma
uv run fastapi dev app/main.py
```

- Les valeurs de `.env.example` (`frig0` / `frig0`, ports 5432 et 6379) correspondent déjà aux conteneurs.
- Si un PostgreSQL local occupe déjà le port 5432 : `DB_PORT=5433` dans `.env` (lu par Docker Compose) et adapter `DATABASE_URL`. Idem pour Redis avec `REDIS_PORT`.
- `docker compose down` arrête les conteneurs (les données restent) ; `docker compose down -v` efface la base.

Sans Docker, avec un PostgreSQL 16+ et un Redis installés à la main :

```sql
CREATE USER frig0 PASSWORD 'frig0';
CREATE DATABASE frig0 OWNER frig0;
```

### Liens

- Swagger : http://localhost:8000/docs
- OpenAPI : http://localhost:8000/api/v1/openapi.json
- Santé : `GET /health` (processus) · `GET /health/ready` (processus + base ; `"database": "fake"` en mode factice)

### Worker Celery

```bash
uv run celery -A app.worker.celery_app worker -l info --pool=solo   # --pool=solo obligatoire sous Windows
uv run celery -A app.worker.celery_app beat -l info                 # tâches planifiées
```

## Commandes utiles

| | |
|---|---|
| Tests | `uv run pytest` (SQLite en mémoire, pas besoin de Postgres) |
| Lint | `uv run ruff check .` |
| Format | `uv run ruff format .` |
| Nouvelle migration | `uv run alembic revision --autogenerate -m "message"` |
| Appliquer / annuler | `uv run alembic upgrade head` · `uv run alembic downgrade -1` |
| Ajouter une dépendance | `uv add <paquet>` (dev : `uv add --dev <paquet>`) |

## CI (GitLab)

Pipeline lancé sur chaque MR (et sur les branches sans MR), `.gitlab-ci.yml` :

| Job | Vérifie | Échoue si |
|---|---|---|
| `lint` | `ruff check` + `ruff format --check` | erreur de lint ou fichier non formaté |
| `tests` | migrations Alembic (upgrade, `check`, downgrade, upgrade) puis `pytest`, sur un PostgreSQL 18 éphémère | test en échec, migration cassée ou modèle sans migration |
| `dependances:audit` | `pip-audit` sur les dépendances d'exécution de `uv.lock` | vulnérabilité connue — bloquant seulement si la MR modifie `uv.lock` ou `pyproject.toml` (ailleurs : avertissement orange) |
| `secrets` | `gitleaks` sur tout l'historique git | secret commité |
| `journal-ia:verifier` | journal d'usage de l'IA | entrée manquante ou incomplète |

### Vérifications locales (hooks git)

À installer une fois par clone : `uv run pre-commit install`. Ensuite :

- **à chaque commit** : `ruff check --fix`, `ruff format`, refus des fichiers `.env` et des fichiers de plus de 5 Mo ;
- **à chaque push** : `pytest` et le contrôle du journal IA sur `origin/main..HEAD`.

Si un hook corrige un fichier, le commit s'arrête : relire, `git add`, recommiter. En urgence : `--no-verify` (la CI vérifie quand même).

**Journal** : un commit qui complète une tâche déjà journalisée (correctif poussé après coup) peut citer l'entrée existante au lieu d'en créer une : `Journal-IA: journal-ia/<fichier>.toml`.

Faux positifs : vulnérabilité acceptée → `--ignore-vuln <ID>` dans le job, avec un commentaire ; secret → empreinte dans `.gitleaksignore`.

## Logs et suivi d'erreurs

- **Logs** : une ligne JSON par événement sur la sortie standard (`LOG_FORMAT=text` pour lire en local). Chaque requête reçoit un `request_id`, renvoyé dans l'en-tête `X-Request-ID` (l'app et le kit peuvent envoyer le leur) et repris par les tâches Celery qu'elle déclenche : `grep <request_id>` retrouve tout le parcours.
- **Ligne d'accès** : méthode, route sous forme de modèle (`/api/v1/households/{household_id}/inventory`), statut, durée. Jamais l'URL brute, la query string, les en-têtes ni l'IP du client.
- **Erreurs** : SDK Sentry, compatible Sentry (région UE) et GlitchTip auto-hébergé ; seul `SENTRY_DSN` change, vide = désactivé. Les 501 des routes pas encore codées ne sont pas remontés. Avant envoi : ni query string, ni corps, ni cookies, ni variables locales.
- **Règle** : ne jamais logger de donnée personnelle (nom, email, contenu de requête). Logger des identifiants et des compteurs.

```python
import logging

logger = logging.getLogger(__name__)
logger.info("item added", extra={"item_id": str(item.id), "source": "kit"})
```

## Structure

```
app/
  main.py              création de l'app, CORS, montage des routeurs
  core/config.py       paramètres (variables d'environnement / .env)
  db/
    session.py         moteur async + dépendance de session
    base.py            UUIDModel, TimestampMixin
    models.py          importe tous les modèles (nécessaire pour Alembic)
  fake/                mode FAKE_DATA : données en mémoire (store.py) et routes jumelles (router.py)
  api/
    deps.py            dépendances partagées (SessionDep ; plus tard user, foyer)
    health.py          /health
    stub.py            501 pour les routes pas encore codées
    v1/router.py       agrège les routeurs des modules sous /api/v1
  modules/<domaine>/
    models.py          tables SQLModel
    schemas.py         schémas d'entrée / sortie de l'API
    router.py          routes
  worker/              Celery (app, tâches, planning beat)
alembic/               migrations
tests/
```

Domaines : `users`, `households`, `catalog`, `inventory`, `shopping`, `recipes`, `meal_plans`, `files`, `kits`.

### Conventions

- Code, noms et commentaires en anglais ; documentation en français.
- Un module = un domaine. Quand la logique grossit, l'extraire dans `modules/<domaine>/service.py` ; les routes restent fines.
- Les routes non implémentées renvoient **501** avec la référence du ticket Jira (`not_implemented("SCRUM-80")`). Les `TODO(SCRUM-xx)` dans le code renvoient au backlog.
- Toute modification de modèle passe par une migration Alembic relue avant merge. Après un autogenerate, vérifier les types `Enum` : Alembic ne les supprime pas au downgrade.
- Ajouter tout nouveau modèle dans `app/db/models.py`, sinon Alembic ne le voit pas.
- Ressources d'un foyer sous `/api/v1/households/{household_id}/...`.

## Contrat kit → API

Le Raspberry Pi envoie uniquement les détections, jamais d'image :

```http
POST /api/v1/kit/detections
{
  "session_id": "uuid généré sur le Pi (rejeu idempotent)",
  "captured_at": "2026-10-12T18:04:00+02:00",
  "detections": [
    { "label": "yaourt", "quantity": 2, "confidence": 0.91, "expiry_date": null }
  ]
}
```

Règle V1 : un aliment déjà présent dans l'inventaire = sortie, sinon = entrée. Authentification par jeton de kit : SCRUM-111.

## Reste à faire (V0)

| Ticket | Sujet |
|---|---|
| SCRUM-60 | Compléter le modèle de données (bundles de repas, réglages, appareils push…) |
| SCRUM-61 | CI GitLab (ruff + pytest) |
| SCRUM-62 | SQLAdmin |
| SCRUM-64 | Logs structurés, suivi d'erreurs |
| SCRUM-72 / 73 | Contrôle d'accès par foyer, foyers |
| SCRUM-75 | Authentification fastapi-users (le modèle `User` a déjà les champs attendus) |
