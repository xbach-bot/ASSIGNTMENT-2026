import os

import requests
from flask import Flask, flash, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.secret_key = os.getenv("UI_SECRET", "customer-ui-secret")

API_BASE = os.getenv("API_GATEWAY_URL", "http://api-gateway:8080")


def money(value):
    return f"{int(float(value)):,}".replace(",", ".") + " VND"


def get_user():
    return session.get("customer_user")


def require_user():
    if not get_user():
        return False
    return True


def api_get(path):
    resp = requests.get(f"{API_BASE}{path}", timeout=12)
    return resp.ok, resp.json()


def api_post(path, payload):
    resp = requests.post(f"{API_BASE}{path}", json=payload, timeout=12)
    return resp.ok, resp.json()


def api_post_safe(path, payload):
    try:
        return api_post(path, payload)
    except requests.RequestException:
        return False, {"error": "AI service tạm thời không khả dụng"}


@app.context_processor
def inject_helpers():
    return {"money": money, "current_user": get_user()}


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
        ok, data = api_post("/auth/login", payload)
        if not ok:
            flash(data.get("error", "Đăng nhập thất bại"), "error")
            return render_template("customer_login.html")

        session["customer_user"] = data
        flash("Đăng nhập thành công", "success")
        return redirect(url_for("dashboard"))

    return render_template("customer_login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if password != confirm:
            flash("Mật khẩu xác nhận không khớp", "error")
            return render_template("customer_register.html")

        ok, data = api_post("/auth/register", {"username": username, "password": password})
        if not ok:
            flash(data.get("error", "Đăng ký thất bại"), "error")
            return render_template("customer_register.html")

        flash("Đăng ký thành công, mời đăng nhập", "success")
        return redirect(url_for("login"))

    return render_template("customer_register.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Đã đăng xuất", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
def dashboard():
    if not require_user():
        return redirect(url_for("login"))

    user = get_user()
    q = request.args.get("q", "").strip()
    ok, data = api_get(f"/catalog/search?q={q}")
    products = []
    if ok:
        products = [*(data.get("laptops") or []), *(data.get("mobiles") or [])]

    ok, cart_data = api_get(f"/customer/carts/{user['id']}")
    cart_meta = cart_data.get("cart", {}) if ok else {}
    cart_total = cart_data.get("total", 0) if ok else 0

    return render_template(
        "customer_dashboard.html",
        products=products,
        q=q,
        cart_meta=cart_meta,
        cart_total=cart_total,
    )


@app.route("/detail/<product_type>/<int:product_id>")
def detail(product_type, product_id):
    if not require_user():
        return redirect(url_for("login"))

    path = "/catalog/mobiles" if product_type == "mobile" else "/catalog/laptops"
    ok, data = api_get(path)
    products = data if ok and isinstance(data, list) else []
    product = next((p for p in products if int(p.get("id", 0)) == product_id), None)

    if not product:
        flash("Không tìm thấy sản phẩm", "error")
        return redirect(url_for("dashboard"))

    return render_template("customer_detail.html", product=product)


@app.route("/cart/add", methods=["POST"])
def cart_add():
    if not require_user():
        return redirect(url_for("login"))

    user = get_user()
    payload = {
        "product_type": request.form.get("product_type"),
        "product_id": int(request.form.get("product_id", 0)),
        "product_name": request.form.get("product_name", "").strip(),
        "unit_price": float(request.form.get("unit_price", 0)),
        "quantity": int(request.form.get("quantity", 1)),
    }

    ok, data = api_post(f"/customer/carts/{user['id']}/items", payload)
    if not ok:
        flash(data.get("error", "Không thể thêm vào giỏ hàng"), "error")
    else:
        flash("Đã thêm vào giỏ hàng", "success")

    go = request.form.get("go", "dashboard")
    if go == "cart":
        return redirect(url_for("cart"))
    return redirect(request.form.get("next_url") or url_for("dashboard"))


@app.route("/cart")
def cart():
    if not require_user():
        return redirect(url_for("login"))

    user = get_user()
    ok, data = api_get(f"/customer/carts/{user['id']}")
    if not ok:
        flash("Không tải được giỏ hàng", "error")
        return render_template("customer_cart.html", cart={"id": "?", "status": "?"}, items=[], total=0)

    return render_template("customer_cart.html", cart=data.get("cart", {}), items=data.get("items", []), total=data.get("total", 0))


@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    if not require_user():
        return redirect(url_for("login"))

    user = get_user()

    ok, cart_data = api_get(f"/customer/carts/{user['id']}")
    if not ok:
        flash("Không tải được giỏ hàng", "error")
        return redirect(url_for("cart"))

    if request.method == "POST":
        payload = {
            "user_id": user["id"],
            "full_name": request.form.get("full_name", "").strip(),
            "phone": request.form.get("phone", "").strip(),
            "address": request.form.get("address", "").strip(),
            "payment_method": request.form.get("payment_method", ""),
            "note": request.form.get("note", "").strip(),
        }
        ok_post, data = api_post("/customer/orders/checkout", payload)
        if not ok_post:
            flash(data.get("error", "Không thể đặt hàng"), "error")
            return render_template("customer_checkout.html", cart_data=cart_data)

        session["last_order"] = data
        return redirect(url_for("success"))

    return render_template("customer_checkout.html", cart_data=cart_data)


@app.route("/success")
def success():
    if not require_user():
        return redirect(url_for("login"))

    order = session.get("last_order")
    if not order:
        return redirect(url_for("dashboard"))

    return render_template("customer_success.html", order=order)


@app.route("/orders")
def orders():
    if not require_user():
        return redirect(url_for("login"))

    user = get_user()
    ok, data = api_get(f"/customer/orders/{user['id']}")
    orders_data = data if ok and isinstance(data, list) else []
    return render_template("customer_orders.html", orders=orders_data)


@app.route("/advisor", methods=["GET", "POST"])
def advisor():
    if not require_user():
        return redirect(url_for("login"))

    result = None
    question = ""
    if request.method == "POST":
        question = request.form.get("question", "").strip()
        if not question:
            flash("Vui lòng nhập nội dung cần tư vấn", "error")
        else:
            payload = {"user_id": get_user()["id"], "question": question}
            ok, data = api_post_safe("/ai/advisor/chat", payload)
            if not ok:
                flash(data.get("error", "Không thể tư vấn lúc này"), "error")
            else:
                result = data

    return render_template("customer_advisor.html", result=result, question=question)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
