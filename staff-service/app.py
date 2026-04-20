import os
import time
import hashlib
from decimal import Decimal

import mysql.connector
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "staff-mysql"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", "root"),
    "database": os.getenv("DB_NAME", "staff_db"),
}


def get_connection():
    return mysql.connector.connect(**DB_CONFIG)


def to_number(value):
    if isinstance(value, Decimal):
        return float(value)
    return value


def hash_password(raw_password):
    return hashlib.sha256(raw_password.encode("utf-8")).hexdigest()


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"service": "staff-service", "status": "ok"})


@app.route("/auth/login", methods=["POST"])
def staff_login():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT id, username, password_hash, display_name FROM staff_users WHERE username = %s",
        (username,),
    )
    staff = cursor.fetchone()
    cursor.close()
    conn.close()

    if not staff or staff["password_hash"] != hash_password(password):
        return jsonify({"error": "Sai tài khoản hoặc mật khẩu"}), 401

    return jsonify(
        {
            "id": staff["id"],
            "username": staff["username"],
            "display_name": staff["display_name"],
            "token": f"staff-token-{staff['id']}",
        }
    )


@app.route("/items", methods=["GET"])
def list_items():
    item_type = request.args.get("type")
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    if item_type:
        cursor.execute(
            "SELECT id, item_type, item_code, name, quantity, price FROM inventory_items WHERE item_type = %s ORDER BY id DESC",
            (item_type,),
        )
    else:
        cursor.execute(
            "SELECT id, item_type, item_code, name, quantity, price FROM inventory_items ORDER BY id DESC"
        )

    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    for row in rows:
        row["price"] = to_number(row["price"])

    return jsonify(rows)


@app.route("/items", methods=["POST"])
def create_item():
    data = request.get_json(silent=True) or {}
    required_fields = ["item_type", "item_code", "name", "quantity", "price"]

    missing = [f for f in required_fields if f not in data]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """
        INSERT INTO inventory_items (item_type, item_code, name, quantity, price)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (
            data["item_type"],
            data["item_code"],
            data["name"],
            int(data["quantity"]),
            float(data["price"]),
        ),
    )
    conn.commit()
    item_id = cursor.lastrowid

    cursor.execute(
        "SELECT id, item_type, item_code, name, quantity, price FROM inventory_items WHERE id = %s",
        (item_id,),
    )
    created = cursor.fetchone()

    cursor.close()
    conn.close()

    created["price"] = to_number(created["price"])
    return jsonify(created), 201


@app.route("/items/<int:item_id>", methods=["PUT"])
def update_item(item_id):
    data = request.get_json(silent=True) or {}

    allowed_fields = {
        "name": "name",
        "quantity": "quantity",
        "price": "price",
    }
    updates = []
    values = []

    for key, column in allowed_fields.items():
        if key in data:
            updates.append(f"{column} = %s")
            if key == "quantity":
                values.append(int(data[key]))
            elif key == "price":
                values.append(float(data[key]))
            else:
                values.append(data[key])

    if not updates:
        return jsonify({"error": "No updatable fields provided"}), 400

    values.append(item_id)

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        f"UPDATE inventory_items SET {', '.join(updates)} WHERE id = %s",
        tuple(values),
    )
    conn.commit()

    if cursor.rowcount == 0:
        cursor.close()
        conn.close()
        return jsonify({"error": "Item not found"}), 404

    cursor.execute(
        "SELECT id, item_type, item_code, name, quantity, price FROM inventory_items WHERE id = %s",
        (item_id,),
    )
    updated = cursor.fetchone()

    cursor.close()
    conn.close()

    updated["price"] = to_number(updated["price"])
    return jsonify(updated)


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

    app.run(host="0.0.0.0", port=3001)
