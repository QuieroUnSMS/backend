# Quickstart Validation Guide: Token-Protected Admin Routes

**Feature**: `005-admin-routes`  
**Spec**: [spec.md](./spec.md) | **Contract**: [contracts/openapi.yaml](./contracts/openapi.yaml) | **Data Model**: [data-model.md](./data-model.md)

## Prerequisites

- Python `3.15.2` virtual environment with project dependencies installed (`uv sync`)
- PostgreSQL 18.7 running locally (`docker compose up -d db`) for full integration suite (existing customer routes + cross-credential isolation)
- Local `.env` created from `.env.example`

## 1. Configure `.env`

Copy `.env.example` to `.env` and set a strong local administrative token:

```bash
cp .env.example .env
# Edit .env and set:
# ADMIN_TOKEN=replace-with-a-strong-local-secret
```

Verify `.env` is ignored by Git (`git status` must not show `.env`).

## 2. Run Automated Test Suite

Run unit tests (fast, no database required) covering `AdminAuthService`, constant-time comparison, fail-closed blank/missing config, exact whitespace/case rejection, and `.env` `Settings` loading without secret leakage:

```bash
uv run pytest tests/unit
```

Run integration tests (including admin routes, cross-credential isolation with customer sessions, token rotation, and OpenAPI contract parity):

```bash
uv run pytest tests/integration
```

Run the full test suite:

```bash
uv run pytest
```

**Expected outcome**: All existing and new unit/integration tests pass with zero skips when PostgreSQL is running, including `tests/integration/test_openapi_parity.py`.

## 3. Manual End-to-End Smoke Verification

Start the local FastAPI server:

```bash
uv run uvicorn app.main:app --reload
```

### Scenario A — Authorized request succeeds (US1, US2)

```bash
curl -i -H "Authorization: Bearer replace-with-a-strong-local-secret" http://localhost:8000/admin/status
```

- **Expected**: `200 OK` with `{"status":"ok"}`.

### Scenario B — Missing, malformed, blank, or invalid bearer token rejected uniformly (US1)

```bash
curl -i http://localhost:8000/admin/status
curl -i -H "Authorization: Bearer wrong-token" http://localhost:8000/admin/status
curl -i -H "Authorization: Bearer " http://localhost:8000/admin/status
curl -i -H "Authorization: Basic dXNlcjpwYXNz" http://localhost:8000/admin/status
```

- **Expected**: All return `401 Unauthorized` with `{"detail":"Token de administrador no válido o ausente"}` and never echo any submitted or configured token.

### Scenario C — Strict isolation from customer session tokens (US1)

1. Bootstrap a guest session via `POST /session` to obtain `<session_token>`.
2. Present `<session_token>` to `/admin/status` via `Authorization: Bearer <session_token>`.
   - **Expected**: Returns `401 Unauthorized`.
3. Present `ADMIN_TOKEN` to `GET /me` via `Authorization: Bearer <admin_token>`.
   - **Expected**: Returns `401 Unauthorized`.

### Scenario D — Fail-closed when `ADMIN_TOKEN` is unset or blank (US1, SC-003)

Start the server with `ADMIN_TOKEN` unset or empty (`ADMIN_TOKEN=""`), then call `GET /admin/status` with and without an `Authorization: Bearer ...` header.

- **Expected**: `401 Unauthorized` in all cases; never permits open access.

### Scenario E — Token rotation (US3, SC-004)

Update `ADMIN_TOKEN` in `.env` to a new secret and restart the server.

- **Expected**: Requests using the retired token return `401 Unauthorized`; requests using the new token return `200 OK` with `{"status":"ok"}`.

### Scenario F — OpenAPI & `/docs` Parity (FR-009, SC-006)

Open `http://localhost:8000/docs` and confirm `/admin/status` appears under the `admin` tag, requires `adminBearerAuth` (`Authorization: Bearer`), and matches root `openapi.yaml`.
