# Roadmap

Target: Odoo 20 Community. Estimates assume one developer familiar with Odoo.

1. **Foundation (1–2 weeks)** — dev environment, CI, pre-commit. Walk the full native
   flow on a clean database: POS order → kitchen printer → payment → stock consumption
   through kit BoMs, and record what already works without custom code.
2. **KDS MVP (3–4 weeks)** — tickets created when the POS sends an order to the kitchen
   (not at payment), so both prepayment and postpayment work; self-order kiosk orders use
   the same path. States: accepted → preparing → ready → handed over, with timestamps
   and user attribution. Real-time updates through the Odoo bus. Standalone OWL screen
   for tablets / Fully Kiosk with a dedicated low-privilege device user. Pickup display.
   First research task: find the hook in 20.0 where order preparation changes are sent.
3. **Catalog (2–3 weeks)** — port import/export validation from the legacy app, recipes as
   kit BoMs, bulk photos, modifiers via no-variant attributes and combos.
4. **Translations (1 week)** — LibreTranslate queue, protected manual corrections.
5. **Setup wizard and roles (1–2 weeks)**.
6. **Later** — multiple stations and per-item routing, multi-branch, reports, Luxembourg
   localization / fiscalisation, payment terminal, allergens on tickets, bump bar.

Yearly: port to the next Odoo major version in a new branch.
