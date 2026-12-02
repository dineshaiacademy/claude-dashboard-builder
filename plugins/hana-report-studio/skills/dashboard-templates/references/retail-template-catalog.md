# Retail template catalog

All templates: dark header with report meta chips (source, rows analysed, workbook), Load Excel / Print toolbar,
12-column responsive grid, KPI cards with delta + sparkline, sortable tables with data bars, print-friendly CSS.

## retail-executive-sales - Executive Sales Overview
Question: How is the business trading and where does revenue come from?
Dataset `sales_daily`: SALES_DATE, REGION, STORE_NAME, CHANNEL, CATEGORY, NET_SALES, MARGIN, UNITS, ORDERS (day × store × channel × category).
Slots: kpi_net_sales (sum, month, vs prior month) · kpi_orders · kpi_aov (ratio NET_SALES/ORDERS) · kpi_margin_pct
(ratio MARGIN/NET_SALES) · sales_trend (combo, month, NET_SALES + MARGIN) · channel_mix (donut) · sales_by_region
(hbar) · category_sales (bar) · top_stores (table: sales, margin, orders, units, margin %, AOV).

## store-performance - Store Performance Scorecard
Question: Which stores perform, which need attention?
Datasets `store_summary` (one row per store: STORE_ID, STORE_NAME, REGION, CITY, FORMAT, SQFT, NET_SALES, MARGIN,
ORDERS, SALES_PER_SQFT) and `store_daily` (SALES_DATE, REGION, STORE_NAME, NET_SALES).
Slots: kpi_stores (nunique) · kpi_sales_sqft (ratio NET_SALES/SQFT) · kpi_avg_store (avg) · kpi_margin_pct ·
region_format (stacked REGION × FORMAT) · store_trend (line, week, series REGION) · store_ranking (top 25) ·
bottom_stores (lowest sales/sq ft).

## category-product-mix - Category & Product Mix
Question: Which categories, brands and SKUs drive sales and margin?
Dataset `product_daily`: SALES_DATE, CATEGORY, SUBCATEGORY, BRAND, PRODUCT_ID, SKU, PRODUCT_NAME, UNITS, NET_SALES, MARGIN.
Slots: kpi_units · kpi_skus (nunique PRODUCT_ID per month) · kpi_asp (ratio NET_SALES/UNITS) · kpi_margin_pct ·
category_perf (combo: sales + margin %) · brand_share (donut top 8 + Others) · subcategory_rank (hbar top 12) ·
category_trend (stacked month × category) · top_skus (table).

## inventory-health - Inventory Health & Stock Cover
Question: Where are we out of stock, over-stocked or ageing?
Datasets `inv_weekly` (SNAPSHOT_DATE, REGION, STORE_NAME, CATEGORY, ON_HAND_QTY, ON_HAND_VALUE, AVG_DAILY_UNITS,
STOCKOUTS, ITEMS, AGED_VALUE), `inv_latest` (same, latest snapshot, no date), `critical_items` (store × SKU rows with
DAYS_OF_SUPPLY < 3). Snapshot data → bindings use `complete_periods_only: false`.
Slots: kpi_onhand_value · kpi_dos (ratio ON_HAND_QTY/AVG_DAILY_UNITS) · kpi_stockout_rate (ratio STOCKOUTS/ITEMS,
invert) · kpi_aged_value (invert) · onhand_trend (area) · stockout_by_region · dos_by_category · aged_by_store (table)
· critical_items (table).
HANA hint: stock from MARD/MBEW or stock CDS views; daily sales velocity from billing/POS over the last 28 days.

## customer-loyalty - Customer & Loyalty Insights
Question: How many customers are active, do they come back, what are they worth?
Datasets `customer_summary` (one row per customer: CUSTOMER_ID, SEGMENT, LOYALTY_TIER, CITY, ORDERS, NET_SALES,
FIRST_PURCHASE, LAST_PURCHASE, IS_REPEAT, SPEND_BAND), `customer_daily` (SALES_DATE, CUSTOMER_ID, NET_SALES),
`member_daily` (SALES_DATE, NET_SALES, LOYALTY_SALES).
Slots: kpi_customers (nunique per month) · kpi_repeat (avg IS_REPEAT) · kpi_spend (avg) · kpi_loyalty_share (ratio)
· active_trend · tier_mix (donut) · segment_value (combo sales + customer count) · spend_bands · top_customers.
Privacy: customer IDs only, no names/contact data unless the user explicitly needs them and is entitled to.

## promotion-effectiveness - Promotion Effectiveness
Question: Are promotions driving profitable sales?
Datasets `promo_daily` (SALES_DATE, CATEGORY, SALES_TYPE Promo/Regular, PROMO_TYPE, GROSS_SALES, DISCOUNT,
NET_SALES, MARGIN, PROMO_SALES, PROMO_MARGIN), `promo_scorecard` (one row per promotion).
Slots: kpi_promo_share · kpi_discount_rate (invert) · kpi_promo_margin · kpi_promos · promo_vs_regular (stacked week)
· promo_type_mix (donut) · discount_by_category · promo_type_perf (combo) · promo_table.

## generic-analytics - Analytics Dashboard (any data)
Slots: kpi_1..kpi_4, trend (line), mix (donut), breakdown_1 (bar), breakdown_2 (hbar), detail (table).
Every title comes from the binding (`title:`), so it fits finance (GL by cost centre), HR (headcount by department),
procurement (spend by vendor), service (tickets by priority) or any HANA dataset.
