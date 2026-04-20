import os

import requests
from flask import Flask, Response, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

SERVICE_URLS = {
    "staff": os.getenv("STAFF_SERVICE_URL", "http://staff-service:3001"),
    "customer": os.getenv("CUSTOMER_SERVICE_URL", "http://customer-service:3002"),
    "laptop": os.getenv("LAPTOP_SERVICE_URL", "http://laptop-service:3003"),
    "mobile": os.getenv("MOBILE_SERVICE_URL", "http://mobile-service:3004"),
    "behavior": os.getenv("BEHAVIOR_SERVICE_URL", "http://behavior-service:3005"),
}


def proxy(method, base_url, path):
    url = f"{base_url}{path}"
    payload = request.get_json(silent=True)
    resp = requests.request(
        method=method,
        url=url,
        params=request.args,
        json=payload,
        timeout=15,
    )

    excluded = {"content-encoding", "content-length", "transfer-encoding", "connection"}
    headers = [(k, v) for (k, v) in resp.headers.items() if k.lower() not in excluded]
    return Response(resp.content, resp.status_code, headers)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"service": "api-gateway", "status": "ok"})


@app.route("/staff/items", methods=["GET", "POST"])
def staff_items():
    return proxy(request.method, SERVICE_URLS["staff"], "/items")


@app.route("/staff/auth/login", methods=["POST"])
def staff_auth_login():
    return proxy(request.method, SERVICE_URLS["staff"], "/auth/login")


@app.route("/staff/items/<int:item_id>", methods=["PUT"])
def staff_update_item(item_id):
    return proxy(request.method, SERVICE_URLS["staff"], f"/items/{item_id}")


@app.route("/auth/register", methods=["POST"])
def auth_register():
    return proxy(request.method, SERVICE_URLS["customer"], "/auth/register")


@app.route("/auth/login", methods=["POST"])
def auth_login():
    return proxy(request.method, SERVICE_URLS["customer"], "/auth/login")


@app.route("/customer/search", methods=["GET"])
def customer_search():
    return proxy(request.method, SERVICE_URLS["customer"], "/products/search")


@app.route("/customer/carts/<int:user_id>", methods=["GET"])
def customer_get_cart(user_id):
    return proxy(request.method, SERVICE_URLS["customer"], f"/carts/{user_id}")


@app.route("/customer/carts/<int:user_id>/items", methods=["POST"])
def customer_add_cart_item(user_id):
    return proxy(request.method, SERVICE_URLS["customer"], f"/carts/{user_id}/items")


@app.route("/customer/orders/checkout", methods=["POST"])
def customer_checkout_order():
    return proxy(request.method, SERVICE_URLS["customer"], "/orders/checkout")


@app.route("/customer/orders/<int:user_id>", methods=["GET"])
def customer_get_orders(user_id):
    return proxy(request.method, SERVICE_URLS["customer"], f"/orders/{user_id}")


@app.route("/ai/behavior/analyze", methods=["POST"])
def ai_behavior_analyze():
    return proxy(request.method, SERVICE_URLS["behavior"], "/behavior/analyze")


@app.route("/ai/advisor/chat", methods=["POST"])
def ai_advisor_chat():
    return proxy(request.method, SERVICE_URLS["behavior"], "/advisor/chat")


@app.route("/ai/kb/search", methods=["GET"])
def ai_kb_search():
    return proxy(request.method, SERVICE_URLS["behavior"], "/kb/search")


@app.route("/catalog/laptops", methods=["GET"])
def catalog_laptops():
    return proxy(request.method, SERVICE_URLS["laptop"], "/products")


@app.route("/catalog/mobiles", methods=["GET"])
def catalog_mobiles():
    return proxy(request.method, SERVICE_URLS["mobile"], "/products")


@app.route("/catalog/search", methods=["GET"])
def catalog_search():
    query = request.args.get("q", "")
    laptop_resp = requests.get(
        f"{SERVICE_URLS['laptop']}/products/search", params={"q": query}, timeout=10
    )
    mobile_resp = requests.get(
        f"{SERVICE_URLS['mobile']}/products/search", params={"q": query}, timeout=10
    )
    laptops = laptop_resp.json() if laptop_resp.ok else []
    mobiles = mobile_resp.json() if mobile_resp.ok else []
    return jsonify({"laptops": laptops, "mobiles": mobiles})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
