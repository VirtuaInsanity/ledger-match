from pathlib import Path

import pendulum
from airflow import DAG
from airflow.operators.python import PythonOperator


def import_sample():
    from reconcile import run
    run(Path(__file__).with_name("statement.csv"))


with DAG("ledger_example", schedule=None, catchup=False,
         start_date=pendulum.datetime(2026, 1, 1, tz="UTC")) as dag:
    PythonOperator(task_id="load_and_compare", python_callable=import_sample)
