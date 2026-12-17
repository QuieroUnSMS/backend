# Feature Specification: Provider-Supplied Number Usage Persistence

**Feature Branch**: `004-numbers`

**Created**: 2026-12-14

**Status**: Draft

**Input**: User description: "use the handoff summary in .specify/assessments/numbers/decision.md" slug=numbers

## Clarifications

### Session 2026-12-15

- Q: Currency code format? → A: Enforce 3-letter uppercase ISO 4217 currency codes (e.g., `MXN`, `USD`), rejecting invalid formats.
- Q: Price representation and zero value? → A: Use exact non-negative decimal amounts, allowing `0` while rejecting negative prices.
- Q: Deletion protection for identities and services? → A: Prevent deleting an identity or verification service while any number usage record references it.
- Q: Creation timestamp on verification services? → A: Yes, include a creation timestamp on verification services as well as number usage records.

### Session 2026-12-16

- Q: Provider attribution and provider activation identifier uniqueness? → A: Model external SMS providers as their own extensible registry entity (`providers`) with unique canonical normalized provider names and a public-facing display `alias`, reference that provider entity from each number usage record, and keep external provider activation identifiers non-unique across number usage records.

### Session 2026-12-17

- Q: Where should SMS providers and their API keys be defined? → A: External SMS providers are defined in the codebase (starting with `GrizzlySMS`), not in a database `providers` table, and their API keys are supplied via environment variables; each number usage record stores the canonical provider identifier directly without a `providers` foreign key.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Record provider-supplied number usage for a user (Priority: P1)

As the platform acting on behalf of a guest or registered buyer, I need to store a structured record whenever a user uses a temporary phone number supplied by an external SMS provider — capturing the owning user identity, the target service, the supplying external SMS provider, the raw phone number string as received from the provider, the price, the currency code, the external provider activation identifier, and the creation timestamp — so that every number allocation is durably attributed to the user and supplying provider without QuieroUnSMS owning or managing phone number inventory.

**Why this priority**: Structured attribution of provider-supplied temporary numbers to users is the core MVP persistence capability required before SMS provider integration and purchase workflows can operate reliably.

**Independent Test**: Can be fully tested by creating a user identity and a registered service, recording a provider-supplied number usage with a supported codebase-defined SMS provider (such as `GrizzlySMS`), raw phone string, price, currency code, and provider activation identifier, retrieving it back to verify every attribute and timestamp is preserved faithfully, and verifying invalid records (missing fields, unknown identity/service/provider, negative price, or invalid currency code) are rejected.

**Acceptance Scenarios**:

1. **Given** an existing user identity (guest or registered), a registered service (such as `google`), and a supported codebase-defined SMS provider (`GrizzlySMS` / `grizzly_sms`), **When** a provider-supplied number usage is recorded with that provider identifier, a raw phone number string, exact non-negative price, 3-letter uppercase currency code (such as `MXN` or `USD`), and external provider activation identifier, **Then** the usage record is durably persisted linked to that user identity and service with a recorded creation timestamp and all supplied attributes preserved accurately.
2. **Given** an attempt to record a number usage referencing a non-existent user identity, non-existent service, or unsupported SMS provider identifier, **When** persistence is attempted, **Then** the system rejects the operation and stores no orphan or invalid record.
3. **Given** an attempt to record a number usage with a missing or blank required field (provider, phone number, service, price, currency code, or provider activation identifier), a negative price, or a malformed currency code, **When** persistence is attempted, **Then** the system rejects the invalid record without altering stored data.

---

### User Story 2 - Support extensible normalized services and recycled phone numbers (Priority: P1)

As the platform operating a virtual-number resale business, I need the registry of target services to expand dynamically with canonical normalized readable names (such as `google`, `facebook`, `youtube`, `other`) as providers introduce services, and I need the same phone number to be recordable multiple times over time across the same user, different users, or different services — ordered chronologically — so that real-world SMS provider behavior is represented faithfully without structural changes or uniqueness conflicts.

**Why this priority**: External SMS providers continuously add new target services and recycle virtual phone numbers across buyers and time; failing to support extensible normalized services and multi-use numbers would immediately break core reseller operations.

**Independent Test**: Can be fully tested by dynamically adding new readable service names (including verifying whitespace trimming and case normalization prevent duplicates like `"  Google  "` vs. `"google"`), recording multiple usages of the exact same raw phone number across the same user, different users, and different services, and confirming all records persist distinctly and can be ordered chronologically by creation time.

**Acceptance Scenarios**:

1. **Given** a new readable service name originating from an SMS provider (such as `youtube` or `other`), **When** it is added to the service registry and referenced by a number usage record, **Then** the system stores the new service dynamically without requiring any structural change or fixed list update.
2. **Given** an existing service registered as `google`, **When** a caller attempts to register `"  Google  "` or `"GOOGLE"`, **Then** service normalization trims leading/trailing whitespace and lowercases the name so duplicate entries differing only by casing or surrounding whitespace cannot coexist.
3. **Given** a raw phone number string previously recorded for User A and service `google`, **When** that exact same phone number is recorded again for User A on `google`, for User A on `facebook`, and for User B on `youtube`, **Then** all usages are persisted as distinct chronological records without uniqueness conflict and can be ordered by creation timestamp.
4. **Given** a phone number string returned by an external provider without a leading `+` or with provider-specific formatting, **When** it is recorded on a number usage entry, **Then** the exact raw string is stored verbatim without E.164 coercion or rejection.

---

### User Story 3 - Retire obsolete free-text purchase history placeholder cleanly (Priority: P2)

As the platform operator maintaining an accurate pre-launch MVP system, I need the obsolete free-text purchase-history placeholder storage and its temporary public interface removed in the same change — while exposing no new public interface for number usage yet — so that only one authoritative persistence model exists for number usage and the published service contract matches the live platform with zero drift.

**Why this priority**: Leaving the legacy free-text purchase-history placeholder and its temporary public interface active alongside the new number-usage persistence would create conflicting models and misrepresent the live backend contract.

**Independent Test**: Can be fully tested by confirming the legacy free-text purchase-history storage and its temporary public interface no longer exist, verifying no new public interfaces are exposed for number usage, confirming existing identity/session capabilities (session creation, profile, registration, checkout state, logout) continue working cleanly (including preserving recorded number usages when a session logs out), and confirming the published service contract matches the live system.

**Acceptance Scenarios**:

1. **Given** the legacy free-text purchase-history placeholder previously existed in the platform, **When** this feature is applied to a clean or pre-launch environment, **Then** the legacy placeholder storage and its temporary public interface are completely removed with no legacy data migration required.
2. **Given** the legacy purchase-history public interface has been removed and no new public interface is introduced for number usage, **When** the published service contract and all remaining platform capabilities (session bootstrap, logout, profile, registration, checkout state) are checked, **Then** the published contract matches the live platform with zero drift and all remaining capabilities pass verification.
3. **Given** a user identity has one or more recorded number usages and an active session, **When** the user logs out of that active session, **Then** the session credential is invalidated while the user identity and all of its recorded number usages remain preserved indefinitely.

---

### Edge Cases

- **Blank or whitespace-only text values**: Attempting to store an empty or whitespace-only service name, SMS provider identifier, raw phone number, currency code, or external provider activation identifier MUST be rejected.
- **Service name normalization collisions & unsupported providers**: Service name variations differing only in letter case or leading/trailing whitespace (e.g., `"YouTube"` vs. `" youtube "` vs. `"youtube"`) MUST resolve to the same canonical lowercase trimmed form and MUST NOT create duplicate service entries; unknown or unsupported SMS provider identifiers MUST be rejected.
- **Repeated phone number reuse**: The exact same raw phone number string MAY appear arbitrarily many times across the same identity, different identities, the same service, or different services, including back-to-back usages, with each occurrence stored as a distinct record.
- **Overlapping provider activation identifiers**: Identical external provider activation identifier strings MAY appear across different number usage records (for example, when multiple SMS providers with independent identifier spaces are integrated in the future) without causing a global uniqueness rejection.
- **Zero vs. negative monetary amounts**: A price of `0` (such as promotional, complimentary, or test allocations) MUST be accepted as a valid non-negative amount, whereas any negative price MUST be rejected.
- **Currency code validation**: Currency codes that are blank, wrong length, contain non-alphabetic characters, or are not uppercase 3-letter ISO 4217 codes (e.g., `"mx"`, `"123"`, `"MEXICO"`) MUST be rejected.
- **Raw phone number formatting variance**: Provider-supplied phone number strings with or without leading `+`, hyphens, spaces, or differing country digit lengths MUST be stored verbatim as received without E.164 rewriting or format rejection (subject only to being non-empty and within reasonable storage bounds).
- **Referential protection under indefinite retention**: Deleting an identity or a registered service that is still referenced by at least one recorded number usage MUST be prevented so historical attribution cannot be orphaned or silently erased.
- **Clean bootstrap and structural reversibility**: Applying this change to a brand-new environment or a pre-launch environment containing legacy placeholder rows succeeds without requiring placeholder data migration, and rolling back the structural change leaves a consistent state.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST maintain an extensible registry of target verification services identified by unique, canonical readable names (such as `google`, `facebook`, `youtube`, `other`) without restricting services to a fixed, hard-coded list.
- **FR-002**: System MUST normalize every service name by trimming leading and trailing whitespace and converting it to lowercase, MUST reject blank or whitespace-only names, and MUST enforce uniqueness across canonical service names so duplicate services differing only by casing or surrounding whitespace cannot exist.
- **FR-003**: System MUST define supported external SMS providers in the codebase (starting with `GrizzlySMS` / canonical identifier `grizzly_sms`, with provider API keys supplied via environment variables rather than persisted in the database), MUST validate recorded provider identifiers against the supported provider definitions, and MUST persist structured number usage records representing individual instances where a user used a provider-supplied temporary phone number, without modeling or managing phone number inventory, stock, or availability.
- **FR-004**: Each number usage record MUST capture and require all of the following attributes:
  - A unique record identifier
  - Owning user identity reference (linking to an existing guest or registered identity)
  - Target service reference (linking to an existing entry in the service registry)
  - External SMS provider identifier (non-empty string referencing a codebase-defined provider, e.g., `grizzly_sms` for `GrizzlySMS`)
  - Raw provider-supplied phone number string (non-empty)
  - Price (exact non-negative decimal monetary amount)
  - Currency code (non-empty 3-letter uppercase alphabetic currency code, e.g., `MXN`, `USD`)
  - External provider activation identifier (non-empty string)
  - Creation timestamp recording when the usage entry was stored
- **FR-005**: System MUST preserve the provider-supplied phone number verbatim as the raw string received without forcing E.164 normalization or rejecting non-E.164 provider formats, while still rejecting blank or whitespace-only phone number values.
- **FR-006**: System MUST allow the same phone number string to be recorded across multiple number usage entries over time — for the same user, different users, the same service, or different services — without imposing uniqueness on the phone number attribute.
- **FR-007**: System MUST allow external provider activation identifiers to be stored as opaque non-empty strings without imposing uniqueness across number usage records, and MUST allow multiple number usage records to reference the same codebase-defined SMS provider.
- **FR-008**: System MUST enforce referential integrity so that every number usage record references a valid existing user identity and a valid existing service, and MUST prevent deletion of an identity or a service while any number usage record references it.
- **FR-009**: System MUST reject number usage records with negative prices or invalid currency codes, while permitting a non-negative price of zero.
- **FR-010**: System MUST record creation timestamps on number usage records so repeated usages of the same recycled phone number or usages for a given user can be ordered chronologically.
- **FR-011**: System MUST retain recorded number usage entries and registered services indefinitely in v1 (no automated expiration or purge), and MUST preserve an identity's recorded number usages intact when an active session is logged out.
- **FR-012**: System MUST completely remove the legacy free-text purchase-history placeholder storage and its temporary public interface (including retiring its published contract entries and obsolete behavior) with no legacy data migration required.
- **FR-013**: System MUST NOT expose any new public interface or external operation for creating, listing, or modifying services or number usage records in this feature slice; delivery is bounded strictly to persistence structures, provider configuration definitions, and placeholder retirement.
- **FR-014**: After retiring the legacy purchase-history placeholder interface, the published service contract MUST remain in exact parity with all remaining live platform capabilities (session creation/resumption, logout, identity profile, registration upgrade, and checkout state).

### Key Entities *(include if feature involves data)*

- **Verification Service**: Represents an external platform, website, or application for which temporary SMS numbers are used (e.g., `google`, `facebook`, `youtube`, `other`). Key attributes: unique identifier, canonical normalized readable name (trimmed, lowercase, non-empty, unique), and creation timestamp. Grows dynamically as providers supply new services; has no category hierarchy in v1.
- **SMS Provider** *(codebase-defined)*: Represents an external third-party SMS number provider defined in the codebase (starting with `GrizzlySMS`), with a canonical lowercase identifier (`grizzly_sms`), a public display name (`GrizzlySMS`), and an API key supplied via environment variables. Not stored in a database table.
- **Number Usage** (`numbers`): Represents a single timestamped occurrence of a user using a provider-supplied temporary phone number for a verification service. Key attributes: unique identifier, owning identity reference (many-to-one with Identity), target service reference (many-to-one with Verification Service), codebase-defined SMS provider identifier (non-empty, non-unique), raw provider phone number string, exact non-negative price, 3-letter uppercase currency code, external provider activation identifier (non-empty, non-unique), and creation timestamp. Append-only under v1 indefinite retention; does not represent owned number inventory.
- **Identity** *(existing entity)*: Represents a guest or registered QuieroUnSMS user. Owns zero or more Number Usage records (replacing the retired free-text purchase history placeholder); preserved along with its Number Usage records across session logouts and guest-to-registered upgrades.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of legacy free-text purchase-history placeholder artifacts (placeholder storage, temporary public interface, published contract entries, and obsolete tests) are completely retired while 100% of remaining identity and session verification checks and service-contract parity checks pass without error.
- **SC-002**: 100% of valid number usage records across guest and registered identities — including repeated uses of the identical raw phone number by the same user, different users, and newly added services — persist distinctly with accurate chronological ordering and exact monetary amounts, while 100% of invalid records (missing required values, unknown identity/service, unsupported SMS provider, negative price, malformed currency code, or duplicate service name differing only by case/whitespace) are rejected.
- **SC-003**: Adding a new target service supplied by an SMS provider requires zero structural updates to the system and zero changes to fixed lists, enabling arbitrary new readable service names immediately.
- **SC-004**: Clean environment initialization, structural upgrade from the previous baseline, and structural downgrade all complete deterministically with zero errors and no dependency on legacy placeholder data migration.
- **SC-005**: Zero new public interfaces or user-facing operations are exposed by this feature slice, maintaining strict MVP scope discipline until SMS provider integration and purchase workflows are built.

## Assumptions

- **Persistence-only scope**: This feature delivers persistence structures, structural migration, domain data representation, and retirement of the legacy purchase-history placeholder — without exposing new public interfaces, integrating external SMS providers (such as Grizzly SMS), or implementing real-time SMS reception.
- **No number inventory management**: Phone numbers are provisioned and owned externally by third-party SMS providers; public catalog discovery and provider stock syncing remain a separate future feature (`002-phone-numbers`).
- **Pre-launch destructive retirement**: Because the product is pre-launch MVP with no production customer data, dropping the legacy free-text purchase-history placeholder without migrating existing rows is accepted.
- **Retention & compliance posture**: Recorded number usages and services are retained indefinitely in v1 (matching the existing v1 policy for guest identities). Data collected is strictly limited to attributes required for number-usage attribution (aligned with Constitution Principle IV on minimal PII and Principle V on acceptable-use traceability); automated retention expiry, anonymization, and deletion pipelines are out of scope for v1.
- **Currency & price standard**: Currency codes follow the standard 3-letter uppercase ISO 4217 convention (e.g., `MXN`, `USD`), and prices use exact non-negative decimal representation (allowing `0` for test/promotional cases) to avoid floating-point rounding inaccuracies.
- **Provider & activation identifier scope**: External SMS providers are defined in the codebase (starting with `GrizzlySMS`, canonical identifier `grizzly_sms`) rather than in a database table, with provider API keys supplied via environment variables (never stored in the database); each number usage record stores the canonical provider identifier directly alongside a non-unique opaque non-empty external provider activation identifier. Live external SMS provider HTTP integrations and provider-specific service-code mappings remain out of scope for this slice.
- **Referential deletion rule**: Identities and registered services referenced by existing number usage records cannot be deleted while referenced, preserving historical audit integrity under indefinite retention.
- **Service naming convention**: Readable service names are stored as flat, normalized (trimmed and lowercase) identifiers with no category hierarchy (e.g., no separate social-media vs. website grouping).
- **Forward compatibility**: Future MVP features (SMS provider integration, checkout/payment flows, real-time SMS reception, and user-facing purchase history interfaces) will build directly on top of these entities without altering their core reseller semantics.
