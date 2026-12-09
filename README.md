# ExpiryGuard — Data Cleaning, EDA & Validation

## Overview

This module prepares the historical pharmacy transaction data and Egyptian medicine catalog for the ExpiryGuard project. The scope is data understanding, cleaning, exploratory data analysis (EDA), validation and export. Product mapping, feature engineering for forecasting, and model training are downstream tasks and are not performed here.

## Data sources

| Dataset | Required input files | Purpose |
| --- | --- | --- |
| [Indonesian Retail Pharmacy Dataset (IRPD)](https://data.mendeley.com/datasets/w6zjtdjk9m) | `sales_processed.csv`, `stock_processed.csv`, `stock_raw.csv` | Historical sales and inventory movements; raw stock is used to restore `Warehouse`. |
| [Egyptian Drug Database](https://github.com/karem505/egyptian-drug-database) | `egyptian-drugs.csv` | Local medicine names, metadata and catalog prices in EGP for later mapping. |

The publisher-processed transaction files are used as the starting point. Original source files remain unchanged. Check the source licenses and the team's data-sharing policy before redistributing datasets. Large datasets are not included in this module.

## Cleaning workflow

- Inspect data types, missing values, duplicate rows and distributions.
- Sales: exclude services, cosmetics and milk; retain herbal and unclassified records for review. Parse dates and numeric quantities, trim text and flag questionable expiry dates, batch identifiers, categories and prices.
- Stock: restore `Warehouse` using `RowNumber` and verify the corresponding `DrugCode`. Exclude known out-of-scope categories and explicit test entries. Preserve and flag negative balances; verify `InitialStock + StockIn - StockOut = RemainingStock`.
- Egyptian catalog: trim text, remove exact duplicates, check positive prices and flag incomplete mapping metadata. Missing ingredients are not fabricated.
- EDA: analyze transaction activity over time, fast/slow-moving products, expiry timing, inventory movements, negative stock, weekday patterns and Egyptian price distribution. Quantities are compared within compatible units.
- Validation: check unique source row IDs, required fields, positive sales quantities and catalog prices, stock arithmetic, nonnegative stock flows, exclusions and catalog duplicates. Export the cleaned datasets and audit reports.

## Results

| Dataset | Before | After | Removed |
| --- | ---: | ---: | ---: |
| Sales | 627,389 | 618,201 | 9,188 |
| Stock | 775,560 | 766,108 | 9,452 |
| Egyptian catalog | 25,070 | 25,066 | 4 |
| **Total** | **1,428,019** | **1,409,375** | **18,644** |

The saved notebook includes 10 visualizations and the validation report records **12 of 12 structural checks passed**. This does not imply that every retained value is reliable: quality flags preserve known limitations for downstream review.

## Run locally

1. Download the four required CSV files from the sources above (or use the team's authorized copies).
2. Place them in this directory, next to the notebook, with the exact filenames in the table.
3. From this directory, install dependencies and launch Jupyter:

```bash
python -m pip install -r requirements.txt
python -m notebook
```

4. Open `ExpiryGuard_EDA_and_Cleaning.ipynb` and run all cells in order. The notebook writes outputs to `cleaned_data/`.

The dependency list is unpinned; exact package versions from the original run were not recorded. The repository copy retains aggregate outputs and charts but omits row-level previews. The original notebook is unchanged.

## Outputs and handoff

| Output | Description |
| --- | --- |
| `cleaned_data/cleaned_sales.csv` | Cleaned sales transactions with expiry and quality flags |
| `cleaned_data/cleaned_stock.csv` | Cleaned inventory movements with warehouse and balance flags |
| `cleaned_data/cleaned_egyptian_drugs.csv` | Cleaned Egyptian medicine catalog |
| `cleaning_summary.csv` | Snapshot of record counts before and after cleaning |
| `validation_report.csv` | Snapshot of structural validation results |
| `exclusion_log.csv` | Snapshot of reasons and counts for excluded records |

The three report snapshots are included in the repository; running the notebook regenerates these reports inside `cleaned_data/`. The large cleaned CSV files are generated locally or shared separately through the team's approved storage.

## Important limitations for the next stage

- Preserve the original `DrugCode`; compare quantities using `DrugCode` and compatible `Unit` values. Do not assume package conversion factors.
- Review `CategoryReview`, `BatchReview`, `ExpiryStatus`, `NegativeStock`, `MappingReview` and `PriceReview` before mapping or analysis.
- Stock balances are not available at batch level; current batch quantities and expiry dates must come from user input or clearly labeled synthetic demonstration data.
- Egyptian catalog prices may be outdated retail prices and are not verified purchase costs.
- Historical demand is Indonesian, not Egyptian. Mapping to local names creates an Egyptian-like demonstration dataset, not evidence of actual Egyptian demand.

The next stage is product mapping, integration, demand-forecasting feature engineering, model training and evaluation. No mapping or training is included in this preprocessing module.
