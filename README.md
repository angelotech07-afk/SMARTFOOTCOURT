# SmartFoodCourt – AI-Based Smart Ordering and Queue Management System

SmartFoodCourt is a full-stack, role-based campus food court pre-ordering, online payment verification, balanced 4-rack (`A–D`) QR pickup, real-time queue management, complaint & feedback handling, and machine-learning demand forecasting platform built with React, Vite, FastAPI, PostgreSQL/SQLAlchemy, WebSockets, and Scikit-learn.

---

## Abstract

Campus cafeterias face severe peak-hour congestion due to manual ordering, cash-counter queues, unverified preparation workflows, and guesswork inventory planning. **SmartFoodCourt** digitizes the end-to-end campus dining flow like a modern ticketed pickup system:

- Students browse a rich 12-category catalogue of **148 food items** with real dish photographs, dietary filters (`VEG`, `NON_VEG`, `EGG`), search, and live stock availability.
- Orders are strictly confirmed **only after backend payment signature verification** (supporting **Razorpay TEST MODE** or clearly labelled **Academic Simulated Payment Mode**).
- Upon payment confirmation, the system allocates a concurrency-safe **balanced Pickup Token & Rack (`A1`–`D1`, `Rack A`–`Rack D`)**, generates an **HMAC-SHA256 signed PNG QR pass**, and pushes the order immediately to the Kitchen queue over **WebSockets**.
- Collection is finalized either by **Staff QR / Token verification** (`Paid -> Collected`) or **Student History `MARK AS COLLECTED` confirmation** (`Completed`), which atomically expires the QR token on the backend to eliminate duplicate pickups.
- Administrators manage pickup racks (`1–4`), menu items, users, complaints, financial reports, and **4 Scikit-learn Machine Learning models** for daily item demand, peak ordering hours, co-occurring food trends, and food wastage reduction.

---

## Core Features

### 1. Student Portal (`/student/*`)
- JWT authentication, registration, and student profile management (`roll_number`, `department`, `year_of_study`).
- 12-category food menu with **148 unique food photographs**, price/prep-time/dietary filters, search, and sorting.
- Shopping cart with subtotal, 5% GST calculation, special notes, and online payment verification.
- Digital QR Pickup Pass & balanced Rack assignment (`Rack A–D`), plus a live privacy-safe Rack Display Board (`/display`).
- Order History (`/student/orders`) with receipt view, QR modal, and **`MARK AS COLLECTED`** confirmation (`"Have you received your food from the canteen?"`) that atomically updates status to `Completed` and expires the QR token.
- Dedicated **Complaints & Feedback** portal with image attachment uploads, follow-up messaging, and unread notifications.

### 2. Canteen Staff Portal (`/staff/*`)
- Auto-received **Kitchen Orders** organized by **Rack A–D** with item temperature cues (`HOT`, `COLD`, `FROZEN`, `AMBIENT`) and printable parcel tickets.
- **QR Pickup Scanner** (`BarcodeDetector` camera scanner + manual payload/token lookup) requiring explicit handover confirmation and rejecting unpaid, tampered, or already-collected/expired QR passes.
- Real-time **Collection History**, **Daily Summary**, **Assigned Complaints**, and **Live Rack Display Board**.

### 3. Admin Console (`/admin/*`)
- Executive Overview with live vs. sample filtering, Rack A–D throughput, top popular items, peak hours, and CSV export.
- Configurable **Active Pickup Racks (`1–4`)** and capacity weights.
- Full Menu & Category CRUD with image upload, User & Staff management, Order & Payment transaction logs, and Complaint Management & Analytics.
- **Recharts** visualizations + **4 Scikit-learn ML Models** (`RandomForestRegressor` item demand, `GradientBoostingRegressor` hourly peaks, co-occurrence trends, and food wastage recommendations) with Matplotlib evaluation charts.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, Vite 6, JavaScript, Tailwind CSS v4, React Router v6, Recharts, Lucide React |
| **Backend** | Python 3.11, FastAPI, SQLAlchemy 2.0, Pydantic v2 / Pydantic-Settings, Uvicorn, WebSockets |
| **Database** | PostgreSQL (Production) + Alembic Migrations + SQLite (`USE_SQLITE_FALLBACK=true` for local dev/tests only) |
| **Security & Auth** | `bcrypt` password hashing, `PyJWT` Bearer RBAC, HMAC-SHA256 QR & simulated payment signatures |
| **Payments & QR** | Razorpay Python SDK (`TEST MODE`), `qrcode[pil]`, `Pillow` |
| **Machine Learning** | Pandas, NumPy, Scikit-learn, Matplotlib, Joblib |
| **Testing & Hosting** | Pytest, FastAPI `TestClient`, Netlify (Frontend), Render / Cloud Python Host + Hosted PostgreSQL (Backend & DB) |

---

## Project Architecture

```text
+----------------------------------+     HTTPS REST (/api/*)      +------------------------------------+
|       React + Vite SPA           | <--------------------------> |          FastAPI Backend           |
|      (Deployed on Netlify)       |     WSS WebSockets (/ws/*)   |       (Deployed on Render)         |
|  - Student Menu, Cart & History  |   VITE_API_BASE_URL          |  - Auth & Role Guards (RBAC)       |
|  - Staff Kitchen & QR Scanner    |                              |  - Payment & Token Rack Allocator  |
|  - Admin Console & ML Charts     |                              |  - QR Signer/Verifier + Lock       |
+----------------------------------+                              |  - WebSocket Hub + ML Engine       |
                                                                  +-----------------+------------------+
                                                                                    |
                                                                        SQLAlchemy 2.0 + Alembic
                                                                                    |
                                                                  +-----------------v------------------+
                                                                  |       Hosted PostgreSQL DB         |
                                                                  |    (Normalized Schema + Indexes)   |
                                                                  +------------------------------------+
```

---

## Folder Structure

```text
SmartFoodCourt/
├── backend/
│   ├── app/
│   │   ├── api/            # REST & WebSocket routers
│   │   ├── core/           # Config, JWT/bcrypt/HMAC security, RBAC dependencies
│   │   ├── database/       # SQLAlchemy Base & SessionLocal
│   │   ├── ml/             # Scikit-learn training, trends & wastage engine
│   │   ├── models/         # Normalized SQLAlchemy ORM models
│   │   ├── schemas/        # Pydantic v2 schemas
│   │   └── services/       # Menu sync, payments, pickup racks, QR, WebSockets
│   ├── static/uploads/     # Uploaded images (.gitkeep tracked; uploads gitignored)
│   ├── alembic.ini
│   ├── main.py             # FastAPI entry point (backend.main:app)
│   └── requirements.txt
├── database/
│   ├── migrations/         # Alembic versioned schema migrations
│   └── seed.py             # Idempotent seeder (148 items, demo users, ML initial train)
├── frontend/
│   ├── public/images/foods/# 148 unique local food photographs
│   ├── public/_redirects   # Netlify SPA fallback redirect rule
│   ├── src/                # React components, contexts, hooks, layouts, pages, api.js
│   ├── .env.example        # VITE_API_BASE_URL template
│   ├── package.json
│   └── vite.config.js      # Dev proxy for /api, /static, /ml-artifacts, /ws
├── ml_models/              # Trained .joblib & Matplotlib artifacts (gitignored)
├── scripts/
│   └── validate_food_images.py
├── tests/
│   └── test_smartcanteen.py
├── .env.example            # Backend environment template (placeholders only)
├── .gitignore
├── netlify.toml            # Netlify build & SPA redirect configuration
├── render.yaml             # Render Web Service + PostgreSQL blueprint
├── DEPLOYMENT_GUIDE.md     # Step-by-step GitHub + Render + Netlify guide
└── README.md
```

---

## Local Installation & Setup

### 1. Environment Variables
Copy the root and frontend example files without committing real secrets:
```powershell
Copy-Item .env.example .env
Copy-Item frontend\.env.example frontend\.env
```
Edit `.env`:
- For **PostgreSQL** (recommended): set `DATABASE_URL=postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/smartcanteen` and `USE_SQLITE_FALLBACK=false`.
- For **offline local SQLite dev only**: set `USE_SQLITE_FALLBACK=true`.
- Keep `RAZORPAY_KEY_ID=` and `RAZORPAY_KEY_SECRET=` empty to use **Academic Simulated Payment Mode** (or supply `rzp_test_...` credentials for Razorpay Test Mode).

### 2. Backend Setup & Database Migrations
```powershell
python -m venv --system-site-packages backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# Run Alembic migrations (run from backend/ so alembic.ini resolves ../database/migrations)
Set-Location backend
.\.venv\Scripts\python.exe -m alembic upgrade head
Set-Location ..

# Seed categories, 148 food items, 4 pickup racks, demo accounts, and initial ML models
backend\.venv\Scripts\python.exe database\seed.py
```

Start the FastAPI backend (`http://127.0.0.1:8000`):
```powershell
backend\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```
API docs: `http://127.0.0.1:8000/docs` • Health check: `http://127.0.0.1:8000/api/health`

### 3. Frontend Setup (`http://localhost:5173`)
```powershell
Set-Location frontend
npm install
npm run dev
```
Leave `VITE_API_BASE_URL=` empty in `frontend/.env` during local development so Vite proxies `/api`, `/static`, `/ml-artifacts`, and `/ws` directly to `http://127.0.0.1:8000`.

---

## Environment Variables Reference

### Backend (`.env` / Render Environment)
| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `APP_ENV` | Runtime environment (`development` / `production`) | `production` |
| `DEBUG` | FastAPI debug flag | `false` in production |
| `SECRET_KEY` | Strong random JWT signing key (min 32 chars) | Generated secret |
| `QR_HMAC_SECRET` | Strong random HMAC key for QR token signing | Generated secret |
| `DATABASE_URL` | PostgreSQL connection URL (`postgresql+psycopg2://...`) | Hosted PostgreSQL URL |
| `USE_SQLITE_FALLBACK` | Must be `false` in cloud production | `false` |
| `CORS_ORIGINS` | Comma-separated allowed frontend URLs (no trailing `/`) | `https://your-site.netlify.app` |
| `CORS_ORIGIN_REGEX` | Optional regex (e.g., Netlify preview URLs) | *(optional)* |
| `RAZORPAY_KEY_ID` | Optional Razorpay **Test Mode** Key ID | *(blank = simulated)* |
| `RAZORPAY_KEY_SECRET` | Optional Razorpay **Test Mode** Secret | *(blank = simulated)* |
| `ALLOW_SIMULATED_PAYMENT_FALLBACK` | Enables Academic Simulated Payment Mode | `true` |

### Frontend (`frontend/.env` / Netlify Environment)
| Variable | Description | Example |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | Deployed FastAPI backend base URL (no trailing `/`) | `https://your-backend.onrender.com` |

---

## Cloud Deployment (GitHub + Netlify + Render + PostgreSQL)

Netlify hosts static SPAs and serverless functions—it **does not run a persistent stateful FastAPI/WebSocket/ML server directly**. Therefore:
- **Frontend**: Deployed on **Netlify** using `netlify.toml` (`base = "frontend"`, `command = "npm run build"`, `publish = "dist"`, SPA redirect `/* -> /index.html`).
- **Backend**: Deployed on **Render** (or Railway / Fly.io) running `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`.
- **Database**: Hosted **PostgreSQL** (Render PostgreSQL / Neon / Supabase) instead of ephemeral local SQLite files.

See **[DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)** for full step-by-step instructions.

---

## Testing

```powershell
# Backend integration, RBAC, concurrency, QR & ML test suite
backend\.venv\Scripts\python.exe -m pytest -v tests\test_smartcanteen.py

# Food photograph integrity check (148 unique local images)
backend\.venv\Scripts\python.exe scripts\validate_food_images.py

# Frontend production build check
Set-Location frontend; npm run build
```

---

## Academic Demo Accounts

For local or academic evaluation environments seeded via `database/seed.py` (never reuse these credentials on sensitive systems; deactivate or update passwords via `/admin/users` if deploying beyond academic review):

| Role | Email | Password | Portal |
| :--- | :--- | :--- | :--- |
| **Student** | `student@smartcanteen.edu` | `Student@123` | `/student/menu` |
| **Canteen Staff** | `staff@smartcanteen.edu` | `Staff@123` | `/staff/queue` |
| **Admin** | `admin@smartcanteen.edu` | `Admin@123` | `/admin/overview` |
