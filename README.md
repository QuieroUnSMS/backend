# QuieroUnSMS Backend

Official **QuieroUnSMS** API

## Requirements

- Python **3.15.2** (see `.python-version`; use `uv python install 3.15.2`)
- PostgreSQL **18.7** (Docker Compose below)

## Database (Docker)

```bash
docker compose up -d db
```

Wait until healthy, then set URLs:

| Use | URL |
|-----|-----|
| App / Alembic | `postgresql+psycopg://postgres:postgres@localhost:5432/quierounsms_dev` |
| Integration tests | `postgresql+psycopg://postgres:postgres@localhost:5432/quierounsms_test` |

Copy `.env.example` to `.env` for the app `DATABASE_URL`.

## Install and run

```bash
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --app-dir src
```

API docs: http://localhost:8000/docs

Canonical HTTP contract: [openapi.yaml](openapi.yaml) (must stay in sync with `/docs`).

## Database ER Diagram (Docker)

After starting `db` and running `uv run alembic upgrade head`, launch the SchemaSpy + Nginx web UI:

```bash
docker compose up -d erd-ui
```

Open http://localhost:8081 (see the **Relationships** tab for the interactive SVG ER diagram).

After applying new migrations, regenerate the diagrams with:

```bash
docker compose up --force-recreate schemaspy
```

## Tests

```bash
uv run pytest tests/unit -q
export TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/quierounsms_test
uv run pytest tests/integration -q
```

Full validation: [specs/001-user-registration/quickstart.md](specs/001-user-registration/quickstart.md)

## Continuous integration

GitHub Actions runs the same commands on every **pull request** and every **push** to `main`
(see [.github/workflows/tests.yml](.github/workflows/tests.yml)):

1. `uv sync --frozen`
2. Unit tests: `uv run pytest tests/unit -q`
3. Integration tests against ephemeral PostgreSQL 18.7:
   `TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/quierounsms_test`
   `uv run pytest tests/integration -q`