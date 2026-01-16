from __future__ import annotations

import os
import csv
from pathlib import Path
from typing import Iterable

import psycopg2
from psycopg2.extras import execute_batch

DATA_DIR = Path(__file__).resolve().parents[1] / "data"

DB_HOST = os.getenv("ERP_DB_HOST", "localhost")
DB_PORT = int(os.getenv("ERP_DB_PORT", "5432"))
DB_NAME = os.getenv("ERP_DB_NAME", "erp_source")
DB_USER = os.getenv("ERP_DB_USER", "erp_user")
DB_PASS = os.getenv("ERP_DB_PASS", "erp_pass")


def read_csv(path: Path) -> Iterable[dict]:
    with path.open("r", encoding="utf-8") as f:
        yield from csv.DictReader(f)


def connect():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
    )


def load_table(conn, table: str, columns: list[str], rows: list[dict], page_size: int = 2000) -> None:
    placeholders = ",".join(["%s"] * len(columns))
    collist = ",".join(columns)
    sql = f"INSERT INTO {table} ({collist}) VALUES ({placeholders}) ON CONFLICT DO NOTHING"

    values = []
    for r in rows:
        values.append(tuple(r.get(c, None) if r.get(c, "") != "" else None for c in columns))

    with conn.cursor() as cur:
        execute_batch(cur, sql, values, page_size=page_size)
    conn.commit()


def main() -> None:
    required = ["customers.csv", "orders.csv", "order_lines.csv", "payments.csv"]
    missing = [f for f in required if not (DATA_DIR / f).exists()]
    if missing:
        raise SystemExit(f"Missing CSVs in {DATA_DIR}: {missing}. Run gen_mock_erp_data.py first.")

    conn = connect()

    # Load in safe order
    customers = list(read_csv(DATA_DIR / "customers.csv"))
    orders = list(read_csv(DATA_DIR / "orders.csv"))
    order_lines = list(read_csv(DATA_DIR / "order_lines.csv"))
    payments = list(read_csv(DATA_DIR / "payments.csv"))

    load_table(conn, "customers", ["customer_id", "full_name", "email", "created_at_utc"], customers)
    load_table(conn, "orders", ["order_id", "customer_id", "order_status", "order_total", "order_ts_utc", "source_tz_offset_minutes", "created_at_utc"], orders)
    load_table(conn, "order_lines", ["order_line_id", "order_id", "sku", "quantity", "unit_price", "line_total"], order_lines)
    load_table(conn, "payments", ["payment_id", "order_id", "payment_method", "amount", "payment_ts_utc", "created_at_utc"], payments)

    conn.close()
    print("Loaded ERP source tables successfully.")


if __name__ == "__main__":
    main()
