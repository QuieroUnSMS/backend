# Idea Intake: SMS Provider Numbers & Usage Schema

- **Slug**: numbers
- **Created**: 2026-12-14
- **Source**: pasted text
- **Type**: new-capability

## Idea (as captured)

> Need a table schema proper for this business to store the numbers, their type (social media, website, ...) and what user used it. We won't manage any number, they will be provided by SMS providers

## Restated

Define a database table schema suited to the business for recording phone numbers supplied by third-party SMS providers, the type or category each number is used for (such as social media or a website), and which user used it. Number provisioning and inventory management remain outside the system, handled by external SMS providers.

## Origin & Context

- **Raised by**: Oscar Cedano <oscar.cedano@outlook.com>
- **Trigger**: Core MVP build

## Clarifications Captured

- **Usage types**: Flat, extensible list specifying only the service the number was used for (e.g., `google`, `facebook`, `youtube`, `other`, etc.), with no separate category hierarchy; service values come from the SMS providers.
- **Fields to record**: Only the phone number, the service/type it was used for, and the user ID — no additional domain fields required.
- **SMS providers**: Adding/integrating specific SMS providers is out of scope right now.
- **Number reuse**: The same phone number can be used more than once over time — by the same user, by different users, or across different services/types.
- **Data relationships**: Only links to the user ID (no links to billing, orders, or received SMS records required here).
- **Retention & privacy**: No retention or privacy rules apply; out of scope.

## First-Glance Unknowns

- None remaining at intake; initial unknowns have been clarified above.
