# SAP HANA SQL for the retail templates

The built-in templates' example bindings use a **canonical retail column model**. Map your HANA source into these
aliases in the dataset SQL and every example binding works unchanged.

| Alias | Meaning | Typical S/4HANA / ECC source |
|---|---|---|
| SALES_DATE | business date | `VBRK.FKDAT` (billing date, `YYYYMMDD` text) → `TO_DATE(FKDAT,'YYYYMMDD')`; POS: transaction date |
| STORE_ID / STORE_NAME | store / plant | `VBRP.WERKS`, `T001W.NAME1` |
| REGION / CITY | geography | `T001W.REGIO` (region key - join `T005U` for text), `T001W.ORT01` |
| FORMAT / SQFT | store format, selling area | site master / custom Z-table / CAR store attributes |
| CHANNEL | sales channel | `VBRK.VTWEG` (distribution channel) - join `TVTWT` for text |
| CATEGORY / SUBCATEGORY | merchandise hierarchy | `VBRP.MATKL` + `T023T.WGBEZ`; retail article hierarchy if used |
| PRODUCT_ID / SKU / PRODUCT_NAME / BRAND | article | `VBRP.MATNR`, `MAKT.MAKTX` (SPRAS='E'), `MARA.BRAND_ID` where available |
| CUSTOMER_ID | customer | `VBRK.KUNAG` (sold-to); loyalty ID from POS/CRM |
| ORDER_ID | transaction | `VBRK.VBELN` (billing doc) or POS transaction number |
| QTY / UNITS | quantity | `VBRP.FKIMG` |
| GROSS_SALES / DISCOUNT / NET_SALES | value | `VBRP.NETWR` (net, document currency); conditions (`PRCD_ELEMENTS`) for gross/discount |
| COGS / MARGIN | cost, margin | `VBRP.WAVWR` (cost), MARGIN = NETWR − WAVWR |
| ON_HAND_QTY / ON_HAND_VALUE | stock | `MARD.LABST` (unrestricted) / `MBEW.LBKUM`, `MBEW.SALK3`; S/4: stock CDS views |
| PROMO_ID / PROMO_TYPE | promotion | promotion management / POS discount data |

Check these mappings with the customer's SD/MM/FI team - Z-fields, custom hierarchies and SAP CAR are common in retail.
If SAP Customer Activity Repository (CAR) or a BW/4HANA layer exists, query its delivered calculation views
instead of raw ERP tables: they already resolve POS data, hierarchies and currency.

## Example: executive sales dataset from S/4HANA billing tables
```sql
SELECT TO_DATE(k."FKDAT", 'YYYYMMDD')            AS SALES_DATE,
       w."REGIO"                                 AS REGION,
       w."NAME1"                                 AS STORE_NAME,
       k."VTWEG"                                 AS CHANNEL,
       COALESCE(g."WGBEZ", p."MATKL")            AS CATEGORY,
       SUM(p."NETWR" * CASE WHEN k."VBTYP" IN ('N','O') THEN -1 ELSE 1 END)                AS NET_SALES,
       SUM((p."NETWR" - p."WAVWR") * CASE WHEN k."VBTYP" IN ('N','O') THEN -1 ELSE 1 END)  AS MARGIN,
       SUM(p."FKIMG" * CASE WHEN k."VBTYP" IN ('N','O') THEN -1 ELSE 1 END)                AS UNITS,
       COUNT(DISTINCT k."VBELN")                 AS ORDERS
FROM "VBRK" k
JOIN "VBRP" p   ON p."MANDT" = k."MANDT" AND p."VBELN" = k."VBELN"
JOIN "T001W" w  ON w."MANDT" = p."MANDT" AND w."WERKS" = p."WERKS"
LEFT JOIN "T023T" g ON g."MANDT" = p."MANDT" AND g."MATKL" = p."MATKL" AND g."SPRAS" = 'E'
WHERE k."MANDT" = '{{client}}'
  AND k."FKDAT" >= TO_DATS('{{months_ago:18}}')
  AND k."FKSTO" = ''                       -- not cancelled
  AND k."VKORG" = '{{sales_org}}'
GROUP BY TO_DATE(k."FKDAT", 'YYYYMMDD'), w."REGIO", w."NAME1", k."VTWEG", COALESCE(g."WGBEZ", p."MATKL")
```
`params: {client: "100", sales_org: "1000"}` in report.yaml. Document types/sign logic (`VBTYP`) and currency
(`NETWR` is in document currency `WAERK`) must be confirmed per system; for multi-currency use local-currency
amounts from `ACDOCA` (`HSL`) or a currency-converted calculation view.

## Calculation views
```sql
-- XS classic repository view
SELECT "SALES_DATE", "REGION", SUM("NET_SALES") AS NET_SALES
FROM "_SYS_BIC"."retail.reporting/CV_SALES_DAILY"
     ('PLACEHOLDER' = ('$$IP_FROM_DATE$$', '{{months_ago:12}}'))
GROUP BY "SALES_DATE", "REGION"
-- HDI container view
SELECT ... FROM "RETAIL_HDI"."retail.reporting::CV_SALES_DAILY" ...
```

## Performance rules for large extracts
1. **Aggregate in HANA.** Group to the grain the dashboard needs (day × store × category), not line items. A 200 M-row
   fact usually collapses to < 1 M rows. Only extract line items when the user explicitly needs them in Excel.
2. **Always filter dates** with a token (`{{months_ago:N}}`, `{{days_ago:N}}`) so the daily job stays bounded.
3. Select named columns, never `SELECT *` on ERP tables (hundreds of columns).
4. Keep `fetch_size` 20k-100k. Data streams to disk; memory stays flat.
5. Check the plan for heavy SQL with the HANA tools (`explain_plan`) before scheduling it.
6. Excel holds max 1,048,576 rows per sheet; the engine splits sheets automatically and caps at `excel_max_rows`
   (default 2 M). For more, use `excel: {mode: skip}` for that dataset and keep aggregated sheets in Excel.

## Retail KPI definitions used by the templates
- **Net sales** = gross sales − discounts − returns (excl. tax).  **Gross margin %** = (net sales − COGS) / net sales.
- **AOV / ATV** (average order/transaction value) = net sales / orders.  **ASP** = net sales / units.
- **Sales per sq ft** = net sales / selling area (sum over stores: total sales / total area).
- **Days of supply (cover)** = on-hand units / average daily unit sales.  **Stock-out rate** = store-SKUs at 0 / store-SKUs ranged.
- **Aged stock** = value of stock older than 90 days.  **Sell-through** = units sold / (units sold + on hand).
- **Repeat customer rate** = customers with > 1 order / active customers.  **Promo sales share** = promo net sales / net sales.
- **Discount rate** = discount / gross sales.  **Promo margin %** = promo margin / promo net sales.
