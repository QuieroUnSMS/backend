# Feature Specification: Public Phone Number Catalog

**Feature Branch**: `003-phone-numbers`

**Created**: 2026-11-25

**Status**: Draft

**Input**: User description: "It's time to brought phone numbers from providers and expose them publicly." slug=phone-numbers

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Browse available numbers before purchase (Priority: P1)

As someone who needs a temporary number for OTP verification, I want to see which phone numbers are
currently offered for a given destination country and target service (e.g., WhatsApp, Telegram) so
that I can choose a number and continue to payment without signing in.

**Why this priority**: Number discovery is the first step in the MVP purchase flow described in the
product charter; without a visible catalog, users cannot complete "choose service + country → pay →
receive number."

**Independent Test**: Can be fully tested by requesting the public catalog with valid country and
service filters and confirming only purchasable numbers are returned with enough detail to proceed
to checkout.

**Acceptance Scenarios**:

1. **Given** the platform has synced purchasable numbers from the configured provider for Mexico and
   WhatsApp, **When** a visitor requests the public catalog filtered by that country and service,
   **Then** the response lists each offered number in international format with country, supported
   service, and customer-facing price (or price tier) needed to start purchase.
2. **Given** no numbers match the selected filters, **When** a visitor requests the catalog,
   **Then** the response indicates an empty result without error and suggests trying another country
   or service where offerings exist.
3. **Given** a number is no longer available at the provider, **When** the next catalog sync runs,
   **Then** that number no longer appears in subsequent public catalog responses.

---

### User Story 2 - Stay aligned with provider stock (Priority: P1)

As the platform operator, I want phone numbers offered on the site to reflect what the SMS provider
actually has available so that customers do not pay for numbers that cannot be delivered.

**Why this priority**: Catalog accuracy directly affects trust, payment success, and legal acceptable
use commitments; stale listings create failed purchases and support load.

**Independent Test**: Can be tested by simulating provider catalog changes and verifying the public
listing updates within the agreed freshness window.

**Acceptance Scenarios**:

1. **Given** the provider publishes new available numbers, **When** inventory is refreshed,
   **Then** newly available numbers appear in the public catalog subject to product filters.
2. **Given** the provider is temporarily unreachable, **When** a refresh is attempted,
   **Then** the system keeps serving the last successful catalog with a clear stale indicator OR
   returns a user-safe unavailability message without exposing internal provider errors.
3. **Given** a number was reserved or sold to a customer, **When** catalog is queried,
   **Then** that number is excluded from public listings.

---

### User Story 3 - Discover filters without authentication (Priority: P2)

As a visitor who has not created an account, I want to see which countries and verification services
are supported in the catalog so that I can narrow my search without logging in.

**Why this priority**: Supports the low-friction, optional-registration model; metadata endpoints
reduce dead-end searches when a country/service combination has no stock.

**Independent Test**: Can be tested by calling public metadata endpoints and matching them to catalog
filter combinations that return at least one number.

**Acceptance Scenarios**:

1. **Given** at least one purchasable number exists for Instagram in Colombia, **When** a visitor
   requests supported countries and services, **Then** Colombia and Instagram appear as selectable
   options linked to non-empty catalog results.
2. **Given** the visitor is unauthenticated, **When** they access catalog and metadata endpoints,
   **Then** access is granted without account credentials.

---

### Edge Cases

- Provider returns duplicate entries for the same E.164 number: system deduplicates public listings.
- Provider returns numbers outside the product’s allowed countries (initial focus Mexico): those
  entries are omitted from public catalog unless explicitly enabled in product configuration.
- Extremely large provider catalogs: public responses are paginated or limited with stable ordering
  so clients are not overwhelmed.
- Concurrent purchase removes the last instance of a listed number: catalog reflects removal before
  or at payment confirmation so two customers cannot buy the same listing.
- Public scraping or abuse: rate limits apply per client identity (e.g., IP or session) without
  requiring login.
- Numbers already assigned to another customer or blocked for acceptable-use violations never appear
  in public catalog.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST ingest available temporary phone number offerings from the configured SMS
  number provider and maintain an internal catalog of numbers that are eligible for customer
  purchase.
- **FR-002**: System MUST expose a public (unauthenticated) read interface to list catalog entries
  filterable at minimum by destination country and target verification service.
- **FR-003**: Each catalog entry exposed publicly MUST include the phone number in international
  E.164 form (leading `+`), country, supported service, and customer-visible price information
  required to start purchase; internal provider identifiers and wholesale costs MUST NOT be exposed.
- **FR-004**: System MUST refresh provider inventory on a defined schedule and MUST support on-demand
  refresh for operational needs, with catalog updates visible to public consumers within five
  minutes of a successful refresh under normal conditions.
- **FR-005**: System MUST exclude from public listings any number that is sold, reserved, suspended,
  or otherwise not purchasable.
- **FR-006**: System MUST provide public metadata describing which country and service combinations
  currently have at least one purchasable number (or explicit empty state).
- **FR-007**: Public catalog responses MUST support pagination or equivalent bounded result sets
  when result count exceeds a configurable page size defaulting to a reasonable browsing limit.
- **FR-008**: System MUST return user-safe error messages in Spanish for applicable public responses
  when the catalog cannot be retrieved; messages MUST NOT leak provider credentials, stack traces, or
  confidential commercial terms.
- **FR-009**: System MUST enforce acceptable-use rules by not listing numbers that are quarantined
  for policy violations.
- **FR-010**: System MUST log inventory refresh outcomes (success, partial, failure) for operational
  review without storing full SMS message content in catalog logs.

### Key Entities *(include if feature involves data)*

- **Catalog entry**: A purchasable temporary phone number offered to customers; attributes include
  E.164 number, country, supported verification service, customer price, availability status, and
  last confirmed time with provider.
- **Provider offering**: Raw availability record from the SMS provider used to create or update
  catalog entries; not directly exposed to public clients.
- **Catalog filter dimensions**: Country and verification service (and optional future dimensions
  such as number type) used to narrow public listings.
- **Inventory sync run**: A single refresh attempt with timestamp, outcome, and count of entries
  added, updated, or removed.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: At least 95% of public catalog requests return complete results in under 2 seconds
  under expected MVP traffic.
- **SC-002**: After a successful provider refresh, 100% of numbers shown publicly are confirmed
  purchasable at refresh time (no listings for numbers the provider reports as unavailable).
- **SC-003**: Unauthenticated visitors can identify a purchasable number for their chosen country
  and service in a single browsing session (metadata + catalog) without creating an account.
- **SC-004**: Support inquiries caused by "number no longer available after browsing" decrease by
  50% versus a baseline without scheduled inventory sync (measured after 30 days of operation).

## Assumptions

- The primary SMS number provider for MVP is Grizzly SMS or an equivalent approved in project
  governance; this feature covers one active provider integration with extension points for
  additional providers later.
- "Publicly" means unauthenticated read access to catalog and metadata; purchase, payment, and SMS
  viewing may still require session or account constructs defined in other features.
- Initial commercial focus remains Mexico, but the catalog MAY include other countries when the
  provider offers them and product policy allows listing them.
- Customer-visible price is determined by platform pricing rules applied on top of provider cost;
  detailed pricing logic may live in a separate feature but catalog MUST show the price a buyer needs
  before checkout.
- Optional registration remains: public catalog does not require email, phone, or other PII from the
  visitor.
- Inventory refresh frequency defaults to at most every five minutes during business-critical
  periods unless operations configures a different interval.
- This feature does not include payment capture, number assignment after payment, or real-time SMS
  delivery; it enables discovery and accurate listing only.