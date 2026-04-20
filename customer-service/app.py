import hashlib
import os
import time
from datetime import datetime, timezone

import mysql.connector
import requests
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "customer-mysql"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", "root"),
    "database": os.getenv("DB_NAME", "customer_db"),
}

LAPTOP_SERVICE_URL = os.getenv("LAPTOP_SERVICE_URL", "http://laptop-service:3003")
MOBILE_SERVICE_URL = os.getenv("MOBILE_SERVICE_URL", "http://mobile-service:3004")


def get_connection():
    return mysql.connector.connect(**DB_CONFIG)


def hash_password(raw_password):
    return hashlib.sha256(raw_password.encode("utf-8")).hexdigest()


def get_active_cart(cursor, user_id):
    cursor.execute(
        "SELECT id, user_id, status FROM carts WHERE user_id = %s AND status = 'active'",
        (user_id,),
    )
    cart = cursor.fetchone()

    if cart:
        return cart

    cursor.execute(
        "INSERT INTO carts (user_id, status) VALUES (%s, 'active')",
        (user_id,),
    )
    return {
        "id": cursor.lastrowid,
        "user_id": user_id,
        "status": "active",
    }


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"service": "customer-service", "status": "ok"})


@app.route("/analytics/user/<int:user_id>/features", methods=["GET"])
def analytics_features(user_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT COUNT(*) AS c FROM orders WHERE user_id = %s", (user_id,))
    order_count = int(cursor.fetchone()["c"])

    cursor.execute(
        "SELECT COALESCE(AVG(total_amount), 0) AS avg_total FROM orders WHERE user_id = %s",
        (user_id,),
    )
    avg_order_value = float(cursor.fetchone()["avg_total"])

    cursor.execute(
        """
        SELECT COALESCE(SUM(ci.quantity), 0) AS cart_items
        FROM carts c
        LEFT JOIN cart_items ci ON c.id = ci.cart_id
        WHERE c.user_id = %s AND c.status = 'active'
        """,
        (user_id,),
    )
    cart_items = int(cursor.fetchone()["cart_items"])

    cursor.execute(
        """
        SELECT
          COALESCE(SUM(CASE WHEN product_type = 'laptop' THEN quantity ELSE 0 END), 0) AS laptop_qty,
          COALESCE(SUM(CASE WHEN product_type = 'mobile' THEN quantity ELSE 0 END), 0) AS mobile_qty
        FROM order_items oi
        JOIN orders o ON o.id = oi.order_id
        WHERE o.user_id = %s
        """,
        (user_id,),
    )
    ratio_row = cursor.fetchone()
    laptop_qty = float(ratio_row["laptop_qty"])
    mobile_qty = float(ratio_row["mobile_qty"])
    total_qty = laptop_qty + mobile_qty

    if total_qty == 0:
        laptop_ratio = 0.5
        mobile_ratio = 0.5
    else:
        laptop_ratio = laptop_qty / total_qty
        mobile_ratio = mobile_qty / total_qty

    cursor.execute(
        "SELECT created_at FROM orders WHERE user_id = %s ORDER BY created_at DESC LIMIT 1",
        (user_id,),
    )
    latest = cursor.fetchone()
    if latest and latest.get("created_at"):
        last_time = latest["created_at"]
        if last_time.tzinfo is None:
            last_time = last_time.replace(tzinfo=timezone.utc)
        recency_days = max((datetime.now(timezone.utc) - last_time).days, 0)
    else:
        recency_days = 30

    cursor.execute(
        "SELECT COALESCE(AVG(CASE WHEN payment_method LIKE '%COD%' THEN 1 ELSE 0 END), 0) AS cod_ratio FROM orders WHERE user_id = %s",
        (user_id,),
    )
    cod_ratio = float(cursor.fetchone()["cod_ratio"])

    # Search depth is not logged yet, use cart/order interaction proxy.
    search_depth = min((cart_items + order_count) / 10.0, 1.0)

    cursor.close()
    conn.close()

    features = [
        float(order_count),
        float(avg_order_value / 1_000_000.0),
        float(cart_items),
        float(laptop_ratio),
        float(mobile_ratio),
        float(recency_days),
        float(cod_ratio),
        float(search_depth),
    ]

    return jsonify(
        {
            "user_id": user_id,
            "features": features,
            "feature_names": [
                "order_count",
                "avg_order_value_million",
                "cart_items",
                "laptop_ratio",
                "mobile_ratio",
                "recency_days",
                "cod_ratio",
                "search_depth",
            ],
        }
    )


@app.route("/auth/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")

    if len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters"}), 400

    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT id FROM users WHERE username = %s", (username,))
    if cursor.fetchone():
        cursor.close()
        conn.close()
        return jsonify({"error": "Username already exists"}), 409

    cursor.execute(
        "INSERT INTO users (username, password_hash) VALUES (%s, %s)",
        (username, hash_password(password)),
    )
    conn.commit()
    user_id = cursor.lastrowid

    cursor.execute(
        "INSERT INTO carts (user_id, status) VALUES (%s, 'active')",
        (user_id,),
    )
    conn.commit()

    cursor.close()
    conn.close()

    return jsonify({"id": user_id, "username": username}), 201


@app.route("/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT id, username, password_hash FROM users WHERE username = %s",
        (username,),
    )
    user = cursor.fetchone()
    cursor.close()
    conn.close()

    if not user or user["password_hash"] != hash_password(password):
        return jsonify({"error": "Invalid credentials"}), 401

    return jsonify(
        {
            "id": user["id"],
            "username": user["username"],
            "token": f"demo-token-{user['id']}",
        }
    )


@app.route("/products/search", methods=["GET"])
def search_products():
    query = request.args.get("q", "").strip()

    laptop_resp = requests.get(
        f"{LAPTOP_SERVICE_URL}/products/search", params={"q": query}, timeout=10
    )
    mobile_resp = requests.get(
        f"{MOBILE_SERVICE_URL}/products/search", params={"q": query}, timeout=10
    )

    laptop_data = laptop_resp.json() if laptop_resp.ok else []
    mobile_data = mobile_resp.json() if mobile_resp.ok else []

    return jsonify({"laptops": laptop_data, "mobiles": mobile_data})


@app.route("/carts/<int:user_id>", methods=["GET"])
def get_cart(user_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cart = get_active_cart(cursor, user_id)
    conn.commit()

    cursor.execute(
        """
        SELECT id, product_type, product_id, product_name, unit_price, quantity
        FROM cart_items
        WHERE cart_id = %s
        ORDER BY id DESC
        """,
        (cart["id"],),
    )
    items = cursor.fetchall()

    cursor.close()
    conn.close()

    total = sum(float(i["unit_price"]) * int(i["quantity"]) for i in items)

    return jsonify({
        "cart": cart,
        "items": items,
        "total": total,
    })


@app.route("/carts/<int:user_id>/items", methods=["POST"])
def add_to_cart(user_id):
    data = request.get_json(silent=True) or {}
    required = ["product_type", "product_id", "product_name", "unit_price", "quantity"]
    missing = [f for f in required if f not in data]

    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cart = get_active_cart(cursor, user_id)
    conn.commit()
    cart_id = cart["id"]

    cursor.execute(
        """
        INSERT INTO cart_items (cart_id, product_type, product_id, product_name, unit_price, quantity)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            cart_id,
            data["product_type"],
            int(data["product_id"]),
            data["product_name"],
            float(data["unit_price"]),
            int(data["quantity"]),
        ),
    )
    conn.commit()

    new_id = cursor.lastrowid
    cursor.execute(
        """
        SELECT id, product_type, product_id, product_name, unit_price, quantity
        FROM cart_items
        WHERE id = %s
        """,
        (new_id,),
    )
    item = cursor.fetchone()

    cursor.close()
    conn.close()

    return jsonify(item), 201


@app.route("/orders/checkout", methods=["POST"])
def checkout_order():
    data = request.get_json(silent=True) or {}
    required = ["user_id", "full_name", "phone", "address", "payment_method"]
    missing = [f for f in required if not str(data.get(f, "")).strip()]

    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    user_id = int(data["user_id"])
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cart = get_active_cart(cursor, user_id)
    conn.commit()

    cursor.execute(
        """
        SELECT id, product_type, product_id, product_name, unit_price, quantity
        FROM cart_items
        WHERE cart_id = %s
        ORDER BY id ASC
        """,
        (cart["id"],),
    )
    items = cursor.fetchall()

    if not items:
        cursor.close()
        conn.close()
        return jsonify({"error": "Cart is empty"}), 400

    total_amount = sum(float(i["unit_price"]) * int(i["quantity"]) for i in items)

    cursor.execute(
        """
        INSERT INTO orders (user_id, cart_id, full_name, phone, address, payment_method, note, total_amount, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'created')
        """,
        (
            user_id,
            cart["id"],
            data["full_name"].strip(),
            data["phone"].strip(),
            data["address"].strip(),
            data["payment_method"].strip(),
            str(data.get("note", "")).strip(),
            total_amount,
        ),
    )
    order_id = cursor.lastrowid
    order_code = f"ORD{order_id:06d}"

    cursor.execute("UPDATE orders SET order_code = %s WHERE id = %s", (order_code, order_id))

    for item in items:
        cursor.execute(
            """
            INSERT INTO order_items (order_id, product_type, product_id, product_name, unit_price, quantity, line_total)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                order_id,
                item["product_type"],
                int(item["product_id"]),
                item["product_name"],
                float(item["unit_price"]),
                int(item["quantity"]),
                float(item["unit_price"]) * int(item["quantity"]),
            ),
        )

    cursor.execute("DELETE FROM cart_items WHERE cart_id = %s", (cart["id"],))
    conn.commit()

    cursor.close()
    conn.close()

    return jsonify(
        {
            "order_id": order_id,
            "order_code": order_code,
            "total_amount": total_amount,
            "items_count": len(items),
        }
    ), 201


@app.route("/orders/<int:user_id>", methods=["GET"])
def list_orders(user_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT id, order_code, total_amount, status, created_at
        FROM orders
        WHERE user_id = %s
        ORDER BY id DESC
        """,
        (user_id,),
    )
    rows = cursor.fetchall()

    cursor.close()
    conn.close()
    return jsonify(rows)


if __name__ == "__main__":
    retries = 30
    while retries > 0:
        try:
            c = get_connection()
            c.close()
            break
        except mysql.connector.Error:
            retries -= 1
            time.sleep(2)

    app.run(host="0.0.0.0", port=3002)
