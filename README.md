# sale_tiered_pricing

[![tests](https://github.com/sebpost2/sale_tiered_pricing/actions/workflows/tests.yml/badge.svg)](https://github.com/sebpost2/sale_tiered_pricing/actions/workflows/tests.yml)

An Odoo 19 addon that applies volume discount tiers to quotation lines
automatically, flags quotations whose aggregate margin falls below a
configurable minimum, and extends the quotation PDF to show the applied
tier.

The problem it solves: a salesperson who types a quantity should get the
agreed volume discount without looking it up, and should see straight away
when the resulting quotation is below the margin the company wants to keep.

## What it does

- **Volume discount tiers** (`sale.pricing.tier`): a global, ordered ladder
  of quantity thresholds and discount percentages. Sales, Configuration,
  Pricing Tiers.
- **Automatic discounting**: each quotation line's quantity is matched
  against the tier ladder (the highest threshold the quantity reaches wins)
  and the discount is applied to Odoo's native `discount` field — no
  parallel pricing mechanism. Installing the module turns on Settings,
  Sales, Discounts, so the discount column shows.
- **Margin guard**: a configurable minimum margin percentage (Settings,
  Sales), stored per company, is checked against the quotation's aggregate
  margin, computed by Odoo's own `sale_margin` module. Quotations below the
  minimum show a warning banner. The guard flags — it never blocks saving.
  A minimum of 0 turns it off.
- **Quotation PDF**: shows which tier was applied per line.
- **In Spanish too**: `i18n/es.po`, with the Latin American wording of
  Odoo's sales app, so a Peruvian (`es_PE`) user sees the module in
  Spanish. The margin warning is built when read, in the reader's language.

![Margin guard on a quotation below the minimum](docs/screenshots/margin-guard.png)
![Pricing tier configuration](docs/screenshots/pricing-tiers.png)
![Generated quotation PDF](docs/screenshots/quotation-pdf.png)

*Screenshots in Spanish (Peru), from the demo data: fictitious companies and prices.*

## Stack

- Odoo 19 (Python ORM, XML views, QWeb report), depending on the standard
  `sale` and `sale_margin` modules
- PostgreSQL and Odoo run through Docker Compose
- Odoo's own test framework (`odoo.tests.TransactionCase`), run by GitHub
  Actions

## Architecture

Everything lives in `addons/sale_tiered_pricing/`:

| Path | Role |
| --- | --- |
| `models/pricing_tier.py` | The `sale.pricing.tier` model: validation (no negative quantity, discount between 0 and 100, no two tiers on the same threshold) and the hooks that re-match draft quotation lines when the ladder changes. |
| `models/sale_order_line.py` | Stored computed `tier_id` on `sale.order.line`, and an extension of Odoo's `_compute_discount` that writes the tier's percentage. |
| `models/sale_order.py` | The margin guard: a stored boolean flag and a non-stored, translated warning message on `sale.order`. |
| `models/res_config_settings.py`, `views/` | The minimum margin setting, the tier list, and the banner on the quotation form. |
| `report/quotation_report.xml` | Extends the standard quotation report with the applied tier. |
| `security/`, `data/` | Access rights, the discount group, and demo data. |
| `tests/test_pricing_tier.py` | The test suite. |

The original design spec and implementation plan are in `docs/superpowers/`.

## Design decisions

**Tiers live on their own model.** Volume discounts are usually negotiated
at the company level — "10 or more gets 5% off" — not configured per
product. Putting tiers on their own model (`sale.pricing.tier`) instead of
as fields on `product.template` keeps the discount ladder in one place,
editable without touching every product, and keeps `sale.order.line`'s job
limited to *matching* a tier rather than *defining* one.

**Changing the ladder only re-prices draft quotations.** Creating, editing
or deleting a tier re-matches the lines of draft quotations. Lines of sent
or confirmed orders keep the discount they had; if their tier is deleted
they only lose the link to it. This is why the line's discount does not
declare an ORM dependency on the tier's percentage: that trigger would fire
for every order state. The tier model notifies draft lines explicitly
instead.

**The discount is Odoo's own field.** Totals, taxes, margins and invoices
already read `discount`, so nothing downstream had to be changed.

**The guard warns, it does not block.** Selling below the minimum is
sometimes a deliberate decision; the module makes it visible and leaves the
decision to the user.

**The warning message is not stored.** It is computed when read, so two
users with different languages looking at the same quotation each see it in
their own.

## Running it

```bash
docker compose up -d
docker compose exec odoo odoo -d sale_tiered_pricing -i sale_tiered_pricing --with-demo --db_host=db --db_user=odoo --db_password=odoo --stop-after-init
```

Then open `http://localhost:8069` (user `admin`, password `admin`). These
are throwaway credentials for a local container; do not reuse them
anywhere else.

`--with-demo` loads an example: three tiers (10+, 50+, 100+), a 25% minimum
margin, and a quotation for Oficinas Misti SAC where 120 chairs reach the
15% tier and pull the whole quote to a 23.6% margin, so the warning shows.
Drop the flag for an empty database.

## Running the tests

```bash
docker compose exec odoo odoo -d sale_tiered_pricing_test -i sale_tiered_pricing --test-enable --test-tags /sale_tiered_pricing --stop-after-init --db_host=db --db_user=odoo --db_password=odoo
```

The suite (24 tests in `tests/test_pricing_tier.py`) covers tier matching
at and around each threshold, recomputation when a quantity or a tier
changes, what happens to confirmed orders when a tier is edited or deleted,
section lines, currency rounding, the margin guard on single-line,
multi-line and empty quotations, the Spanish translation of the warning,
and rendering of the quotation report.

CI runs them on every push against the stock `odoo:19` image, once without
and once with demo data. The badge at the top shows the current result.

## Known limitations

- The tier discount replaces whatever discount the line had. A line that
  matches no tier is reset to 0%, even if a pricelist rule had set a
  discount; the module does not reconcile tier and pricelist discounts.
- Changing the quantity of a line re-matches its tier in any order state,
  including confirmed orders. Only changes to the *ladder* are limited to
  drafts.
- Tiers are global: one ladder for all products, categories and companies.
  Only the minimum margin is per company.

## Scope

Deliberately out of scope: multi-currency tier thresholds, per-product or
per-category tier scoping (tiers are global), and blocking save when the
margin guard triggers.
