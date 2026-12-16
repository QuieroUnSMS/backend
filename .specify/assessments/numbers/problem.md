# Problem Definition: Structured Persistence for Provider-Supplied Number Usage

- **Slug**: numbers
- **Created**: 2026-12-14
- **Inputs used**: intake.md | research.md

## Problem Statement

QuieroUnSMS currently has no structured way to persist which third-party SMS-provider phone numbers a user used, for which target service, at what price and currency, or under which external provider activation reference — relying only on a free-text purchase-history placeholder. Because external SMS providers supply and recycle phone numbers across users and services over time and introduce services dynamically, the backend cannot accurately capture reseller number usage or replace its obsolete placeholder until a business-aligned persistence foundation is in place for the core MVP build.

## Affected Users & Stakeholders

- **Users**: QuieroUnSMS buyers (guest and registered identities) — indirectly impacted because accurate MVP purchase tracking and future user-facing number history depend on reliably attributing each provider-supplied number usage to their identity.
- **Stakeholders**: Product owner (Oscar Cedano `<oscar.cedano@outlook.com>`) — owns MVP priorities, scope boundaries, and data expectations for the core build.
- **Stakeholders**: Backend engineering — needs an accurate persistence foundation reflecting the external-provider reseller model while removing obsolete purchase-history placeholder code cleanly without causing contract or test drift.
- **Stakeholders**: Compliance and trust (Constitution Principles IV & V) — impacted by how user-to-number records balance minimal data collection, acceptable-use traceability, and an explicit v1 retention posture.

## Goals

- Persist structured records of each instance where a user uses a provider-supplied temporary phone number, capturing the raw provider phone number string, the normalized readable target service name, the price and currency code, the external provider activation identifier, and the associated user identity.
- Faithfully support the external-provider reseller model: QuieroUnSMS does not own or manage number inventory, the same phone number may be used multiple times over time (by the same user, different users, or across different services), and the list of target services must be extensible without requiring schema changes as new services arrive from providers.
- Replace the existing free-text purchase-history placeholder — including removing its obsolete placeholder endpoints, contract definitions, and referencing code/tests — so the backend maintains a single authoritative persistence model with accurate API contract parity.
- Deliver strictly the persistence layer readiness (schema, migration, and ORM model) with an explicit v1 indefinite-retention posture, avoiding premature API surface before provider integration.

## Non-Goals

- Managing, provisioning, reserving, or syncing phone number inventory or availability (numbers remain owned and supplied externally by SMS providers; public catalog discovery remains a separate future feature tracked under `specs/002-phone-numbers`).
- Integrating external SMS providers (e.g., Grizzly SMS) or implementing real-time SMS message reception and delivery.
- Exposing any new HTTP API endpoints for creating, listing, or querying number usage in this slice.
- Linking number usage to payment gateways, billing ledgers, or stored SMS message payloads.
- Implementing automated data-retention expiry, anonymization, or privacy purge policies (v1 stance is keep indefinitely; automated retention/privacy enforcement is out of scope).
- Validating or reformatting provider-supplied phone numbers into E.164 (raw strings returned by providers are preserved as-is).

## Success Metrics

- **Placeholder retirement**: 100% of legacy free-text purchase-history placeholder artifacts (table, ORM model, service/repository methods, `GET/POST /me/purchase-history` routes, OpenAPI paths/schemas, and obsolete tests) are removed while all remaining tests and OpenAPI parity checks pass (baseline: placeholder active in 1 table, 2 endpoints, and integration tests).
- **Reseller semantics fidelity**: Persistence supports recording repeated uses of the same phone number across the same user, different users, and arbitrary newly introduced service names without uniqueness collisions or schema migrations (baseline: 0 structured number-usage records supported).
- **Schema durability for upcoming MVP provider work (qualitative)**: Upcoming SMS-provider purchase and activation features can store allocated numbers, normalized service names, prices/currencies, and provider activation IDs without dropping or recreating this schema (baseline: prior early schema iterations dropped `contacts` and `identities.phone_e164`).
- **Migration & environment hygiene**: Clean database initialization plus upgrade/downgrade migrations execute without error on PostgreSQL 18.7 and inspect cleanly in the local ERD workflow (baseline: 5 existing migrations passing).

## Cost of Inaction

- The backend remains limited to an unstructured free-text `summary` placeholder that cannot store phone numbers, services, pricing/currency, or provider activation references, blocking structured persistence for upcoming MVP purchase and SMS-provider integration work.
- Future features risk either overloading free-text fields or introducing parallel history tables, creating conflicting data models and further throwaway migrations.
- Keeping obsolete placeholder `/me/purchase-history` endpoints in the live API and `openapi.yaml` misrepresents the real backend contract as MVP features are built.

## Open Questions

- **Resolved (product)**: A clean destructive drop of `identity_purchase_history_entries` is acceptable (pre-launch MVP with no production data to migrate).
- **Resolved (product)**: Include a creation timestamp (`created_at`) on each recorded number usage so repeated uses of the same recycled phone number can be ordered chronologically.
- **Resolved (product)**: Normalize readable service names by trimming whitespace and lowercasing (e.g., `google`, `facebook`, `youtube`, `other`).
- **Resolved (product)**: No additional compliance notes beyond the v1 "keep indefinitely" retention stance and existing Constitution Principles IV & V.
