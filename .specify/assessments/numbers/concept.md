# Concept: Provider-Supplied Number Usage Persistence

- **Slug**: numbers
- **Created**: 2026-12-14
- **Recommended option**: Option B — Extensible service registry + number usage records

## Options

### Option A — Smallest: Single flat usage-record log

- **Sketch**: Replace the obsolete free-text purchase-history placeholder with a single self-contained usage-event persistence record. Each time a user uses a provider-supplied number, one record captures the user identity, the raw phone number string as received from the provider, the lowercase-trimmed readable service name directly as text, the price, the currency code, the provider activation ID, and the creation timestamp. Retire the placeholder `/me/purchase-history` routes, OpenAPI contract entries, and obsolete tests in the same change, exposing no new HTTP endpoints.
- **Appetite**: small (1–2 days)
- **Trade-offs**: Wins minimal footprint, zero indirection on write, immediate extensibility for any new service name, and effortless support for repeated use of the same recycled phone number across users and services. Sacrifices a canonical source of truth for services — nothing beyond write-time normalization prevents inconsistent or synonymous service labels (e.g., `youtube` vs. `yt`) from fragmenting records, and introducing per-service attributes or provider-code mappings later would require a backfill migration.
- **Rabbit holes**: Adding speculative provider/country/status fields before provider integration exists; introducing E.164 phone parsing despite raw-string policy; building replacement HTTP endpoints when the slice is persistence-only.

### Option B — Extensible service registry + number usage records

- **Sketch**: Replace the free-text purchase-history placeholder with a lightweight two-concept persistence structure: an extensible registry of canonical, lowercase-trimmed readable services (e.g., `google`, `facebook`, `youtube`, `other`) that grows dynamically as providers introduce services, paired with an append-only number-usage record linking a user identity and a service alongside the raw phone number string, price, currency code, external provider activation ID, and creation timestamp. Retire the placeholder `/me/purchase-history` routes, OpenAPI definitions, and obsolete tests in the same change, exposing no new HTTP endpoints.
- **Appetite**: small (2–3 days)
- **Trade-offs**: Wins a clean business-aligned domain model where service names are canonicalized and deduplicated once, repeated uses of recycled phone numbers are naturally recorded as distinct timestamped events, and upcoming SMS-provider integration has a durable anchor to map provider short codes (e.g., `go`, `fb`) onto readable service names without refactoring historical usage records. Sacrifices slightly more write-path indirection than Option A (ensuring a service entry exists before recording usage) and introduces a second persistence concept ahead of the first live provider integration.
- **Rabbit holes**: Turning the minimal service registry into a full catalog/admin feature with categories, icons, country pricing, or provider-sync workflows (`specs/002-phone-numbers` scope); adding repository/service/HTTP API layers beyond the scoped schema, migration, and ORM model deliverables.

### Option C — Do nothing now (defer until SMS provider integration)

- **Sketch**: Keep the existing placeholder `identity_purchase_history_entries` table and `/me/purchase-history` routes untouched for now, and design and implement the real number-usage persistence together with the first external SMS provider integration (e.g., Grizzly SMS) and MVP purchase flow in a later vertical slice.
- **Appetite**: small now (0 days immediately), medium when bundled with provider integration later
- **Trade-offs**: Wins near-zero risk of premature schema churn before live provider API payloads are integrated (avoiding a repeat of previously dropped early migrations). Sacrifices the clean persistence foundation requested for the current core MVP build, leaves misleading placeholder `/me/purchase-history` endpoints in the live API and `openapi.yaml`, and increases rework risk if interim MVP features (such as checkout or simulated payments) build on the free-text placeholder.
- **Rabbit holes**: Extending the throwaway free-text placeholder with encoded strings to work around missing structure; accumulating more tests and callers tied to `/me/purchase-history`, widening the eventual removal blast radius.

## Recommendation

**Option B — Extensible service registry + number usage records** is recommended.

It directly meets all goals in [problem.md](file:///home/cedano/projects/quierounsms/backend/.specify/assessments/numbers/problem.md) within a `small` appetite: it retires 100% of the obsolete purchase-history placeholder cleanly (preserving OpenAPI contract parity), models the external-provider reseller reality (no owned number inventory, repeated use of recycled numbers ordered chronologically, extensible services), and enforces canonical lowercase-trimmed readable service names in a way that stays durable when Grizzly SMS or additional providers are integrated later.

Option A is a viable fallback if absolute minimal table count is preferred over canonical service deduplication, while Option C leaves known placeholder debt and blocks structured persistence readiness for upcoming MVP work.

## Out of Scope (for the recommended option)

- Exposing any new HTTP API endpoints (only removing the obsolete placeholder `/me/purchase-history` endpoints and updating `openapi.yaml` and affected tests for parity)
- Managing, owning, reserving, or syncing phone number inventory or public catalog listings (`specs/002-phone-numbers` remains a separate future feature)
- Integrating Grizzly SMS or any external SMS provider API, provider-code mapping tables, or real-time SMS reception/delivery
- Service categories, hierarchies, icons, or admin CRUD flows for managing services
- Payment gateway records, billing ledgers, or linking usage records to stored SMS messages
- Phone number E.164 parsing, formatting, or validation (raw provider strings are stored as received)
- Automated data retention, expiry, or privacy deletion pipelines (v1 stance is keep indefinitely)
- Migrating existing rows from `identity_purchase_history_entries` (clean destructive drop is accepted for pre-launch MVP)

## Assumptions to Validate

- Retiring `GET/POST /me/purchase-history` (and updating `openapi.yaml`, `IdentityService`, `IdentityRepository`, and integration tests) is acceptable as a clean breaking removal because the project is pre-launch MVP with no external API consumers.
- Storing a canonical service registry alongside usage records will not conflict with how upcoming SMS provider integrations map provider-specific service codes (e.g., `go`, `fb`) to readable names (`google`, `facebook`).
- Recording price, currency code, provider activation ID, raw phone number, normalized service, user identity, and creation timestamp is sufficient for the initial MVP purchase persistence without immediately requiring provider identity, country, or lifecycle status columns.
- Delivering persistence-only artifacts (schema, Alembic migration, SQLAlchemy models, plus unit/migration tests under TDD) satisfies Constitution Principles I and II without requiring a full service/API slice until provider purchase flows are built.
- Indefinite retention ("keep indefinitely") paired with existing Constitution Principles IV & V suffices for the Development Workflow compliance checklist at specification/planning time.
