-- ERP-like source schema (intentionally not perfect; it mimics real systems)

CREATE TABLE IF NOT EXISTS customers (
  customer_id      BIGINT PRIMARY KEY,
  full_name        TEXT NOT NULL,
  email            TEXT,
  created_at_utc   TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
  order_id         BIGINT PRIMARY KEY,
  customer_id      BIGINT,
  order_status     TEXT NOT NULL,
  order_total      NUMERIC(12,2) NOT NULL,
  order_ts_utc     TIMESTAMPTZ NOT NULL,
  source_tz_offset_minutes INT NOT NULL,
  created_at_utc   TIMESTAMPTZ NOT NULL
  -- Note: We deliberately do NOT enforce FK here to mimic messy ERP integrations
);

CREATE TABLE IF NOT EXISTS order_lines (
  order_line_id    BIGINT PRIMARY KEY,
  order_id         BIGINT,
  sku              TEXT NOT NULL,
  quantity         INT NOT NULL,
  unit_price       NUMERIC(12,2) NOT NULL,
  line_total       NUMERIC(12,2) NOT NULL
);

CREATE TABLE IF NOT EXISTS payments (
  payment_id       BIGINT PRIMARY KEY,
  order_id         BIGINT,
  payment_method   TEXT NOT NULL,
  amount           NUMERIC(12,2) NOT NULL,
  payment_ts_utc   TIMESTAMPTZ NOT NULL,
  created_at_utc   TIMESTAMPTZ NOT NULL
);
