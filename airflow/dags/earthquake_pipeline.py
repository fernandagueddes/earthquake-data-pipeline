
import json
import os
import sys

from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

# Permite que o Airflow encontre os módulos do Projeto 1
sys.path.insert(0, "/opt/airflow")

from airflow.sdk import DAG
from airflow.providers.standard.operators.python import PythonOperator

from src.extract.extract import extract_data
from src.transformation.transformation import transform_data
from src.load.load import load_data


# --------------------------------------------------
# CAMINHOS DOS ARQUIVOS
# --------------------------------------------------

PROJECT_DIR = Path("/opt/airflow")

RAW_FILE = PROJECT_DIR / "data/raw/earthquakes.json"

PROCESSED_FILE = PROJECT_DIR / "data/processed/earthquakes.csv"


# --------------------------------------------------
# TASK 1: EXTRACTION
# --------------------------------------------------

def extract_task_function():

    os.chdir(PROJECT_DIR)

    extract_data()

    if not RAW_FILE.exists():
        raise FileNotFoundError("Arquivo de extração não encontrado.")

    print("Extração concluída com sucesso!")


# --------------------------------------------------
# TASK 2: TRANSFORMATION
# --------------------------------------------------

def transform_task_function():

    with open(RAW_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    df = transform_data(data)

    PROCESSED_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(PROCESSED_FILE, index=False)

    print(f"{len(df)} registros transformados.")


# --------------------------------------------------
# TASK 3: VALIDATION
# --------------------------------------------------

def validation_task_function():

    df = pd.read_csv(PROCESSED_FILE)

    required_columns = [
        "event_id",
        "magnitude",
        "place",
        "event_time",
        "updated_at",
        "event_url",
        "longitude",
        "latitude",
        "depth"
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Colunas ausentes: {missing_columns}"
        )

    if df["event_id"].isna().any():
        raise ValueError("Existem registros sem event_id.")

    if df["event_id"].duplicated().any():
        raise ValueError("Existem event_id duplicados.")

    print(f"Validação concluída: {len(df)} registros verificados.")


# --------------------------------------------------
# TASK 4: LOADING
# --------------------------------------------------

def load_task_function():

    df = pd.read_csv(PROCESSED_FILE)

    datetime_columns = [
        "event_time",
        "updated_at"
    ]

    for column in datetime_columns:
        df[column] = pd.to_datetime(
            df[column],
            utc=True
        )

    load_data(df)

    print("Carregamento concluído com sucesso!")


# --------------------------------------------------
# CONFIGURAÇÃO DA DAG
# --------------------------------------------------

with DAG(
    dag_id="earthquake_pipeline",
    description="Pipeline de terremotos USGS com Python e PostgreSQL",
    start_date=datetime(2026, 1, 1),
    schedule="0 */6 * * *",
    catchup=False,
    max_active_runs=1,
    default_args={
        "owner": "data-engineering",
        "retries": 2,
        "retry_delay": timedelta(minutes=2)
    },
    tags=["earthquake", "etl", "postgresql"]
) as dag:

    extract_task = PythonOperator(
        task_id="extract",
        python_callable=extract_task_function
    )

    transform_task = PythonOperator(
        task_id="transform",
        python_callable=transform_task_function
    )

    validation_task = PythonOperator(
        task_id="validate",
        python_callable=validation_task_function
    )

    load_task = PythonOperator(
        task_id="load",
        python_callable=load_task_function
    )

    # ORDEM DE EXECUÇÃO DAS TASKS

    extract_task >> transform_task >> validation_task >> load_task
