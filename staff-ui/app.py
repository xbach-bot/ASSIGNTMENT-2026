import os

import requests
from flask import Flask, flash, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.secret_key = os.getenv("UI_SECRET", "staff-ui-secret")

API_BASE = os.getenv("API_GATEWAY_URL", "http://api-gateway:8080")


def money(value):
    return f"{int(float(value)):,}".replace(",", ".") + " VND"


def require_staff():
    if not session.get("staff_user"):
        return False
    return True


@app.route("/")
def root():
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        payload = {
            "username": request.form.get("username", "").strip(),
            "password": request.form.get("password", ""),
        }
        resp = requests.post(f"{API_BASE}/staff/auth/login", json=payload, timeout=10)
        data = resp.json()
        if not resp.ok:
            flash(data.get("error", "Đăng nhập thất bại"), "error")
            return render_template("staff_login.html")

        session["staff_user"] = data
        return redirect(url_for("dashboard"))

    return render_template("staff_login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
def dashboard():
    if not require_staff():
        return redirect(url_for("login"))

    resp = requests.get(f"{API_BASE}/staff/items", timeout=10)
    items = resp.json() if resp.ok else []

    total_qty = sum(int(i.get("quantity", 0)) for i in items)
    total_value = sum(float(i.get("quantity", 0)) * float(i.get("price", 0)) for i in items)

    for item in items:
        item["price_text"] = money(item["price"])
        subtotal = float(item["quantity"]) * float(item["price"])
        item["subtotal_text"] = money(subtotal)

    return render_template(
        "staff_dashboard.html",
        items=items,
        metric_items=len(items),
        metric_qty=total_qty,
        metric_value=money(total_value),
        staff_user=session.get("staff_user"),
    )


@app.route("/items/create", methods=["POST"])
def create_item():
    if not require_staff():
        return redirect(url_for("login"))

    payload = {
        "item_type": request.form.get("item_type"),
        "item_code": request.form.get("item_code", "").strip(),
        "name": request.form.get("name", "").strip(),
        "quantity": int(request.form.get("quantity", 0)),
        "price": float(request.form.get("price", 0)),
    }
    resp = requests.post(f"{API_BASE}/staff/items", json=payload, timeout=10)
    data = resp.json()
    if not resp.ok:
        flash(data.get("error", "Không thể thêm sản phẩm"), "error")
    else:
        flash("Đã thêm sản phẩm vào kho", "success")
    return redirect(url_for("dashboard"))


@app.route("/items/update", methods=["POST"])
def update_item():
    if not require_staff():
        return redirect(url_for("login"))

    item_id = int(request.form.get("id", 0))
    payload = {}

    name = request.form.get("name", "").strip()
    quantity = request.form.get("quantity", "").strip()
    price = request.form.get("price", "").strip()

    if name:
        payload["name"] = name
    if quantity:
        payload["quantity"] = int(quantity)
    if price:
        payload["price"] = float(price)

    if not payload:
        flash("Vui lòng nhập ít nhất một trường để cập nhật", "error")
        return redirect(url_for("dashboard"))

    resp = requests.put(f"{API_BASE}/staff/items/{item_id}", json=payload, timeout=10)
    data = resp.json()
    if not resp.ok:
        flash(data.get("error", "Không thể cập nhật"), "error")
    else:
        flash("Cập nhật sản phẩm thành công", "success")

    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
