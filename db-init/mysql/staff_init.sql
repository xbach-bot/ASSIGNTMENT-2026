CREATE TABLE IF NOT EXISTS inventory_items (
  id INT AUTO_INCREMENT PRIMARY KEY,
  item_type VARCHAR(20) NOT NULL,
  item_code VARCHAR(50) NOT NULL UNIQUE,
  name VARCHAR(255) NOT NULL,
  quantity INT NOT NULL DEFAULT 0,
  price DECIMAL(12,2) NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS staff_users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(100) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  display_name VARCHAR(120) NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO inventory_items (item_type, item_code, name, quantity, price)
VALUES
  ('laptop', 'LTP-001', 'MacBook Air M3', 7, 28900000),
  ('mobile', 'MBL-001', 'Galaxy S25', 6, 23900000)
ON DUPLICATE KEY UPDATE
  name = VALUES(name),
  quantity = VALUES(quantity),
  price = VALUES(price);

INSERT INTO staff_users (username, password_hash, display_name)
VALUES ('staff01', SHA2('staff123', 256), 'Nhân viên kho 01')
ON DUPLICATE KEY UPDATE
  password_hash = VALUES(password_hash),
  display_name = VALUES(display_name);
