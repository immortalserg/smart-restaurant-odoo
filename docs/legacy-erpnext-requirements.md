# SmartRestaurant

Local-first restaurant management frontend for ERPNext v15 and URY v2, without modifying upstream applications.

## First milestone

A setup wizard for a single restaurant, branch, operational warehouse, POS profile, selling price list, cost center and room. Configure company, country, currency, address, payment methods and administrator. Use ERPNext's supported setup workflow and API, then create URY records and validate relationships. Do not silently invent accounting defaults or tax rates. Require explicit confirmation before provisioning; never delete existing data. Re-running setup must detect and reuse existing records.

## Architecture

Docker-hosted FastAPI backend and web frontend; server-side ERPNext credentials, no credentials in browser storage. ERPNext is the source of truth for inventory, prices and accounting; URY for restaurant orders and kitchen workflows. SmartRestaurant provides simplified setup, menu editor and later digital signage integration. No internet required for normal local operations.

## Initial validation

Check installed apps and setup status; inspect DocType metadata; validate company, branch, restaurant, warehouse, payment accounts, write-off account and cost center, POS user and room assignment. Verify URY getBranch and getPosProfile for the actual cashier. Test order and payment before enabling production.

Status: planning; provisioning implementation and integration tests pending.

## Multi-branch support

Initial setup provisions one branch by default, not a permanent singleton. Additional branches can be provisioned independently under an existing company without rerunning the ERPNext setup wizard. Each branch has its own URY Restaurant, room(s), POS profile(s), operational warehouse(s), cashier assignments and display configuration. Use stable ERPNext document identifiers and explicit company/branch scope, not hardcoded names. Shared item catalog and recipes with optional branch-specific selling price lists, availability and promotions. Support stock transfers between warehouses and consolidated or branch-filtered reporting. Validate branch access server-side for every operation. Hide branch selector when only one authorized branch exists. Provisioning must be resumable, detect conflicts and never overwrite unrelated records. Existing company and accounting configuration must be preserved. Multi-branch provisioning and authorization are implementation requirements, not yet implemented.

## Employees, permissions and order workflows

Provision named ERPNext users independently of Administrator. Administrator is for bootstrap only; never use its session as an unrestricted proxy for employee actions. Enforce server-side role and branch authorization, least privilege, individual credentials, audit attribution, and revocable access. Support multiple roles and authorized branches per employee. Roles: system administrator, branch manager, cashier, cook, stockkeeper, optional waiter/accountant/courier. Cashiers cannot administer users, prices, accounting or system configuration by default. Managers have delegated branch-scoped permissions. Map roles to native ERPNext/URY permissions after checking installed metadata; do not assume native URY supports multi-branch selection for one user.

Each branch supports combined cashier/cook operation and separate cashier/kitchen operation, with configurable staffing rather than mutually exclusive permanent modes. A combined employee has cashier and cook permissions and sees POS and kitchen queue. Separate kitchen users see only authorized order details and preparation actions, not financial administration. Order preparation states: accepted, preparing, ready, handed over; payment state is independent, supporting prepayment and postpayment. Support kitchen display (KDS), per-item preparation routing and optional customer pickup display. Preserve audit trail of order, payment and preparation actions. Employee creation and branch assignment must be available in SmartRestaurant setup and subsequent management. These are design requirements, not implemented features yet.

## Native URY interoperability

SmartRestaurant is an optional frontend, not a replacement for URY or ERPNext. Native URY POS, kitchen and administration must remain usable independently. ERPNext and URY own operational records, including items, prices, orders, invoices, payments and stock. SmartRestaurant must use supported native APIs and preserve native validation and workflows. Local storage is limited to frontend preferences and extended workplace configuration; it must not become a second operational ledger. Native changes must be re-read before writes; conflicts between native assignments and extended assignments must be shown rather than silently overwritten. Native URY roles and employee assignments must be maintained for users who use native URY. Administrator test roles do not restrict native Administrator privileges. Multi-branch switching and native role permissions require integration testing before activation. Test native POS and SmartRestaurant against the same test restaurant before production use.


## Configurable dishes and order modifiers

- Reusable modifier groups assignable to multiple dishes: ingredient exclusions, sauces, extras, sizes, cooking preferences and combo selections.
- Single/multiple choice, required/optional groups, minimum/maximum selections, defaults, per-option price adjustments, availability and translations.
- Preserve selected modifiers per order line, including identical dishes with different selections; validate options and prices on the server.
- Display exclusions, additions and notes on kitchen tickets and KDS. Preserve the selected options and price snapshot in order history.
- Link ingredient-changing options to stock items and quantities where applicable; calculate recipe deltas, cost and allergen information. Exclusion is not a guarantee against cross-contact.
- Investigate native URY modifier support and ERPNext transaction representation before implementing writes. Prefer native supported records and workflows; do not silently discard modifiers in original URY POS or kitchen interfaces. If native interoperability is incomplete, explicitly expose the limitation and block unsupported order flows rather than lose selections.
- Use item variants for independently stocked or priced variants where appropriate, not for every possible combination of ingredient modifiers.

## Localization and canonical identifiers

Preserve original ERPNext/URY identifiers and English canonical names without renaming native records. SmartRestaurant displays localized labels according to the user's selected language, using mappings keyed by canonical identifiers (including UOM, roles and system labels). API requests and stored references always use original identifiers. Missing translations fall back to the original label. User-authored dish and menu translations are separate from canonical identifiers. UOM allowlists store original ERPNext names, never translated labels.


## Customer self-service POS (Fully Kiosk Browser)

Provide a separate touch-first customer ordering interface, planned at /self-service, alongside the employee POS. Register each terminal with its own revocable device credentials (HTTP Basic Auth over HTTPS for Fully Kiosk), branch, restaurant, room, optional menu override, fulfillment modes and payment policy. Never reuse cashier credentials or grant customer terminals access to employee, administrative, accounting or kitchen APIs. Resolve scope on the server from the terminal identity; do not trust browser-supplied branch, price or permissions. Default to the restaurant's active native URY menu; allow a dedicated native menu assignment per terminal. Reuse catalog images, prices, availability and modifier definitions, with customer-friendly localization and large touch targets.

Customer workflow: choose dine-in or takeaway where enabled, browse categories and photos, customize dishes, review cart and totals, confirm order, receive pickup number or payment instructions. Initially support payment at the staffed cashier; optional integrated payment terminal later, only mark paid on verified payment confirmation. Configurable policy determines whether unpaid orders enter kitchen preparation immediately or wait for cashier acceptance/payment. Cashier must be able to retrieve and pay the same order without re-entering it. Use native URY/ERPNext order and payment records, with server-side validation and idempotent submission to prevent duplicate orders. No second operational ledger. Reset customer UI and cart after successful order or configurable idle timeout; warn before clearing an active cart. Never expose prior customer details or employee navigation. Provide optional pickup-number display and multilingual customer UI. Device registration, scoped authentication, customer UI and native order/payment integration are planned, not implemented.


## Automatic content localization (LibreTranslate)

Integrate the local LibreTranslate Home Assistant add-on from immortalserg/ha-apps using a configurable server-side base URL (LAN port 5000 by default), optional API key and bounded timeouts. Discover available source/target pairs from /languages; never assume unsupported languages such as Luxembourgish are installed. Default catalog source language English, configurable per record; initial targets French, German and Russian, with administrator-selectable languages. Use POST /translate with plain text; preserve canonical ERPNext/URY identifiers and native source content. Translate dish and ingredient names, descriptions, categories, menu labels, modifier groups and options. Store translations keyed by stable native document identity, field, locale and source revision; local translation metadata is presentation-only, not an operational ledger. Automatically queue missing translations on creation or source edits, including native changes discovered during reconciliation. Persist jobs, deduplicate identical text, respect service rate limits, retry temporary failures with backoff; creation must succeed even if translation is offline. Show pending/failed/stale status and manual retry. Manual corrections are protected from automatic overwrite; flag them for review after source changes. Provide preview and bulk translation of existing catalog. Use selected language consistently in employee POS, customer kiosk, KDS and digital signage; fallback to original text when translation unavailable. Do not send customer data, credentials or order notes to translation service. Food allergen and safety-critical translations require human review. Configuration, translation worker, editor and frontend integration are planned, not implemented.
