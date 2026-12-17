# Implementation Plan: Token-Protected Admin Routes

**Branch**: `005-admin-routes` | **Date**: 2026-12-17 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/005-admin-routes/spec.md`, plus user directives to define the admin token in `.env` (documented in `.env.example`) and authenticate via standard `Authorization: Bearer <token>`.

## Summary

Establish a reusable, **token-protected administrative route foundation** (`/admin` router namespace + initial `GET /admin/status` verification endpoint) secured by a **single static operator-configured administrative token** (`ADMIN_TOKEN`) defined in `.env` (documented in `.env.example`) and loaded via `pydantic-settings` as `SecretStr | None = None`. Callers authenticate using standard `Authorization: Bearer <admin_token>` (`HTTPBearer` with dedicated OpenAPI scheme `adminBearerAuth`). Token verification runs in a dedicated `AdminAuthService` using constant-time byte comparison (`secrets.compare_digest`), fails closed when `ADMIN_TOKEN` is missing or blank, strictly isolates admin bearer validation from customer session bearer validation, performs no access-attempt logging, and maintains strict OpenAPI 3.1 contract parity in root `openapi.yaml` (`0.5.0`).

## Technical Context

**Language/Version**: Python 3.15.2

**Primary Dependencies**: FastAPI, Pydantic v2 (`SecretStr`, `BaseModel`), `pydantic-settings` (`.env` loading), Uvicorn, Pytest, HTTPX (existing project dependencies — zero new dependencies required)

**Storage**: N/A — configuration-driven single static token loaded from `.env` / environment variables; no database tables or Alembic migrations required (existing PostgreSQL 18.7 tables remain unchanged)

**Testing**: Pytest (`tests/unit` for `AdminAuthService`, `verify_constant_time_token`, and `.env` `Settings` loading; `tests/integration` for `/admin/status`, fail-closed config, rotation, cross-credential isolation with customer sessions, and OpenAPI parity)

**Target Platform**: Linux / WSL2 server running FastAPI via Uvicorn

**Project Type**: Web service (HTTP API)

**Performance Goals**: Constant-time in-memory secret comparison (< 1 ms overhead per admin request; zero database lookups on admin auth)

**Constraints**: Standard `Authorization: Bearer` header (`HTTPBearer`, OpenAPI `adminBearerAuth`); thin API routers/dependencies (`API → AdminAuthService → core/security`); fail-closed when `ADMIN_TOKEN` is missing/blank; exact constant-time match; zero secret leakage in responses/logs; no attempt audit logging; Spanish error messages (`"Token de administrador no válido o ausente"`); exact OpenAPI contract parity with root `openapi.yaml`

**Scale/Scope**: 1 admin router namespace (`/admin`), 1 initial foundation route (`GET /admin/status`), 1 static `.env` setting (`ADMIN_TOKEN`), 0 database migrations, 3 user stories

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / Constraint | Plan compliance |
|------------------------|-----------------|
| I. Test-Driven Development (NON-NEGOTIABLE) | Unit tests (`AdminAuthService`, constant-time helper, `.env` `Settings`) and integration tests (admin route auth, fail-closed, rotation, customer session isolation, OpenAPI parity) written first in Red–Green–Refactor order |
| II. Layered Architecture with Service–Repository Pattern | Thin `admin.py` router and `dependencies.py` guard delegate token verification business logic to `AdminAuthService` (`services/admin_auth_service.py`) and `core/security.py`; no repository layer needed because no database persistence is involved |
| III. MVP-First Product Scope | Strictly bounded to reusable admin foundation (`/admin` namespace + `GET /admin/status` + single static `.env` token); domain-specific admin routes, multi-token rotation, RBAC, and audit logging explicitly deferred/excluded |
| IV. Privacy and Minimal PII | Zero PII collected, zero database storage added, zero access-attempt logging |
| V. Legal Compliance and Acceptable Use | Establishes the secure token-gated administrative surface for future compliance/moderation capabilities without altering existing customer suspension rules |
| VI. OpenAPI Contract Parity | Feature contract authored in [contracts/openapi.yaml](./contracts/openapi.yaml); merged into root `openapi.yaml` (version `0.5.0`) in the same change set and verified by `tests/integration/test_openapi_parity.py` |
| Technical Constraints | Python 3.15.2, FastAPI, Pydantic v2 (`SecretStr`, `BaseModel`), `pydantic-settings` (`.env`), Pytest, OpenAPI 3.1 at root `openapi.yaml`, Spanish API error message; zero new dependencies |
| Accounts/SMS/Numbers Compliance Checklist | N/A — feature does not modify accounts, SMS retention, or number lifecycle persistence |

**Pre-Phase 0 gate**: PASS

**Post-Phase 1 gate**: PASS — [research.md](./research.md), [data-model.md](./data-model.md), [contracts/openapi.yaml](./contracts/openapi.yaml), and [quickstart.md](./quickstart.md) uphold all six constitutional principles with zero violations.

## Project Structure

### Documentation (this feature)

```text
specs/005-admin-routes/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/
│   └── openapi.yaml     # Phase 1 output (merge into root openapi.yaml on implement)
├── checklists/
│   └── requirements.md  # Spec quality checklist
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

HTTP contract: merge [contracts/openapi.yaml](./contracts/openapi.yaml) into root `openapi.yaml` (bump `info.version` to `0.5.0`).  
Environment template: update root `.env.example` to document `ADMIN_TOKEN=`.

```text
.env.example                             # Document ADMIN_TOKEN= placeholder for local/prod .env
openapi.yaml                             # Canonical OpenAPI 3.1 contract (bump to 0.5.0, add /admin/status & adminBearerAuth)

src/app/
├── main.py                              # Register admin.router, InvalidAdminTokenError handler (401), version 0.5.0
├── core/
│   ├── config.py                        # Add Settings.admin_token: SecretStr | None = None (from .env ADMIN_TOKEN)
│   ├── exceptions.py                    # Add InvalidAdminTokenError
│   └── security.py                      # Add verify_constant_time_token(presented, expected) using secrets.compare_digest
├── schemas/
│   └── admin.py                         # New: AdminStatusRead Pydantic response model
├── services/
│   └── admin_auth_service.py            # New: AdminAuthService (fail-closed, exact constant-time validation, no attempt logging)
└── api/
    ├── dependencies.py                  # Add HTTPBearer(bearerFormat="opaque", scheme_name="adminBearerAuth", auto_error=False), get_app_settings, get_admin_auth_service, require_admin_token
    └── routes/
        └── admin.py                     # New: APIRouter(prefix="/admin", dependencies=[Depends(require_admin_token)]) + GET /admin/status

tests/
├── unit/
│   └── test_admin_auth_service.py       # New: unit tests for AdminAuthService, verify_constant_time_token, and .env Settings loading
└── integration/
    ├── test_admin_routes_api.py         # New: integration tests for /admin/status, fail-closed, rotation, router inheritance, customer session isolation
    └── test_openapi_parity.py           # Update: assert /admin/status, getAdminStatus, adminBearerAuth, and AdminStatusRead parity
```

**Structure Decision**: Admin authentication and routes follow the existing `src/app/` single-package layered layout (`api/routes`, `api/dependencies`, `services`, `schemas`, `core`), keeping all administrative routes grouped under `src/app/api/routes/admin.py` with router-level bearer token enforcement.

## Complexity Tracking

*(empty — no constitution violations requiring justification)*
