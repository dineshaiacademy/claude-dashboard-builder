---
name: dashboard-templates
description: Library of well-known retail dashboard templates (Executive Sales Overview, Store Performance Scorecard, Category & Product Mix, Inventory Health & Stock Cover, Customer & Loyalty Insights, Promotion Effectiveness) plus a generic analytics template for any data, each with ready-made bindings. Use for "which dashboard template", "show me retail report templates", "I need a store/inventory/promo/customer dashboard", "preview the templates", "generic dashboard for HR/finance/procurement data", or when report-studio needs a built-in template.
---

# Dashboard template library

Templates ship in `<this skill's base>/../report-studio/engine/templates/` as `<id>.html` (layout + slot manifest) and
`<id>.example.yaml` (complete report.yaml: datasets in the canonical retail column model + bindings for every slot).
Catalog with KPIs, slots and required columns: `references/retail-template-catalog.md`.

| id | For | Slots |
|---|---|---|
| `retail-executive-sales` | CXO / Head of Retail | Net sales, orders, AOV, margin %; sales & margin trend; channel mix; region; category; top stores |
| `store-performance` | Retail ops, regional managers | Active stores, sales/sq ft, avg store sales, margin %; region × format; weekly trend by region; ranking; bottom stores |
| `category-product-mix` | Category managers, buying | Units, SKUs sold, ASP, margin %; category sales + margin %; brand share; sub-category rank; category trend; top SKUs |
| `inventory-health` | Supply chain, replenishment | Stock value, days of supply, stock-out rate, aged stock; stock trend; stock-outs by region; cover by category; aged by store; critical items |
| `customer-loyalty` | CRM, loyalty | Active customers, repeat rate, spend/customer, member sales share; monthly actives; tier mix; segment value; spend bands; top customers |
| `promotion-effectiveness` | Marketing, pricing | Promo share, discount rate, promo margin %, promotions run; promo vs regular; promo type mix & performance; discount by category; campaign scorecard |
| `generic-analytics` | Any dataset (finance, HR, procurement, ops) | 4 KPIs, trend, mix, 2 breakdowns, detail table - titles set per binding |

## How to choose and use
1. Match the audience/question to a row above; if two fit, ask once (AskUserQuestion) and offer to build both from
   the same extract (several report.yaml files can share one project and staged data folder).
2. Show what it looks like before connecting real data: create a demo project
   `python3 <engine>/hrs_cli.py init "<folder>/<Name>" --template builtin:<id> --demo` then
   `python3 engine/hrs_cli.py refresh report.yaml` (demo SQLite, 300k sales lines, runs in seconds) and send/open the
   HTML. This is also the best coaching demo.
3. For real data keep the example bindings and make the dataset SQL output the same column names
   (`../report-studio/references/sap-hana-retail-sql.md`). Change titles/labels in bindings, not in the HTML.
4. A KPI or chart the user does not need: delete its binding (the slot shows "No data bound") or remove the card from
   a copy of the template saved in the project's `templates/` folder (then remove that slot from the manifest).
5. Different look (brand colours): copy the template to `templates/`, change the `:root` CSS variables
   (`--hrs-head`, `--hrs-accent`, `--hrs-c1..c10`), point `report.template` at the copy.
6. The user's own template from OneDrive/SharePoint → `custom-template-import` skill.
