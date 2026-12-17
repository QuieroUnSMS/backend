# Implementation Plan: Provider-Supplied Number Usage Persistence

**Branch**: `004-numbers` | **Date**: 2026-12-17 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/004-numbers/spec.md`

## Summary

Replace the obsolete free-text `identity_purchase_history_entries` placeholder table (and its temporary `GET/POST /me/purchase-history` routes, schemas, service/repository methods, and OpenAPI entries) with a two-table PostgreSQL 18.7 / SQLAlchemy 2.x persistence model (`services` and `numbers`) managed via reversible Alembic migration `006_replace_purchase_history_with_numbers.py` (revision `006_add_numbers_tables`), paired with codebase-defined external SMS providers (`SmsProvider`, starting with `GrizzlySMS`) whose API keys are supplied via environment variables (`GRIZZLY_SMS_API_KEY` in `Settings`). `services` is an extensible canonical registry (`name` normalized trimmed + lowercase and unique), while `numbers` records timestamped, non-unique codebase-defined `provider`, raw provider phone numbers, exact non-negative decimal `price`, uppercase ISO 4217 `currency`, non-unique `provider_activation_id`, and `ON DELETE RESTRICT` foreign keys to `identities` and `services`. Deliver strictly persistence and provider configuration artifacts plus placeholder retirement — expose **zero new HTTP API endpoints** — following **TDD** (Red–Green–Refactor) and maintaining exact OpenAPI parity with root `openapi.yaml`.

## Technical Context

**Language/Version**: Python 3.15.2 (`>=3.15.2,<3.16`)

**Primary Dependencies**: SQLAlchemy 2.x (`>=2.0.36`), Alembic (`>=1.14.0`), `psycopg[binary]` (`>=3.2.0`), FastAPI (`>=0.115.0`), Pydantic v2 (`>=2.9.0`), Pytest (`>=8.3.0`), `httpx` (`>=0.28.0`)

**Storage**: PostgreSQL 18.7 — Alembic migration `006_replace_purchase_history_with_numbers.py` (revision `006_add_numbers_tables`, revising `005_add_session_revoked_at`) drops `identity_purchase_history_entries` and creates `services` and `numbers` (see [data-model.md](./data-model.md)); SMS providers (`SmsProvider`) and their env-var API keys (`GRIZZLY_SMS_API_KEY`) live in codebase/config, not the database

**Testing**: Pytest (`>=8.3.0`); unit tests for ORM model normalization/validation (`tests/unit/test_number_models.py`), PostgreSQL integration tests for constraints, multi-use recycling, `ON DELETE RESTRICT`, migration upgrade/downgrade reversibility, logout preservation, and OpenAPI parity (`tests/integration/test_number_persistence.py`, updated `tests/integration/test_identity_api.py`, `tests/integration/test_session_logout_api.py`, `tests/integration/test_openapi_parity.py`)

**Target Platform**: Linux server / Docker Compose local development environment (PostgreSQL 18.7 + SchemaSpy ERD)

**Project Type**: Web service backend (persistence-only vertical slice + legacy placeholder API retirement)

**Performance Goals**: Indexed FK, phone-number, provider-activation-ID, and chronological `(identity_id, created_at)` lookups; zero full-table scans on common per-user or per-number queries

**Constraints**: Persistence-only scope (zero new HTTP endpoints); dual-layer validation (SQLAlchemy `@validates` + PostgreSQL `CHECK`/`UNIQUE`/`FK` constraints); exact decimal monetary storage (`NUMERIC(12, 4)`); ISO 4217 uppercase 3-letter currency (`^[A-Z]{3}$`); raw provider phone strings preserved verbatim (no E.164 rewriting); `ON DELETE RESTRICT` referential integrity; indefinite v1 retention; exact OpenAPI parity with root `openapi.yaml`

**Scale/Scope**: 2 new tables (`services`, `numbers`), 1 dropped placeholder table (`identity_purchase_history_entries`), 1 reversible Alembic migration (`006_add_numbers_tables`), 1 new ORM/enum module (`src/app/models/numbers.py`), env-var provider API key config (`src/app/core/config.py`, `.env.example`), removal of 2 obsolete placeholder routes + 2 Pydantic schemas + 2 repo/service methods, OpenAPI `0.3.0` → `0.4.0` contract update

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / Constraint | Plan compliance |
|------------------------|-----------------|
| I. Test-Driven Development (NON-NEGOTIABLE) | Unit tests (ORM validators) and PostgreSQL integration tests (persistence, DB constraints, multi-use recycling, `ON DELETE RESTRICT`, migration upgrade/downgrade, logout preservation, placeholder removal, OpenAPI parity) written first per story P1 → P2 before implementation; see [quickstart.md](./quickstart.md) |
| II. Layered Architecture with Service–Repository Pattern | Persistence-only slice: adds SQLAlchemy ORM models (`src/app/models/numbers.py`) and Alembic migration with zero new routes or services; retires obsolete placeholder methods cleanly across all existing layers (route → schema → service → repository protocol/impl → ORM) without bypassing layering |
| III. MVP-First Product Scope | Strictly bounded to core MVP persistence foundation requested by product owner; defers SMS provider API integrations (Grizzly SMS), public catalog (`002-phone-numbers`), real-time SMS delivery, and new HTTP APIs |
| IV. Privacy and Minimal PII | Stores only minimal attributes needed for provider-supplied number attribution (identity FK, service FK, codebase-defined provider identifier, raw number, price, currency, activation ID, timestamp); collects zero new user PII, zero SMS message payloads, and zero database-stored API keys |
| V. Legal Compliance and Acceptable Use | Retains `identities.id` attribution with `ON DELETE RESTRICT` and chronological `created_at` timestamps to support acceptable-use traceability without enabling number resale/sharing; see Compliance Checklist below |
| VI. OpenAPI Contract Parity | Retiring `GET/POST /me/purchase-history` updates root `openapi.yaml` (from [contracts/openapi.yaml](./contracts/openapi.yaml)) and bumps `app.version` (`0.3.0` → `0.4.0`) in the same change set, enforced by `tests/integration/test_openapi_parity.py` |
| Technical Stack Table | Python 3.15.2, PostgreSQL 18.7, SQLAlchemy 2.x, Alembic, FastAPI, Pydantic v2, Pytest, root `openapi.yaml` |
| Number & Account Compliance Checklist | Included below (acceptable use, data minimization, retention/deletion) |

**Pre-Phase 0 gate**: PASS — no constitution violations or new dependencies required.

**Post-Phase 1 gate**: PASS — [research.md](./research.md), [data-model.md](./data-model.md), [contracts/openapi.yaml](./contracts/openapi.yaml), and [quickstart.md](./quickstart.md) satisfy all 6 Core Principles, Technical Constraints, and Development Workflow requirements with zero unjustified complexity.

## Number Lifecycle & Account Compliance Checklist

- **Acceptable use**: Number usage records durably attribute each external provider allocation (`provider`, `provider_activation_id`, `phone_number`, `service_id`, `created_at`) to a single `identities.id`. Existing suspension enforcement (`identities.suspended_at`) remains untouched, and `ON DELETE RESTRICT` prevents erasing attribution while usage records exist. No public API surface is exposed that allows number transfer, resale, or cross-user visibility.
- **Data minimization**: Only operational attributes required for number usage attribution are persisted. No SMS OTP message bodies, no user phone numbers, no payment card/bank details, and no external provider API credentials are stored in the database (provider API keys are injected strictly via environment variables such as `GRIZZLY_SMS_API_KEY`).
- **Retention & deletion**: Services and number usage records are retained indefinitely in v1 (no automated purge, consistent with `001-user-registration` `FR-013` for guest identities). Session logout (`DELETE /session`) invalidates only `session_credentials.revoked_at` and preserves all `numbers` rows intact (`FR-011`). Legacy `identity_purchase_history_entries` is destructively dropped in pre-launch MVP with explicit product approval.

## Project Structure

### Documentation (this feature)

```text
specs/004-numbers/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/
│   └── openapi.yaml     # Phase 1 output (post-retirement contract to sync into root openapi.yaml)
├── checklists/
│   └── requirements.md  # Spec quality checklist
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

HTTP contract: sync [contracts/openapi.yaml](./contracts/openapi.yaml) into `openapi.yaml` at repository root (removing `/me/purchase-history` and `PurchaseHistoryEntry`/`PurchaseHistoryCreate`; version `0.4.0`).

```text
.env.example                                                   # Document GRIZZLY_SMS_API_KEY environment variable
openapi.yaml                                                   # Remove /me/purchase-history & placeholder schemas; bump version to 0.4.0

alembic/
├── env.py                                                     # Remove IdentityPurchaseHistoryEntry; import Service, Numbers
└── versions/
    └── 006_replace_purchase_history_with_numbers.py           # Revision 006_add_numbers_tables: drop identity_purchase_history_entries; create services, numbers

src/app/
├── main.py                                                    # Import app.models.numbers for Base.metadata; bump FastAPI version to 0.4.0
├── core/
│   └── config.py                                              # Add GRIZZLY_SMS_API_KEY setting & get_provider_api_key(SmsProvider)
├── api/
│   └── routes/
│       └── me.py                                              # Remove GET/POST /me/purchase-history & unused imports
├── models/
│   ├── identity.py                                            # Remove IdentityPurchaseHistoryEntry
│   └── numbers.py                                             # Add SmsProvider enum + Service, Numbers SQLAlchemy models + @validates hooks
├── repositories/
│   ├── protocols.py                                           # Remove list_purchases & add_purchase from IdentityRepositoryProtocol
│   └── identity_repository.py                                 # Remove list_purchases & add_purchase from SqlAlchemyIdentityRepository
├── schemas/
│   └── identity.py                                            # Remove PurchaseHistoryCreate & PurchaseHistoryEntry
└── services/
    └── identity_service.py                                    # Remove list_purchases & add_purchase from IdentityService

tests/
├── unit/
│   └── test_number_models.py                                  # Unit tests for SmsProvider, Settings API key env loading, Service, Numbers validation
└── integration/
    ├── test_number_persistence.py                             # PostgreSQL tests: CRUD, DB CHECK/UNIQUE/FK RESTRICT, multi-use recycling, Alembic upgrade/downgrade
    ├── test_identity_api.py                                   # Update to remove /me/purchase-history calls & assert /me/purchase-history returns 404
    ├── test_session_logout_api.py                             # Update to assert logout preserves Numbers rows & remove /me/purchase-history checks
    └── test_openapi_parity.py                                 # Assert parity with openapi.yaml (0.4.0) & absence of /me/purchase-history and new number endpoints
```

**Structure Decision**: Extend the existing single-package backend under `src/app/`, `alembic/`, and `tests/` with a dedicated `src/app/models/numbers.py` module for the new persistence entities, without introducing new packages, external dependencies, or speculative service/API layers.

## Complexity Tracking

*(empty — no constitution violations requiring justification)*
