CREATE TABLE IF NOT EXISTS laptops (
  id SERIAL PRIMARY KEY,
  code VARCHAR(50) UNIQUE NOT NULL,
  name VARCHAR(255) NOT NULL,
  brand VARCHAR(100) NOT NULL,
  price NUMERIC(12,2) NOT NULL,
  stock_quantity INT NOT NULL DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO laptops (code, name, brand, price, stock_quantity)
VALUES
  ('LTP-001', 'MacBook Air M3', 'Apple', 28900000, 7),
  ('LTP-002', 'ThinkPad X1 Carbon', 'Lenovo', 32000000, 6)
ON CONFLICT (code) DO UPDATE SET
  name = EXCLUDED.name,
  brand = EXCLUDED.brand,
  price = EXCLUDED.price,
  stock_quantity = EXCLUDED.stock_quantity;
