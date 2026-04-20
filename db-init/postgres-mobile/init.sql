CREATE TABLE IF NOT EXISTS mobiles (
  id SERIAL PRIMARY KEY,
  code VARCHAR(50) UNIQUE NOT NULL,
  name VARCHAR(255) NOT NULL,
  brand VARCHAR(100) NOT NULL,
  price NUMERIC(12,2) NOT NULL,
  stock_quantity INT NOT NULL DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO mobiles (code, name, brand, price, stock_quantity)
VALUES
  ('MBL-001', 'iPhone 16', 'Apple', 25900000, 5),
  ('MBL-002', 'Galaxy S25', 'Samsung', 23900000, 9)
ON CONFLICT (code) DO UPDATE SET
  name = EXCLUDED.name,
  brand = EXCLUDED.brand,
  price = EXCLUDED.price,
  stock_quantity = EXCLUDED.stock_quantity;
