# Fintech Data Engineering Milestones

Data engineering submissions that prepare and analyze customer and loan records. The milestones cover transformation lookup tables, a Dockerized Python-to-PostgreSQL pipeline, PySpark processing and SQL analysis, and an Airflow workflow with a Dash dashboard. The included presentation discusses a loan-risk use case; its proposed prediction and approval system is broader than the implemented data pipeline.

## What is implemented

- Cleaning, missing-value imputation, outlier capping, categorical encoding, and normalization.
- Lookup records documenting original values, replacements, methods, and affected IDs.
- Loan features, including installment calculations and previous-loan window features.
- Loading cleaned data and lookup tables into PostgreSQL.
- SQL and Spark analyses of loan amounts, income, interest rates, grades, and verification status.
- A manually triggered Airflow DAG that reads, transforms, exports, uploads, and launches a dashboard.
- Dashboard plots for interest rates, loan purposes, home ownership, loan amounts over time, and correlations.

## Repository structure

| Path | Contents |
| --- | --- |
| [M1/](M1/) | A saved transformation lookup CSV. |
| [M2/](M2/) | RAR submission containing Python code, Docker/Compose setup, input data, SQL queries, query screenshots, CSV results, and a milestone description. |
| [M3/M3_IET_P2_52_5930.ipynb](M3/M3_IET_P2_52_5930.ipynb) | PySpark notebook with saved table outputs. |
| [M3/](M3/) | Cleaned and lookup Parquet files. The cleaned file's filename begins with a space. |
| [M3/bonus/](M3/bonus/) | Additional query screenshots and CSV outputs. |
| [M4/airflow/](M4/airflow/) | Airflow Docker setup, Python requirements, DAG, transformation utilities, and input CSVs. |
| [M4/database/](M4/database/) | PostgreSQL and pgAdmin Compose setup. |
| [M4/dashboard/](M4/dashboard/) | Saved dashboard screenshots. |
| [M4/presentation.pptx](M4/presentation.pptx) | Loan-risk use case, analysis figures, and proposed business strategy. |

## Run milestone 2

Requirements: Docker with Docker Compose and a RAR extractor such as 7-Zip. The archived Dockerfiles specify **Python 3.11** and **PostgreSQL 13**.

From the repository root, with `7z` on your PATH:

```bash
7z x M2/m2_abdelrahman_mohamed_darwish_Networks_52-5930.rar -oM2
cd M2/m2_abdelrahman_mohamed_darwish_Networks_52-5930
docker compose up --build
```

Review the local database credentials in the extracted Compose file and `python_code/main.py` and keep them consistent. The Python container reads `data/fintech_data_12_52_5930.csv`, writes cleaned and lookup CSVs under `data/result_data/`, and attempts to create `fintech_dataset` and `lookup_table`. Existing tables are not replaced. pgAdmin is mapped to port **8080** and PostgreSQL to **5432**.

The archived SQL file is `m2_queries/m2_queries.sql`. Its queries refer to `encoded_grade` and `loan_issue_year`, while the transformation utilities use `grade_encoded` and do not create `loan_issue_year`; reconcile those references with the loaded schema before running the entire SQL file.

## Open milestone 3

The notebook uses Python, PySpark, and a Google Colab file-upload cell. For local inspection, install Jupyter and PySpark in an environment with a compatible Java runtime:

```bash
python -m pip install notebook pyspark
python -m notebook M3/M3_IET_P2_52_5930.ipynb
```

To execute it locally, skip or replace the Colab upload cell and update the input and output paths. It expects a raw file named `fintech_data_12_52_5930.parquet`, which is not included under that name. The committed cleaned Parquet is an output, not an equivalent raw input. The final export cell points to `/content/drive/MyDrive/parquet/`; configure a destination available in your environment. No Spark or Java version is pinned.

## Run milestone 4

Requirements: Docker with Docker Compose. The Dockerfile uses **Airflow 2.7.3** and the database Compose files use **PostgreSQL 13**. Additional Python dependencies are listed in [requirements.txt](M4/airflow/requirements.txt) without version pins. Run milestone 2 and milestone 4 separately because their published ports overlap.

From the repository root, using a POSIX shell:

```bash
cd M4/airflow
mkdir -p logs plugins data/result_data
docker compose build
docker compose up airflow-init
docker compose up -d postgres airflow-webserver airflow-scheduler
```

The directory command creates the CSV output directory, which the DAG does not create itself. The Airflow Compose project normally creates the `airflow_default` network; the database stack requires that external network. From a second terminal at the repository root:

```bash
cd M4/database
docker compose up -d
```

Review database and Airflow account settings before starting. The DAG targets `pgdatabase:5432/fintech`; keep its connection settings consistent with the database service. If you change the Compose project name, also update the database stack's external network name.

Open Airflow at `http://localhost:8080`, use the administrator account configured by initialization, unpause **`data_pipeline_M4`**, and trigger it manually. pgAdmin is available at `http://localhost:5050`.

The task sequence is:

```text
read_csv_file -> clean_and_process_data -> save_to_csv
             -> upload_to_postgres -> generate_dashboard
```

Generated CSVs go under `M4/airflow/data/result_data/`. The final task starts a Dash server in the scheduler container, exposed at `http://localhost:8050`. It is a blocking server task, so it remains running while the dashboard is served. PostgreSQL uploads use `if_exists="fail"`; reruns do not refresh existing tables. State-name enrichment also requires internet access to fetch its lookup page. Dependencies are unpinned, so package compatibility may need adjustment when rebuilding the images.

## Saved outputs

Browse the [milestone 3 bonus outputs](M3/bonus/), [dashboard screenshots](M4/dashboard/), and [presentation](M4/presentation.pptx) without running services. The milestone 2 archive preserves query screenshots and selected CSV results. The original dataset provider is not identified in the runnable source.

## Tech stack

Python, pandas, NumPy, SciPy, scikit-learn, requests, BeautifulSoup, PySpark/Spark SQL, PostgreSQL, SQLAlchemy, Docker Compose, Apache Airflow, Dash, Plotly, and pgAdmin.

## Author

Abdelrahman Darwish ([GitHub @darwish012](https://github.com/darwish012)).
