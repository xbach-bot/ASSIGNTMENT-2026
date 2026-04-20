import os
import time

import psycopg2
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "mobile-postgres"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "postgres"),
    "dbname": os.getenv("DB_NAME", "mobile_db"),
}


def get_connection():
    return psycopg2.connect(**DB_CONFIG)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"service": "mobile-service", "status": "ok"})


@app.route("/products", methods=["GET"])
def list_products():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, code, name, brand, price, stock_quantity FROM mobiles ORDER BY id"
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()

    products = [
        {
            "id": r[0],
            "code": r[1],
            "name": r[2],
            "brand": r[3],
            "price": float(r[4]),
            "stock_quantity": r[5],
            "type": "mobile",
        }
        for r in rows
    ]
    return jsonify(products)


@app.route("/products/search", methods=["GET"])
def search_products():
    q = request.args.get("q", "").strip()
    like = f"%{q}%"

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, code, name, brand, price, stock_quantity
        FROM mobiles
        WHERE LOWER(name) LIKE LOWER(%s) OR LOWER(brand) LIKE LOWER(%s)
        ORDER BY id
        """,
        (like, like),
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()

    products = [
        {
            "id": r[0],
            "code": r[1],
            "name": r[2],
            "brand": r[3],
            "price": float(r[4]),
            "stock_quantity": r[5],
            "type": "mobile",
        }
        for r in rows
    ]
    return jsonify(products)


if __name__ == "__main__":
    retries = 30
    while retries > 0:
        try:
            c = get_connection()
            c.close()
            break
        except psycopg2.Error:
            retries -= 1
            time.sleep(2)

    app.run(host="0.0.0.0", port=3004)
