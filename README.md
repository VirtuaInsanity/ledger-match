# Сверка выписки с учётом

CLI загружает вымышленную банковскую выписку в PostgreSQL и сравнивает её с четырьмя демонстрационными проводками. Суммы в копейках, одна валюта. Нужна отдельная пустая база, поскольку программа сама создаёт таблицы, представление и примеры.

## Запуск

Python 3.12, Bash, PostgreSQL 16. У локального пользователя должны быть права на создание БД и схем для тестов.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
createdb ledger_demo
export DATABASE_URL=postgresql:///ledger_demo
python -m pytest -q
python reconcile.py statement.csv
python reconcile.py statement.csv
```

Из шести строк первая загрузка записывает пять, вторая не добавляет ни одной. Состояния: A — совпало, B — 800 против 820, C — полная отмена, D — только в учёте, E — только в выписке.

## Где возможна ошибка

COPY складывает строки во временную таблицу. Сначала переносим пакет целиком, затем проверяем версии совпавших идентификаторов и суммы отмен. Это позволяет встретить отмену раньше оригинала. Один ON CONFLICT DO NOTHING скрыл бы подмену суммы, поэтому сравнение выполняется внутри той же транзакции. Ошибка откатывает весь пакет. Частичные отмены не поддерживаются.

## Необязательный запуск через Airflow

На Linux или WSL в том же окружении с DATABASE_URL:

```bash
pip install -r airflow-requirements.txt
export AIRFLOW_HOME="$PWD/.airflow" AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__DAGS_FOLDER="$PWD" PYTHONPATH="$PWD"
airflow db migrate
airflow dags test ledger_example 2026-01-01
```

Проверено на PostgreSQL 16.2: 5 тестов с изолированными схемами, CLI выдал все пять состояний. Локальный Airflow 2.10.5 выполнил повторное чтение файла через PythonOperator: 0 новых строк, 6 повторов. Это ручной демонстрационный DAG, без планировщика и подключения к банку.

## Изменения

- При неверной сумме в CSV импорт показывает номер строки и откатывает весь пакет.
