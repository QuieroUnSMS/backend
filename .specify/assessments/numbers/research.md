# Idea Research: SMS Provider Numbers & Usage Schema

- **Slug**: numbers
- **Created**: 2026-12-14
- **Evidence confidence (overall)**: medium

## Users & Demand

- Core MVP requirement raised by Oscar Cedano (`<oscar.cedano@outlook.com>`) to persist which provider-supplied phone numbers were used, for which service (e.g., `google`, `facebook`, `youtube`, `other`), and by which user — [source: `.specify/assessments/numbers/intake.md`] (confidence: high, cited)
- Product charter defines QuieroUnSMS around purchasing temporary phone numbers for OTP/SMS verification across services (WhatsApp, Instagram, Telegram, TikTok, Facebook, etc.), listing "Temporary number purchase" and "Service and country selection" under MVP and "Number and SMS history (for logged users)" under Future (post-MVP) — [source: `docs/welcome.md` §1, §3] (confidence: high, cited)
- The existing identity data model explicitly anticipates future number/purchase records referencing `identities.id`, and currently only includes a placeholder `identity_purchase_history_entries` table storing a free-text `summary` string — [source: `src/app/models/identity.py`, `specs/001-user-registration/data-model.md`] (confidence: high, cited)
- No production usage metrics, customer interviews, or support tickets exist in this repository; demand signal comes exclusively from internal product definition — [source: repository inspection] (confidence: high, cited)

## Prior Art

### Internal (QuieroUnSMS)

- **Draft spec `002-phone-numbers` (Public Phone Number Catalog)**: A draft feature spec created on 2026-11-25 (no `plan.md`, `tasks.md`, or code implemented) proposed syncing available phone numbers from an SMS provider into an internal catalog with E.164 number, country, supported service, price, and availability status. This intake diverges from that draft by explicitly stating QuieroUnSMS will **not** manage numbers (providers supply them) and focusing only on recording number, service, and user linkage — [source: `specs/002-phone-numbers/spec.md`, `.specify/assessments/numbers/intake.md`] (confidence: high, cited)
- **Existing user/identity persistence (`001-user-registration`)**: Users (both `guest` and `registered`) are stored in the `identities` table keyed by UUID `id` (preserved across guest-to-registered upgrades), with child tables referencing `identities.id` via `ON DELETE RESTRICT`. Notably, an earlier `contacts` table (`001_create_contacts.py`) was dropped in `003_drop_contacts.py`, and `identities.phone_e164` (`002_create_identity_tables.py`) was dropped in `004_drop_identity_phone.py`, showing prior schema iterations when early assumptions changed — [source: `src/app/models/identity.py`, `alembic/versions/001_create_contacts.py`–`004_drop_identity_phone.py`, `specs/001-user-registration/data-model.md`] (confidence: high, cited)
- **Placeholder purchase history**: `identity_purchase_history_entries` (`id`, `identity_id`, `summary`, `created_at`) already exists as an append-only placeholder linked to `identities.id`, and is actively wired into `GET/POST /me/purchase-history` (`src/app/api/routes/me.py`), `IdentityService` (`src/app/services/identity_service.py`), `IdentityRepository` (`src/app/repositories/identity_repository.py`), `openapi.yaml`, `alembic/env.py`, and integration tests (`tests/integration/test_session_logout_api.py`) — [source: `src/app/models/identity.py`, `src/app/api/routes/me.py`, `src/app/services/identity_service.py`, `src/app/repositories/identity_repository.py`, `openapi.yaml`, `tests/integration/test_session_logout_api.py`] (confidence: high, cited)

### External

- **SMS-activation provider model (Grizzly SMS)**: Grizzly SMS (designated provider in the constitution and product charter) uses an on-demand activation API pattern (`getNumber` / `get_services`) where services are identified by extensible provider-defined string codes (e.g., `go`, `fb`, `wa`, `tg`) and numbers are leased/allocated on demand (`ACCESS_NUMBER:<activation_id>:<phone_number>`) rather than managed as owned inventory; raw provider responses commonly omit a leading `+` — [source: secondary web search summary of Grizzly SMS API behavior; external pages not directly fetched — ASSUMPTION for exact current payload contract] (confidence: medium, assumption)
- **Number recycling across users and services**: In temporary/virtual SMS reselling, providers and carriers recycle numbers over time, so the same phone number can legitimately appear in multiple usage events across different users, time windows, and services — [source: `.specify/assessments/numbers/intake.md`; general virtual-number domain behavior — ASSUMPTION for provider-specific reuse cadence] (confidence: medium, cited + assumption)

## Market & Context

- **Cost of doing nothing**: The backend currently implements only session and identity management (`session` and `me` routes plus identity/session tables). Without structured persistence for provider-supplied numbers, services, and user associations, the system cannot record or query which numbers a user received/used except via unstructured strings in `identity_purchase_history_entries` — [source: `src/app/main.py`, `src/app/models/identity.py`] (confidence: high, cited)
- **Reseller operating model**: Because QuieroUnSMS resells numbers from external SMS providers rather than operating telecom inventory, number lifecycle and availability remain external to this schema — [source: `docs/welcome.md` §1, `.specify/assessments/numbers/intake.md`] (confidence: high, cited)
- **Database visualization workflow**: Local development includes SchemaSpy and `erd-ui` in Docker Compose to inspect PostgreSQL table relationships directly from the live schema — [source: `docker-compose.yml`] (confidence: high, cited)

## Data & Constraints

- **Mandatory stack**: PostgreSQL 18.7, SQLAlchemy (`>=2.0.36`), Alembic (`>=1.14.0`), Python `>=3.15.2,<3.16`, FastAPI, Pydantic, Pytest — [source: `.specify/memory/constitution.md`, `pyproject.toml`, `docker-compose.yml`] (confidence: high, cited)
- **Engineering principles**: Constitution mandates TDD (Principle I), Layered Architecture with Service–Repository pattern (Principle II — data access isolated in repositories backed by SQLAlchemy), and root `openapi.yaml` contract parity (Principle VI) for any HTTP API changes — [source: `.specify/memory/constitution.md`] (confidence: high, cited)
- **User foreign key target**: Existing user records live in `identities` (`id: UUID`, representing both guest and registered users) — [source: `src/app/models/identity.py`, `specs/001-user-registration/data-model.md`] (confidence: high, cited)
- **Multi-use phone numbers**: Intake confirms the same phone number can be used multiple times over time by the same user, by different users, or across different services — meaning phone numbers cannot be assumed globally unique per usage record — [source: `.specify/assessments/numbers/intake.md`] (confidence: high, cited)
- **Extensible service identifiers**: Service values (`google`, `facebook`, `youtube`, `other`, etc.) are flat (no category hierarchy) and supplied by external SMS providers, requiring extensibility without hard-coded closed lists — [source: `.specify/assessments/numbers/intake.md`] (confidence: high, cited)
- **Phone format precedent**: Earlier migrations (`001_create_contacts.py`, `002_create_identity_tables.py`) and `specs/002-phone-numbers/spec.md` standardized on E.164 (`VARCHAR(16)` with leading `+`), whereas some raw SMS provider APIs return digits without `+` — [source: `alembic/versions/001_create_contacts.py`, `specs/002-phone-numbers/spec.md`, secondary web search (ASSUMPTION for provider format)] (confidence: medium, cited + assumption)
- **Constitution compliance & privacy requirements**: Constitution Principle IV requires data minimization (explicitly covering *"temporary numbers in use"*), Principle V requires acceptable-use enforcement/suspension support, and the Development Workflow states that features touching accounts, SMS retention, or number lifecycle MUST include a compliance checklist (acceptable use, data minimization, retention/deletion) in the feature plan — [source: `.specify/memory/constitution.md` §IV, §V, Development Workflow] (confidence: high, cited)
- **Blast radius of replacing `identity_purchase_history_entries`**: Replacing `identity_purchase_history_entries` affects existing application code beyond migrations — specifically `IdentityPurchaseHistoryEntry` (`src/app/models/identity.py`), `IdentityRepository.list_purchases`/`add_purchase` (`src/app/repositories/identity_repository.py`, `protocols.py`), `IdentityService.list_purchases`/`add_purchase` (`src/app/services/identity_service.py`), `GET/POST /me/purchase-history` (`src/app/api/routes/me.py`), `openapi.yaml` (Constitution Principle VI parity), `alembic/env.py`, and integration tests (`tests/integration/test_session_logout_api.py`) — [source: codebase grep and file reads] (confidence: high, cited)
- **Scale & traffic data**: No projected row volumes, request rates, or concurrency benchmarks exist in the repository — [source: repository inspection] (confidence: high, cited gap)

## Evidence Against the Idea

- **Risk of premature schema before provider integration**: Intake puts SMS provider integration out of scope while relying on providers as the source of service identifiers, phone number strings, and activation IDs. Finalizing a schema before implementing the provider purchase/activation flow still carries schema-churn risk (similar to earlier `contacts` and `identities.phone_e164` migrations that were later dropped) if provider workflows require additional columns (e.g., provider name, country, currency, status) — [source: `.specify/assessments/numbers/intake.md`, `alembic/versions/001_create_contacts.py`–`004_drop_identity_phone.py`; ASSUMPTION regarding future provider integration churn] (confidence: medium, cited + assumption)
- **API / contract breakage when replacing `identity_purchase_history_entries`**: Dropping `identity_purchase_history_entries` while scoping delivery to schema/migration/model only (no new HTTP API endpoints) will break the currently wired `GET/POST /me/purchase-history` endpoints, `IdentityService`/`IdentityRepository` methods, integration tests, and `openapi.yaml` parity (Constitution Principle VI) unless those placeholder endpoints and tests are cleanly removed or updated in the same change — [source: `src/app/api/routes/me.py`, `openapi.yaml`, `tests/integration/test_session_logout_api.py`, `.specify/memory/constitution.md` §VI] (confidence: high, cited)
- **MVP scope & constitution alignment tension**:
  - Constitution Principle III and `docs/welcome.md` §3 classify persistent number/SMS history for logged-in users as **post-MVP**, while MVP Priority 1 is purchase, service/country selection, provider integration, and real-time SMS visibility. Replacing the placeholder purchase-history table with a real number-purchase record brings it closer to MVP purchase tracking, though no purchase flow consumes it yet — [source: `.specify/memory/constitution.md` §III, `docs/welcome.md` §3] (confidence: high, cited)
  - Indefinite retention ("keep indefinitely") is consistent with `001-user-registration`'s v1 policy for guest/history rows, but will still require a documented compliance checklist in the feature plan per Constitution Development Workflow — [source: `.specify/memory/constitution.md` Development Workflow, `specs/001-user-registration/data-model.md`] (confidence: high, cited)
- **Raw provider phone strings without normalization**: Storing phone numbers as whatever raw string an SMS provider sends avoids parsing failures today, but if multiple providers are added later (some with `+`, some without, or differing formatting), querying or deduplicating by phone number across providers could become inconsistent — [source: `.specify/assessments/numbers/research.md` product clarification; ASSUMPTION on multi-provider formatting variance] (confidence: medium, assumption)

## Gaps & Open Questions

- **Resolved (product)**: `specs/002-phone-numbers/spec.md` (Public Phone Number Catalog) is a separate future feature, not superseded by this work.
- **Resolved (product)**: This schema will **replace** the existing placeholder `identity_purchase_history_entries` table.
- **Resolved (product)**: In addition to phone number, service, and user ID, the schema will also record **price** and **provider activation ID** (plus standard technical columns like primary key / `created_at` to be confirmed in design).
- **Resolved (product)**: Phone numbers will be stored as the **raw string** sent by the provider; services will be stored as **normalized readable names** (e.g., `google`, `facebook`, `youtube`, `other`).
- **Resolved (product)**: Retention stance for compliance is **keep indefinitely** (no automated purge in v1).
- **Resolved (product)**: Delivery scope is **only the database schema, Alembic migration, and SQLAlchemy model** — do not expose any new HTTP API endpoints.
- **Resolved (product)**: When replacing `identity_purchase_history_entries`, remove the existing placeholder `GET/POST /me/purchase-history` endpoints, their `openapi.yaml` entries, associated `IdentityService`/`IdentityRepository` placeholder methods, and referencing tests in the same change set.
- **Resolved (product)**: Store the currency code in a separate column alongside `price`.

## Sources

- `.specify/assessments/numbers/intake.md` (repo path, policy: n/a)
- `docs/welcome.md` (repo path, policy: n/a)
- `.specify/memory/constitution.md` (repo path, policy: n/a)
- `specs/002-phone-numbers/spec.md` (repo path, policy: n/a)
- `specs/001-user-registration/data-model.md` (repo path, policy: n/a)
- `src/app/models/identity.py` (repo path, policy: n/a)
- `src/app/api/routes/me.py` (repo path, policy: n/a)
- `src/app/services/identity_service.py` (repo path, policy: n/a)
- `src/app/repositories/identity_repository.py` (repo path, policy: n/a)
- `src/app/repositories/protocols.py` (repo path, policy: n/a)
- `src/app/main.py` (repo path, policy: n/a)
- `openapi.yaml` (repo path, policy: n/a)
- `tests/integration/test_session_logout_api.py` (repo path, policy: n/a)
- `alembic/env.py` (repo path, policy: n/a)
- `alembic/versions/001_create_contacts.py` (repo path, policy: n/a)
- `alembic/versions/002_create_identity_tables.py` (repo path, policy: n/a)
- `alembic/versions/003_drop_contacts.py` (repo path, policy: n/a)
- `alembic/versions/004_drop_identity_phone.py` (repo path, policy: n/a)
- `pyproject.toml` (repo path, policy: n/a)
- `docker-compose.yml` (repo path, policy: n/a)
- Grizzly SMS API (`getNumber` / `get_services` conventions) — secondary web search summary only; external redirect URLs not fetched (policy: auto-refused / fetch skipped per URL Trust Policy)
