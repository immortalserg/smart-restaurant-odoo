# SmartRestaurant for Odoo

Free, MIT-licensed restaurant modules for **Odoo 20 Community**: simplified setup,
an own kitchen display system (KDS), catalog tooling and automatic translations.

Successor of [immortalserg/SmartRestaurant](https://github.com/immortalserg/SmartRestaurant)
(ERPNext/URY frontend). Its requirements are kept in
[docs/legacy-erpnext-requirements.md](docs/legacy-erpnext-requirements.md).

## Modules

| Module | Status | Purpose |
|---|---|---|
| `smart_restaurant_base` | skeleton | Security groups (cashier, cook, manager), later the setup wizard |
| `smart_restaurant_kds` | skeleton | Kitchen stations; tickets, real-time KDS UI and pickup display planned |
| `smart_restaurant_catalog` | working | Ingredients, recipes as kit BoMs (removable lines, paid extras), XLSX/JSON import-export with preview, bulk photo upload with matching |
| `smart_restaurant_translate` | working | Automatic translation of product, POS category and station names through LibreTranslate; manual translations are kept |
| `smart_restaurant_pos` | working | Dish modifiers in the POS from recipes: "Without …" (removable ingredients) and "+ …" (paid extras), on receipts, kitchen tickets and the kiosk; SmartRestaurant mode of the POS: big photo tiles and language flags |
| `smart_restaurant_menu` | working | Guest menu screen (photos, prices, rotating languages, auto-scroll) and menu API (JSON, photos) with a token, for Fully Kiosk and Home Assistant |
| `smart_restaurant_pos` | planned | POS and self-order kiosk UI extensions |

See [docs/roadmap.md](docs/roadmap.md).

## Branches

One branch per Odoo major version (`20.0`, later `21.0`), OCA style.

## Installation

Step-by-step guides: [Русский](docs/install.ru.md) · [Français](docs/install.fr.md)

## Development

```sh
docker compose up -d
# open http://localhost:8069, create a database, install "SmartRestaurant KDS"
```

Run the module tests:

```sh
docker compose run --rm odoo odoo -d sr_test -i smart_restaurant_translate,smart_restaurant_catalog,smart_restaurant_menu,smart_restaurant_pos \
  --test-tags /smart_restaurant_base,/smart_restaurant_kds,/smart_restaurant_translate,/smart_restaurant_catalog,/smart_restaurant_menu,/smart_restaurant_pos \
  --stop-after-init \
  --db_host db --db_user odoo --db_password odoo
```

Code style is checked with `pre-commit` (ruff, pylint-odoo).

## Contribution rules

- Extend Odoo through inheritance, `patch()` and `t-inherit` only. Do not copy
  files from Odoo (LGPL-3) or OCA (AGPL-3) into this repository: copied code keeps
  its original license and cannot be relicensed as MIT.
- Never rename native records; translations are presentation only.
- Every model change ships with tests.

## License

MIT, see [LICENSE](LICENSE). Odoo itself is LGPL-3.
