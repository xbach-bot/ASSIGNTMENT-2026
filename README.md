# Kiem tra 1 - Microservices + Docker

Project gom 4 service backend, 1 API Gateway va 2 giao dien rieng cho Staff/Customer.
Toan bo backend va UI hien tai deu chay bang Python (Flask).

## Mo rong AI: Phan tich hanh vi va tu van dich vu

Project da duoc tich hop them `behavior-service` de phuc vu:

- `model_behavior` (deep learning): MLP 3 tang (numpy) du doan phan khuc hanh vi.
- Knowledge Base (KB): tai lieu tu van trong `behavior-service/kb/*.md`.
- RAG chat tu van: truy xuat KB bang TF-IDF + tong hop cau tra loi + goi y san pham.
- Tich hop vao e-commerce thong qua API Gateway va giao dien Customer.

## 1) Kien truc

- `staff-service` (MySQL): nhap item, cap nhat item ton kho.
- `customer-service` (MySQL): dang ky/dang nhap, tao gio hang, tim san pham.
- `laptop-service` (PostgreSQL): cung cap du lieu laptop.
- `mobile-service` (PostgreSQL): cung cap du lieu mobile.
- `api-gateway`: route tong hop de frontend goi thong nhat.
- `staff-ui` (Flask): giao dien quan ly kho.
- `customer-ui` (Flask): bo man hinh day du (login/register/dashboard/detail/cart/checkout/success/orders).
- `behavior-service` (Flask + deep learning + RAG): phan tich hanh vi va chat tu van.

## 2) Yeu cau

- Docker + Docker Compose

## 3) Chay project

Chay tai thu muc goc:

```bash
docker compose up --build -d
```

Tat toan bo:

```bash
docker compose down
```

## 4) URL truy cap

- Staff UI: http://localhost:8081
- Customer UI: http://localhost:8082
- API Gateway: http://localhost:8080/health

Route UI chinh:

- Staff login: http://localhost:8081/login
- Customer login: http://localhost:8082/login

Trang goc se tu dong dieu huong:

- Staff login: http://localhost:8081/login.html
- Customer login: http://localhost:8082/login.html

## 5) API chinh

### Staff

- `GET /staff/items`
- `POST /staff/items`
- `PUT /staff/items/{id}`

### Customer

- `POST /auth/register`
- `POST /auth/login`
- `GET /customer/search?q=...`
- `GET /customer/carts/{user_id}`
- `POST /customer/carts/{user_id}/items`
- `POST /customer/orders/checkout`
- `GET /customer/orders/{user_id}`

### Catalog

- `GET /catalog/laptops`
- `GET /catalog/mobiles`
- `GET /catalog/search?q=...`

### AI Behavior & RAG Advisor

- `POST /ai/behavior/analyze`
- `POST /ai/advisor/chat`
- `GET /ai/kb/search?q=...`

Vi du payload phan tich hanh vi:

```json
{
	"user_id": 1
}
```

Vi du payload chat tu van RAG:

```json
{
	"user_id": 1,
	"question": "Toi can laptop cho cong viec va pin tot, ngan sach 25 trieu"
}
```

## 6) Du lieu mau

Du lieu duoc seed tu:

- `db-init/mysql/staff_init.sql`
- `db-init/mysql/customer_init.sql`
- `db-init/postgres-laptop/init.sql`
- `db-init/postgres-mobile/init.sql`

## 7) Kiem tra nhanh

1. Mo Staff UI, dang nhap bat ky, thu them/cap nhat item.
2. Mo Customer UI, dang ky tai khoan moi, dang nhap.
3. Tim san pham theo ten/brand, them vao gio hang.
4. Mo Gio hang va chon "Dat hang ngay".
5. Dien thong tin thanh toan va xac nhan don.
6. Kiem tra man thanh cong va lich su don hang.

## 8) Tai khoan dang nhap

- Staff UI (tach rieng):
	- username: `staff01`
	- password: `staff123`
- Customer UI:
	- Tu dang ky tai trang register.

## 9) Ghi chu UI

- Dashboard customer da bo sung nut "Xem chi tiet" mo trang chi tiet san pham.
- Co the them vao gio hang ngay trong trang chi tiet.
- UI su dung Flask render server-side (khong phu thuoc JavaScript de xu ly luong chinh).
- Da bo sung trang `AI Tu van` trong Customer UI de chat tu van dua tren phan tich hanh vi + RAG.
