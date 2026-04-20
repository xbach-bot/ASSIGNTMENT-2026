import os
import re
import time

import requests
from flask import Flask, jsonify, request
from flask_cors import CORS

from model_behavior import DeepBehaviorModel, normalize_features
from rag_engine import KnowledgeBase

app = Flask(__name__)
CORS(app)

CUSTOMER_SERVICE_URL = os.getenv("CUSTOMER_SERVICE_URL", "http://customer-service:3002")
LAPTOP_SERVICE_URL = os.getenv("LAPTOP_SERVICE_URL", "http://laptop-service:3003")
MOBILE_SERVICE_URL = os.getenv("MOBILE_SERVICE_URL", "http://mobile-service:3004")

MODEL = DeepBehaviorModel()
MODEL.fit_if_needed()
KB = KnowledgeBase("kb")
KB.load()

VI_STOPWORDS = {
    "toi",
    "mình",
    "minh",
    "cần",
    "can",
    "muốn",
    "muon",
    "mua",
    "cho",
    "và",
    "va",
    "là",
    "la",
    "với",
    "voi",
    "để",
    "de",
    "khoảng",
    "khoang",
    "tầm",
    "tam",
    "giá",
    "gia",
    "ngân",
    "sách",
    "ngan",
    "sach",
}


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"service": "behavior-service", "status": "ok"})


def resolve_features(payload):
    if payload.get("features"):
        return payload["features"]

    user_id = payload.get("user_id")
    if not user_id:
        return None

    resp = requests.get(f"{CUSTOMER_SERVICE_URL}/analytics/user/{int(user_id)}/features", timeout=12)
    if not resp.ok:
        return None
    data = resp.json()
    return data.get("features")


def detect_budget_vnd(text):
    q = (text or "").lower()
    match = re.search(r"(\d+[\.,]?\d*)\s*(triệu|trieu|tr)\b", q)
    if match:
        amount = float(match.group(1).replace(",", "."))
        return amount * 1_000_000

    match = re.search(r"(\d{1,3})\s*(k|nghìn|nghin)\b", q)
    if match:
        amount = float(match.group(1).replace(",", "."))
        return amount * 1_000

    return None


def extract_keywords(text):
    q = (text or "").lower()
    words = re.findall(r"[a-zA-Z0-9À-ỹà-ỹ]+", q)
    keys = [w for w in words if len(w) >= 2 and w not in VI_STOPWORDS]
    return list(dict.fromkeys(keys))


def fetch_catalog_candidates(query_text):
    laptops_search = requests.get(
        f"{LAPTOP_SERVICE_URL}/products/search", params={"q": query_text}, timeout=12
    )
    mobiles_search = requests.get(
        f"{MOBILE_SERVICE_URL}/products/search", params={"q": query_text}, timeout=12
    )
    laptops_all = requests.get(f"{LAPTOP_SERVICE_URL}/products", timeout=12)
    mobiles_all = requests.get(f"{MOBILE_SERVICE_URL}/products", timeout=12)

    lps = laptops_search.json() if laptops_search.ok else []
    mbs = mobiles_search.json() if mobiles_search.ok else []
    lps_all = laptops_all.json() if laptops_all.ok else []
    mbs_all = mobiles_all.json() if mobiles_all.ok else []

    merged = {}
    for p in lps + mbs + lps_all + mbs_all:
        key = f"{p.get('type','x')}-{p.get('id','0')}"
        merged[key] = p

    return list(merged.values())


def score_product(product, keywords, budget_vnd, segment, question_text):
    name = str(product.get("name", "")).lower()
    brand = str(product.get("brand", "")).lower()
    p_type = str(product.get("type", "")).lower()
    price = float(product.get("price", 0) or 0)

    score = 0.0
    for kw in keywords:
        if kw in name:
            score += 2.5
        if kw in brand:
            score += 1.5

    q = (question_text or "").lower()
    if "laptop" in q and p_type == "laptop":
        score += 3.0
    if ("mobile" in q or "điện thoại" in q or "dien thoai" in q) and p_type == "mobile":
        score += 3.0
    if ("game" in q or "gaming" in q) and p_type == "laptop":
        score += 1.5

    if budget_vnd and price > 0:
        if price <= budget_vnd:
            score += 4.0 * (1.0 - abs(budget_vnd - price) / max(budget_vnd, 1.0))
        else:
            score -= min((price - budget_vnd) / budget_vnd, 1.5) * 2.0

    if segment == "premium":
        score += min(price / 40_000_000.0, 2.0)
    elif segment == "budget":
        score += max(1.5 - (price / 30_000_000.0), -1.0)
    elif segment == "loyal":
        score += 0.4 if brand in {"apple", "samsung", "lenovo"} else 0.0

    stock = float(product.get("stock_quantity", 0) or 0)
    if stock <= 0:
        score -= 2.0

    return score


def recommend_products(segment, query_text=""):
    all_items = fetch_catalog_candidates(query_text)
    if not all_items:
        return []

    keywords = extract_keywords(query_text)
    budget_vnd = detect_budget_vnd(query_text)

    ranked = sorted(
        all_items,
        key=lambda p: score_product(p, keywords, budget_vnd, segment, query_text),
        reverse=True,
    )
    return ranked[:3]


def clean_kb_text(raw):
    txt = raw.replace("#", " ").replace("-", " ").replace("*", " ")
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def summarize_kb(kb_results):
    snippets = []
    for item in kb_results:
        cleaned = clean_kb_text(item.get("content", ""))
        if cleaned:
            snippets.append(cleaned[:180])
    return snippets[:3]


def build_answer(question, segment, confidence, kb_results, recommendations):
    segment_label = {
        "premium": "Cao cấp",
        "budget": "Tiết kiệm",
        "loyal": "Trung thành",
        "explorer": "Khám phá",
    }.get(segment, "Khám phá")

    if segment == "premium":
        tone = "Bạn phù hợp nhóm ưu tiên trải nghiệm cao cấp và hiệu năng mạnh."
        strategy = "Nên ưu tiên mẫu cấu hình cao, màn hình tốt và bảo hành mở rộng."
    elif segment == "budget":
        tone = "Bạn có xu hướng tối ưu chi phí và cần giá trị trên giá tiền tốt."
        strategy = "Nên tập trung mẫu tầm trung, cân bằng hiệu năng và giá bán."
    elif segment == "loyal":
        tone = "Bạn có hành vi mua sắm ổn định, phù hợp tư vấn theo trải nghiệm lâu dài."
        strategy = "Nên ưu tiên thương hiệu quen thuộc và dịch vụ hậu mãi."
    else:
        tone = "Bạn đang ở nhóm khám phá, cần tư vấn theo đúng nhu cầu thực tế hiện tại."
        strategy = "Nên xác định rõ mục đích chính và ngân sách để chọn nhanh hơn."

    kb_points = summarize_kb(kb_results)
    kb_lines = "\n".join([f"- {p}" for p in kb_points]) if kb_points else "- Chưa có dữ liệu KB phù hợp."

    rec_lines = []
    for p in recommendations:
        rec_lines.append(
            f"- {p.get('name')} ({p.get('brand')}) - {int(float(p.get('price', 0))):,} VND"
        )
    rec_text = "\n".join(rec_lines) if rec_lines else "- Chưa có sản phẩm phù hợp với truy vấn hiện tại."

    answer = f"""
Nhận định nhanh:
- Phân khúc hành vi: {segment_label} (độ tin cậy {confidence:.2f}).
- {tone}

Định hướng tư vấn:
- {strategy}

Kiến thức hệ thống RAG đã tham chiếu:
{kb_lines}

Gợi ý sản phẩm phù hợp:
{rec_text}

Bạn có muốn mình chốt luôn 1 phương án tối ưu theo mức ngân sách cụ thể không?
""".strip()
    return answer


@app.route("/behavior/analyze", methods=["POST"])
def analyze_behavior():
    payload = request.get_json(silent=True) or {}
    features = resolve_features(payload)
    if not features or len(features) != 8:
        return jsonify({"error": "Không đủ dữ liệu hành vi để phân tích"}), 400

    norm = normalize_features(features)
    pred = MODEL.predict(norm)

    return jsonify(
        {
            "segment": pred["segment"],
            "confidence": pred["confidence"],
            "distribution": pred["distribution"],
            "features": features,
            "features_normalized": norm,
        }
    )


@app.route("/kb/search", methods=["GET"])
def kb_search():
    q = request.args.get("q", "")
    top_k = int(request.args.get("top_k", "3"))
    return jsonify(KB.retrieve(q, top_k=top_k))


@app.route("/advisor/chat", methods=["POST"])
def advisor_chat():
    payload = request.get_json(silent=True) or {}
    question = payload.get("question", "").strip()
    if not question:
        return jsonify({"error": "Thiếu câu hỏi tư vấn"}), 400

    features = resolve_features(payload)
    if not features or len(features) != 8:
        features = [0, 10, 1, 0.5, 0.5, 20, 0.7, 0.5]

    pred = MODEL.predict(normalize_features(features))
    kb_results = KB.retrieve(question, top_k=3)
    recommendations = recommend_products(pred["segment"], query_text=question)
    answer = build_answer(
        question,
        pred["segment"],
        pred["confidence"],
        kb_results,
        recommendations,
    )

    return jsonify(
        {
            "answer": answer,
            "segment": pred["segment"],
            "confidence": pred["confidence"],
            "kb_sources": [k["source"] for k in kb_results],
            "recommendations": recommendations,
        }
    )


if __name__ == "__main__":
    # Give dependent services a short warm-up window.
    time.sleep(2)
    app.run(host="0.0.0.0", port=3005)
