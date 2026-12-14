CREATE TABLE IF NOT EXISTS users (
  id UUID NOT NULL,
  email VARCHAR(255) NOT NULL UNIQUE,
  full_name VARCHAR(255) NOT NULL,
  tier VARCHAR(255) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS product_catalog (
  id UUID NOT NULL,
  sku VARCHAR(255) NOT NULL UNIQUE,
  title VARCHAR(255) NOT NULL,
  attributes JSONB NOT NULL,
  price NUMERIC(12, 2) NOT NULL,
  PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS orders (
  id UUID NOT NULL,
  user_id UUID NOT NULL REFERENCES users(id),
  status VARCHAR(255) NOT NULL,
  total_amount NUMERIC(12, 2) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS order_items (
  id UUID NOT NULL,
  order_id UUID NOT NULL REFERENCES orders(id),
  product_id UUID NOT NULL REFERENCES product_catalog(id),
  quantity INTEGER NOT NULL,
  unit_price NUMERIC(12, 2) NOT NULL,
  PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS order_events (
  id BIGINT NOT NULL,
  order_id UUID NOT NULL REFERENCES orders(id),
  event_type VARCHAR(255) NOT NULL,
  metadata JSONB,
  created_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (id)
);

-- Auto-Generated Seed Data
