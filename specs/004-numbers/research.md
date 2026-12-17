# Research & Technical Decisions: Provider-Supplied Number Usage Persistence

**Feature**: `004-numbers` | **Date**: 2026-12-17 | **Spec**: [spec.md](./spec.md)

## Decision 1: Two-Table Relational Model (`services`, `numbers`) + Codebase-Defined `SmsProvider`

- **Decision**: Model persistence using two dedicated tables in `src/app/models/numbers.py` paired with a codebase-defined provider enum and environment-variable API key configuration:
  1. `services` (`Service`) — extensible database registry of canonical verification service names (`google`, `facebook`, `youtube`, `other`, etc.).
  2. `SmsProvider` (`StrEnum` in `src/app/models/numbers.py`) — codebase-defined external SMS providers starting with `GRIZZLY_SMS = "grizzly_sms"` (`display_name = "GrizzlySMS"`), with API keys supplied via environment variables (`GRIZZLY_SMS_API_KEY` in `Settings` / `src/app/core/config.py`, documented in `.env.example`).
  3. `numbers` (`Numbers`) — append-only usage events linking `identities.id` and `services.id`, storing the canonical `provider` string directly alongside `phone_number`, `price`, `currency`, `provider_activation_id`, and `created_at`.
- **Rationale**:
  - Matches the approved Concept Option B plus the 2026-12-17 product decision that external SMS providers are defined in code (along with env-var API keys) rather than managed in a database `providers` table, because integrating a new SMS provider always requires new adapter code and secrets configuration anyway.
  - Keeps `services` dynamically extensible in PostgreSQL without migrations or closed `ENUM` types as providers surface new target platforms, while keeping repeated usages of recycled phone numbers multi-row and chronologically ordered.
  - Renders cleanly in the project's SchemaSpy / `erd-ui` workflow (`docker-compose.yml`).
- **Alternatives considered**:
  - Database `providers` table: initially considered and rejected on 2026-12-17 because providers require codebase integrations and environment-variable API keys rather than runtime DB rows.
  - PostgreSQL `ENUM` type for `services` or `numbers.provider`: rejected for `services` because `FR-001` requires runtime extensibility, and avoided for `numbers.provider` (`VARCHAR(100)` + normalized check + Python `SmsProvider` validation) so adding a new provider in code requires zero PostgreSQL `ALTER TYPE` migrations.

## Decision 2: Dual-Layer Normalization and Database Constraints

- **Decision**: Enforce normalization and domain invariants at **both** the SQLAlchemy ORM layer (`@validates` hooks) and PostgreSQL 18.7 table `CHECK` / `UNIQUE` constraints:
  - `services.name`: ORM trims whitespace, lowercases, and rejects blank values (`ValueError`); PostgreSQL enforces `CHECK (btrim(name) <> '' AND name = lower(btrim(name)))` and `UNIQUE (name)`.
  - `numbers.provider`: ORM trims whitespace, lowercases, and validates membership in `SmsProvider` (rejecting blank or unknown providers with `ValueError`); PostgreSQL enforces `CHECK (btrim(provider) <> '' AND provider = lower(btrim(provider)))`.
  - `numbers.phone_number`: Preserved verbatim as the raw provider string (no trimming or E.164 rewriting); ORM and PostgreSQL (`CHECK (btrim(phone_number) <> '')`) reject empty or whitespace-only values.
  - `numbers.provider_activation_id`: Preserved as an opaque non-empty string, **non-unique**; ORM and PostgreSQL (`CHECK (btrim(provider_activation_id) <> '')`) reject blank values.
  - `numbers.price`: Stored as `NUMERIC(12, 4)` (`Decimal` in Python) with `CHECK (price >= 0)` and ORM validation rejecting negative values, booleans, or NaN/Infinity while allowing `0`.
  - `numbers.currency`: Stored as `VARCHAR(3)` with PostgreSQL regex constraint `CHECK (currency ~ '^[A-Z]{3}$')` and ORM validation rejecting non-ISO-4217 3-letter uppercase alphabetic strings.
- **Rationale**:
  - Because this slice delivers schema + Alembic migration + SQLAlchemy models without HTTP endpoints or application services, enforcing invariants at both ORM and PostgreSQL levels guarantees invalid data is rejected whether written through SQLAlchemy models or directly via SQL.
  - `NUMERIC(12, 4)` provides exact arbitrary-precision decimal arithmetic (avoiding IEEE-754 floating-point drift) and comfortably supports fractional-cent wholesale/retail SMS provider pricing (e.g., `0.0850 USD` or `15.5000 MXN`) up to `99,999,999.9999`.
- **Alternatives considered**:
  - Integer minor units (cents): rejected because SMS provider prices frequently include sub-cent precision (3–4 decimal places in USD) and the spec explicitly calls for exact non-negative decimal amounts.
  - Application-only validation without PostgreSQL `CHECK` constraints: rejected because direct database writes or future raw queries could violate canonical naming or price/currency invariants.
  - `CITEXT` extension for `name`: rejected to avoid introducing PostgreSQL extension dependencies when canonical lowercase storage + standard `UNIQUE` + `CHECK (name = lower(btrim(name)))` works natively and indexes cleanly in PostgreSQL 18.7.

## Decision 3: Referential Integrity & Indexing Strategy

- **Decision**:
  - Use `UUID` primary keys (`Uuid(as_uuid=True)`, `default=uuid.uuid4`) and `TIMESTAMPTZ` `created_at` (`server_default=func.now()`) across both tables, matching `src/app/models/identity.py`.
  - Apply `ON DELETE RESTRICT` on both foreign keys in `numbers` (`identity_id → identities.id`, `service_id → services.id`).
  - Create non-unique B-tree indexes on:
    - `numbers (identity_id, created_at)` — chronological history queries per user.
    - `numbers (service_id)` — FK lookup and service-based reporting.
    - `numbers (provider)` — provider-based reporting and lookups.
    - `numbers (phone_number)` — chronological lookups across recycled usages of the same number.
    - `numbers (provider_activation_id)` — fast lookup by external provider activation ID when SMS webhooks/polling arrive later.
- **Rationale**:
  - `ON DELETE RESTRICT` satisfies `FR-008` and matches the exact FK convention already established on `session_credentials`, `identity_checkout_states`, and the retired `identity_purchase_history_entries`.
  - Indexing FK columns and `provider`/`phone_number`/`provider_activation_id` ensures referential delete checks and future MVP lookup queries remain fast without enforcing unwanted uniqueness.
- **Alternatives considered**:
  - `ON DELETE CASCADE`: rejected because `FR-008` and `FR-011` require preventing deletion of referenced identities and services under indefinite v1 retention.
  - Composite unique constraint on `(provider, provider_activation_id)`: rejected because the product owner explicitly confirmed keeping `provider_activation_id` non-unique.

## Decision 4: Retiring `identity_purchase_history_entries` and `/me/purchase-history`

- **Decision**:
  - In Alembic migration `006_replace_purchase_history_with_numbers.py` (revision `006_add_numbers_tables`, revising `005_add_session_revoked_at`), drop `identity_purchase_history_entries` (guarded with `has_table` in `upgrade()`, recreated cleanly in `downgrade()`) and create `services` and `numbers`.
  - Remove `IdentityPurchaseHistoryEntry` from `src/app/models/identity.py` and `alembic/env.py` (registering `Service` and `Numbers` in `alembic/env.py` and `src/app/main.py`).
  - Remove obsolete placeholder code:
    - `PurchaseHistoryCreate` and `PurchaseHistoryEntry` from `src/app/schemas/identity.py`.
    - `GET /me/purchase-history` and `POST /me/purchase-history` from `src/app/api/routes/me.py`.
    - `list_purchases` and `add_purchase` from `IdentityService`, `IdentityRepositoryProtocol`, and `SqlAlchemyIdentityRepository`.
    - `/me/purchase-history` path and `PurchaseHistoryEntry`/`PurchaseHistoryCreate` schemas from root `openapi.yaml`, bumping API version `0.3.0` → `0.4.0` in both `openapi.yaml` and `src/app/main.py`.
  - Update existing integration tests (`tests/integration/test_identity_api.py`, `tests/integration/test_session_logout_api.py`, `tests/integration/test_openapi_parity.py`) to reflect removal of `/me/purchase-history` and verify that logout preserves recorded `Numbers` rows in PostgreSQL (`FR-011`).
- **Rationale**:
  - Directly satisfies `FR-012`, `FR-013`, `FR-014`, and Constitution Principle VI (OpenAPI Contract Parity verified by `tests/integration/test_openapi_parity.py`).
  - Pre-launch destructive drop is explicitly approved (`spec.md` Assumptions); recreating the dropped table in `downgrade()` preserves full migration reversibility (`SC-004`).
- **Alternatives considered**:
  - Leaving `GET/POST /me/purchase-history` stubbed or returning `501`: rejected because product decision explicitly requires removing the obsolete placeholder endpoints and exposing zero new HTTP endpoints.

## Decision 5: Persistence-Only Slice Alignment with Layered Architecture

- **Decision**: Deliver only SQLAlchemy ORM models (`src/app/models/numbers.py`), Alembic migration (`alembic/versions/006_replace_purchase_history_with_numbers.py`), placeholder retirement across existing identity layers/OpenAPI, and thorough unit + PostgreSQL integration + migration tests — without adding speculative `NumbersRepository`, `NumbersService`, or HTTP routes.
- **Rationale**:
  - Explicitly requested by the product owner ("Only database schema, alembic migration and SQLAlchemy model, don't expose any HTTP API endpoints") and specified in `FR-013` / `SC-005`.
  - Does not violate Constitution Principle II: no route or service bypasses repositories (no new routes/services are added), and upcoming SMS provider / purchase features will introduce dedicated repositories and services over `Service`, `SmsProvider`, and `Numbers`.
- **Alternatives considered**:
  - Adding an unused `NumbersRepository`: rejected as speculative code without a calling use case (risking dead code ahead of provider integration).
