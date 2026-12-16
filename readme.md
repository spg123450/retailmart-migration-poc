# RetailMart Multi-Warehouse Migration Metadata Framework (POC)

Data Engineering and Metadata Layer for the **AI-Powered Multi-Warehouse Migration Validation & Governance Framework for BigQuery**.

This repository focuses on the **Data Engineering Layer**: synthetic enterprise data generation, source/target warehouse setup (Snowflake to BigQuery), extensible metadata connectors, canonical metadata normalization, a centralized BigQuery metadata repository, and RESTful metadata access APIs. Downstream validation engines, ACL migration, and AI agentic analysis are handled separately.

---

## Current Progress

### Milestone 1: Workspace Setup & RetailMart Synthetic Dataset (Completed)
- **Repository & Environment Scaffolding:** Configured a modular Python 3.11+ project structure in Visual Studio with an isolated virtual environment (`.venv`), pinned dependencies (`requirements.txt`), and Git exclusions (`.gitignore`).
- **Deterministic Synthetic Data Engine (`data_gen/generate_retailmart.py`):** Built a reproducible data generator (`SEED = 42`) using `Pandas`, `NumPy`, and `Faker` that creates a 6-table retail enterprise dataset (**266,000 rows**) with strict primary/foreign key integrity, chronological ordering, and exact integer-cent financial reconciliation.
- **Controlled Discrepancy Testbed:** Added an optional `--include-dirty` mode that preserves the clean baseline while outputting a mutated target dataset and a machine-readable `discrepancy_manifest.json` covering 6 documented anomalies (`DISC-01` to `DISC-06`: missing rows, unexpected nulls, duplicates, type mismatch, column rename, and financial drift).
- **Automated Verification (`tests/verify_synthetic_data.py`):** Implemented and passed automated checks verifying exact row counts, nullability rules, referential integrity, financial totals, and timestamp ordering across all 266,000 clean records.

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
├── connectors/                      # Snowflake & BigQuery metadata connectors (upcoming)
├── normalizer/                      # Canonical metadata normalization layer (upcoming)
├── repository/                      # BigQuery metadata repository loader (upcoming)
├── api/                             # FastAPI metadata access service (upcoming)
├── tests/
│   └── verify_synthetic_data.py     # Automated data integrity checks (implemented)
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Tech Stack (Active)
- **Language & Runtime:** Python 3.11+
- **Data Generation:** Pandas, NumPy, Faker
- **Development Tools:** Visual Studio, Git
- **Planned Cloud & API Stack:** Snowflake, Google Cloud Platform (BigQuery, Cloud Storage, IAM), Pydantic, FastAPI, Uvicorn

---

## Quick Start (Current Milestone)

1. **Activate the virtual environment:**
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
3. **Generate the RetailMart datasets (clean + controlled dirty):**
   ```powershell
   python data_gen/generate_retailmart.py --include-dirty
   ```
4. **Run the data integrity verification suite:**
   ```powershell
   python tests/verify_synthetic_data.py
   ```
   Expected result: `ALL CHECKS PASSED: 266,000 rows verified (counts, nulls, FKs, finance, timestamps).`

---

## Implementation Roadmap
- [x] **Task 1:** Workspace scaffolding & RetailMart synthetic data generation
- [ ] **Task 5:** Common metadata model & base connector interface *(Next)*
- [ ] **Task 8:** Metadata normalization layer
- [ ] **Tasks 6 & 7:** Snowflake and BigQuery metadata connectors
- [ ] **Tasks 2, 3, 4 & 9:** GCP/Snowflake environment setup, DDLs, and data loading
- [ ] **Tasks 10 & 11:** BigQuery repository loader and FastAPI metadata service