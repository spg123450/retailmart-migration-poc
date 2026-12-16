# RetailMart Multi-Warehouse Migration Metadata Framework (POC)

Data Engineering and Metadata Layer for the **AI-Powered Multi-Warehouse Migration Validation & Governance Framework for BigQuery**

This repository implements the **Data Engineering Layer**: synthetic enterprise data generation, source/target warehouse setup (Snowflake to BigQuery), extensible metadata connectors, canonical metadata normalization, a centralized BigQuery metadata repository, and RESTful metadata access APIs. Downstream validation engines, ACL migration, and AI agentic analysis are handled separately.

---

## Current Progress

### Milestone 1: Workspace Setup & RetailMart Synthetic Dataset (Completed)
- **Repository & Environment Scaffolding:** Configured a modular Python 3.11+ project structure in Visual Studio with an isolated virtual environment (`.venv`), pinned dependencies (`requirements.txt`), and Git exclusions (`.gitignore`).
- **Deterministic Synthetic Data Engine (`data_gen/generate_retailmart.py`):** Built a reproducible data generator (`SEED = 42`) using `Pandas`, `NumPy`, and `Faker` that creates a 6-table retail enterprise dataset (**266,000 rows**) with primary/foreign key integrity, chronological ordering, and exact integer-cent financial reconciliation.
- **Controlled Discrepancy Testbed:** Added an optional `--include-dirty` mode that preserves the clean baseline while outputting a mutated target dataset and a machine-readable `discrepancy_manifest.json` covering 6 documented anomalies (`DISC-01` to `DISC-06`: missing rows, unexpected nulls, duplicates, type mismatch, column rename, and financial drift).
- **Automated Verification (`tests/verify_synthetic_data.py`):** Verified exact row counts, nullability rules, referential integrity, financial totals, and timestamp ordering across all 266,000 clean records.

### Milestone 2: Common Metadata Model & Normalization Engine (Completed)
- **Canonical Metadata Schemas (`connectors/models.py`):** Defined Pydantic v2 models (`ExtractionRun`, `DatabaseMetadata`, `SchemaMetadata`, `TableMetadata`, `ColumnMetadata`, and `NormalizedMetadataBundle`) that standardize cross-warehouse structure while preserving original platform identifiers, precision/scale, and data types.
- **Base Connector Contract (`connectors/base.py`):** Created the abstract `BaseMetadataConnector` interface (`connect`, `extract_tables`, `extract_columns`, `disconnect`, `extract_all`) to enforce extraction-only separation of concerns and support future warehouse connectors.
- **Metadata Normalization Layer (`normalizer/metadata_normalizer.py`):** Built `MetadataNormalizer` to standardize identifier casing, parse warehouse nullability flags (`YES`/`NO`, `NULLABLE`/`REQUIRED`), reconstruct parameterized Snowflake types (such as `NUMBER(18,0)`), and classify platform types into `NormalizedTypeFamily` buckets without discarding original source types.
- **Offline Verification (`tests/test_metadata_models.py`, `tests/test_normalizer.py`):** Validated schema constraints, error rejection, and cross-platform type alignment between Snowflake and BigQuery metadata payloads.

### RetailMart Dataset Summary
| Table | Rows | Key Relationships & Characteristics |
| :--- | ---: | :--- |
| `CUSTOMERS` | 5,000 | PK `customer_id`; ~5% legitimate `NULL` phone values |
| `PRODUCTS` | 1,000 | PK `product_id`; fixed-decimal pricing (`unit_price`) |
| `ORDERS` | 50,000 | PK `order_id`, FK `customer_id`; `total_amount` equals sum of line items |
| `ORDER_ITEMS` | 150,000 | PK `order_item_id`, FKs `order_id`, `product_id` (1–5 items per order) |
| `PAYMENTS` | 50,000 | PK `payment_id`, FK `order_id`; `amount` reconciles 1:1 with `ORDERS` |
| `INVENTORY` | 10,000 | PK `inventory_id`, FK `product_id`; 10 warehouses x 1,000 products |
| **Total** | **266,000** | Clean and dirty CSV outputs are generated locally (git-ignored) |

---

## Current Repository Structure

```text
retailmart-migration-poc/
├── config/                          # Configuration templates (upcoming)
├── data_gen/
│   ├── generate_retailmart.py       # Synthetic data & discrepancy generator (implemented)
│   └── output/                      # Local CSV outputs (git-ignored)
├── sql/                             # Snowflake & BigQuery DDLs (upcoming)
├── connectors/
│   ├── __init__.py
│   ├── base.py                      # Abstract BaseMetadataConnector contract (implemented)
│   └── models.py                    # Canonical Pydantic v2 metadata models (implemented)
├── normalizer/
│   ├── __init__.py
│   └── metadata_normalizer.py       # Cross-warehouse metadata normalizer (implemented)
├── repository/                      # BigQuery metadata repository loader (upcoming)
├── api/                             # FastAPI metadata access service (upcoming)
├── tests/
│   ├── verify_synthetic_data.py     # Synthetic data integrity checks (implemented)
│   ├── test_metadata_models.py      # Common metadata model verification (implemented)
│   └── test_normalizer.py           # Offline normalizer verification (implemented)
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Tech Stack (Active & Planned)
- **Language & Runtime:** Python 3.11+
- **Data Generation & Validation:** Pandas, NumPy, Faker, Pydantic v2
- **Development Tools:** Visual Studio, Git
- **Planned Cloud & API Stack:** Snowflake (`snowflake-connector-python`), Google Cloud Platform (BigQuery, `google-cloud-bigquery`, Cloud Storage, IAM), FastAPI, Uvicorn

---

## Quick Start & Verification

1. **Activate the virtual environment:**
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
3. **Generate and verify the RetailMart datasets (Task 1):**
   ```powershell
   python data_gen/generate_retailmart.py --include-dirty
   python tests/verify_synthetic_data.py
   ```
4. **Verify the Common Metadata Model and Normalizer (Tasks 5 & 8):**
   ```powershell
   python tests/test_metadata_models.py
   python tests/test_normalizer.py
   ```

---

## Implementation Roadmap
- [x] **Task 1:** Workspace scaffolding & RetailMart synthetic data generation
- [x] **Task 5:** Common metadata model & base connector interface
- [x] **Task 8:** Metadata normalization layer
- [ ] **Tasks 6 & 7:** Snowflake and BigQuery metadata connectors *(Next)*
- [ ] **Tasks 2, 3, 4 & 9:** GCP/Snowflake environment setup, DDLs, and data loading
- [ ] **Tasks 10 & 11:** BigQuery repository loader and FastAPI metadata service