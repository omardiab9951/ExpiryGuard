# ExpiryGuard: Drug Mapping

Maps products from the Indonesian Retail Pharmacy Dataset (IRPD) to medicines in the Egyptian Drug Database, so that sales and stock records carry Egyptian drug names and prices in EGP.

The result is **Egyptian-like** data: names and prices are Egyptian, while the underlying transactions remain those of the Indonesian pharmacy.

## Repository structure

| Branch | Contents |
|---|---|
| Notebook branch | `ExpiryGuard_Mapping.ipynb` and this README |
| Dataset branch | Generated data files listed below |

## Generated files

Running the notebook produces the following files, which are stored in the dataset branch.

| File | Rows | Description |
|---|---|---|
| `mapped_sales.csv` | 618,201 | Sales transactions with Egyptian names and prices |
| `mapped_stock.csv` | 766,108 | Stock transactions with Egyptian names and prices |
| `drug_mapping.csv` | 3,935 | Mapping table, one row per product |
| `mapping_report.csv` | 9 | Summary counts of mapping results |

Sales and stock use the same `DrugCode`, so a product maps to the same Egyptian drug in both.

## Method

1. **Product extraction.** Unique products are taken from sales and stock by `DrugCode` (3,935 products).
2. **Feature extraction.** For each Indonesian product, the notebook infers the active ingredient, strength (normalized to mg) and dosage form group from the product name and unit.
3. **Candidate pool.** Egyptian drugs flagged for review, with unknown route, or with invalid names are excluded.
4. **Confirmed matching.** A product is confirmed when an Egyptian drug has the same single active ingredient, the same strength, and the same dosage form group. When several Egyptian drugs qualify, one is selected deterministically.
5. **Approximate matching.** Remaining products receive a representative Egyptian drug of the same dosage form and a similar price rank. These matches are not evidence of equivalence and are flagged accordingly.
6. **Application.** The same mapping table is applied to sales and stock. Row counts are unchanged.

## Mapping status

| Status | Products | Share of sales rows | Meaning |
|---|---|---|---|
| `confirmed` | 431 | 11.6% | Same ingredient, strength and dosage form |
| `approximate` | 3,504 | 88.4% | Representative drug by dosage form and price rank |

Most Indonesian products are brand names that do not state an active ingredient, which is why most could not be confirmed.

## Added columns

| Column | Description |
|---|---|
| `MappingStatus` | `confirmed` or `approximate` |
| `DrugName_EN`, `DrugName_AR` | Egyptian drug name in English and Arabic |
| `ActiveIngredient` | Scientific name of the Egyptian drug |
| `Manufacturer_EG` | Egyptian manufacturer |
| `UnitPrice_EGP` | Egyptian unit price |
| `TotalPrice_EGP` | `Quantity` x `UnitPrice_EGP` (sales only) |

Original values are kept as `DrugName_ID`, `UnitPrice_IDR` and `TotalPrice_IDR`.

## Reproducing the results

1. Place `cleaned_sales.csv`, `cleaned_stock.csv` and `cleaned_egyptian_drugs.csv` in the same folder as the notebook.
2. Run all cells in order.

Requirements: Python 3, pandas, numpy. The result is deterministic.

## Limitations

- `approximate` rows are representative only. Their Egyptian name and price should not be read as the real product.
- Egyptian prices are per pack, while Indonesian quantities may be per tablet or per pack, so `TotalPrice_EGP` is suitable for relative comparison only.
- The Egyptian Drug Database is a community project, not an official Egyptian Drug Authority file.

## Data sources

- IRPD (Indonesian Retail Pharmacy Dataset): https://data.mendeley.com/datasets/w6zjtdjk9m
- Egyptian Drug Database: https://github.com/karem505/egyptian-drug-database
