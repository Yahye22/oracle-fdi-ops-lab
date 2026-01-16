from __future__ import annotations

import csv
import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Reproducibility
random.seed(42)

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DATA_DIR.mkdir(exist_ok=True)

@dataclass(frozen=True)
class Settings:
    n_customers: int = 500
    n_orders: int = 5000
    max_lines_per_order: int = 5
    duplicate_order_rate: float = 0.01          # ~1% duplicate order_id rows
    broken_customer_fk_rate: float = 0.005      # ~0.5% orders with invalid customer_id
    null_customer_fk_rate: float = 0.005        # ~0.5% orders with null customer_id
    late_arrival_rate: float = 0.02             # ~2% orders/payments created_at later than event ts
    tz_offset_choices: tuple[int, ...] = (-480, -420, -360, -300, -240, -60, 0, 60, 120, 330)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def gen_customers(s: Settings) -> list[dict]:
    base = utc_now() - timedelta(days=365)
    rows = []
    for cid in range(1, s.n_customers + 1):
        created = base + timedelta(minutes=random.randint(0, 365 * 24 * 60))
        rows.append({
            "customer_id": cid,
            "full_name": f"Customer {cid}",
            "email": f"customer{cid}@example.com" if random.random() > 0.05 else "",  # 5% missing email
            "created_at_utc": iso(created),
        })
    return rows


def gen_orders(s: Settings, customer_ids: list[int]) -> list[dict]:
    base_event = utc_now() - timedelta(days=30)
    rows = []
    for oid in range(1, s.n_orders + 1):
        tz_offset = random.choice(s.tz_offset_choices)

        # Event timestamp in "local time" concept, but we store UTC plus offset field
        event_ts = base_event + timedelta(minutes=random.randint(0, 30 * 24 * 60))
        event_ts_utc = event_ts.astimezone(timezone.utc)

        # created_at sometimes lags (late arrival)
        created_at = event_ts_utc
        if random.random() < s.late_arrival_rate:
            created_at = event_ts_utc + timedelta(hours=random.randint(6, 72))

        cust_id: int | None
        r = random.random()
        if r < s.null_customer_fk_rate:
            cust_id = None
        elif r < s.null_customer_fk_rate + s.broken_customer_fk_rate:
            cust_id = max(customer_ids) + random.randint(1, 50)  # invalid FK
        else:
            cust_id = random.choice(customer_ids)

        status = random.choice(["BOOKED", "SHIPPED", "CANCELLED", "INVOICED"])
        total = round(random.uniform(10.0, 1200.0), 2)

        rows.append({
            "order_id": oid,
            "customer_id": "" if cust_id is None else cust_id,
            "order_status": status,
            "order_total": f"{total:.2f}",
            "order_ts_utc": iso(event_ts_utc),
            "source_tz_offset_minutes": tz_offset,
            "created_at_utc": iso(created_at),
        })

        # Duplicate some order_ids (simulate upstream duplication)
        if random.random() < s.duplicate_order_rate:
            dup = dict(rows[-1])
            # Slightly change created_at to look like a re-send/replay
            dup["created_at_utc"] = iso(datetime.fromisoformat(rows[-1]["created_at_utc"]) + timedelta(minutes=5))
            rows.append(dup)

    return rows


def gen_order_lines(s: Settings, orders: list[dict]) -> list[dict]:
    rows = []
    line_id = 1
    for o in orders:
        oid = int(o["order_id"])
        n_lines = random.randint(1, s.max_lines_per_order)
        for _ in range(n_lines):
            qty = random.randint(1, 5)
            unit = round(random.uniform(5.0, 250.0), 2)
            line_total = round(qty * unit, 2)
            rows.append({
                "order_line_id": line_id,
                "order_id": oid,
                "sku": f"SKU-{random.randint(1000, 9999)}",
                "quantity": qty,
                "unit_price": f"{unit:.2f}",
                "line_total": f"{line_total:.2f}",
            })
            line_id += 1

    # Add a few broken order_id references
    for _ in range(25):
        rows.append({
            "order_line_id": line_id,
            "order_id": max(int(o["order_id"]) for o in orders) + random.randint(1, 50),
            "sku": f"SKU-{random.randint(1000, 9999)}",
            "quantity": 1,
            "unit_price": "9.99",
            "line_total": "9.99",
        })
        line_id += 1

    return rows


def gen_payments(s: Settings, orders: list[dict]) -> list[dict]:
    rows = []
    pid = 1
    for o in orders:
        # Not all orders have payments (e.g., cancelled or unpaid)
        if o["order_status"] in ("CANCELLED",) or random.random() < 0.10:
            continue

        amount = float(o["order_total"])
        order_ts = datetime.fromisoformat(o["order_ts_utc"])
        pay_ts = order_ts + timedelta(minutes=random.randint(1, 180))
        created_at = pay_ts
        if random.random() < s.late_arrival_rate:
            created_at = pay_ts + timedelta(hours=random.randint(6, 48))

        rows.append({
            "payment_id": pid,
            "order_id": int(o["order_id"]),
            "payment_method": random.choice(["CARD", "ACH", "WIRE"]),
            "amount": f"{amount:.2f}",
            "payment_ts_utc": iso(pay_ts),
            "created_at_utc": iso(created_at),
        })
        pid += 1

    # Add a few payments that reference non-existent orders
    for _ in range(10):
        rows.append({
            "payment_id": pid,
            "order_id": max(int(o["order_id"]) for o in orders) + random.randint(1, 100),
            "payment_method": "CARD",
            "amount": "19.99",
            "payment_ts_utc": iso(utc_now() - timedelta(days=1)),
            "created_at_utc": iso(utc_now()),
        })
        pid += 1

    return rows


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    s = Settings()

    customers = gen_customers(s)
    customer_ids = [int(r["customer_id"]) for r in customers]

    orders = gen_orders(s, customer_ids)
    order_lines = gen_order_lines(s, orders)
    payments = gen_payments(s, orders)

    write_csv(DATA_DIR / "customers.csv", ["customer_id", "full_name", "email", "created_at_utc"], customers)
    write_csv(DATA_DIR / "orders.csv", ["order_id", "customer_id", "order_status", "order_total", "order_ts_utc", "source_tz_offset_minutes", "created_at_utc"], orders)
    write_csv(DATA_DIR / "order_lines.csv", ["order_line_id", "order_id", "sku", "quantity", "unit_price", "line_total"], order_lines)
    write_csv(DATA_DIR / "payments.csv", ["payment_id", "order_id", "payment_method", "amount", "payment_ts_utc", "created_at_utc"], payments)

    print(f"Wrote CSVs to: {DATA_DIR}")


if __name__ == "__main__":
    main()
