# SmartFoodCourt – Complete Deployment Guide (GitHub + Render + PostgreSQL + Netlify)

This guide explains how to publish **SmartFoodCourt** to GitHub and deploy a publicly accessible full-stack application using:
- **GitHub** for source control
- **Render** (or compatible Python cloud host) for the **FastAPI** REST & WebSocket backend
- **Hosted PostgreSQL** (Render PostgreSQL / Neon / Supabase) for persistent production storage
- **Netlify** for the **React + Vite** frontend (`frontend/dist`)

> **Why split hosting is required:** Netlify serves static frontends and short-lived functions. It cannot permanently run a long-lived FastAPI server with WebSockets, background ML jobs, and persistent database connections. Hosting FastAPI + PostgreSQL separately and connecting Netlify via `VITE_API_BASE_URL` preserves every SmartFoodCourt feature.

---

## 1. Create a GitHub Repository & Push the Project

Before pushing, confirm `.env`, `smartcanteen_dev.db*`, `backend/.venv/`, `frontend/node_modules/`, `frontend/dist/`, and `ml_models/*.joblib` are **excluded** by `.gitignore`.

1. Sign in to [GitHub](https://github.com) and click **New repository**.
2. Name it `smartfoodcourt` (or your preferred name). Do **not** initialize with another README or `.gitignore` since both already exist locally.
3. Run the following commands from `D:\SMART_FOODCOURT`:

```powershell
Set-Location D:\SMART_FOODCOURT

# Verify git status shows NO .env or .db files
git status

# Stage all tracked project files
git add .

# Double-check staged files contain no secrets (.env, *.db, *.key)
git status --short

# Commit
git commit -m "Prepare SmartFoodCourt for GitHub, Render/PostgreSQL, and Netlify deployment"

# Set main branch, attach your GitHub repository URL, and push
git branch -M main
git remote add origin https://github.com/<YOUR-USERNAME>/<YOUR-REPO>.git
git push -u origin main
```

---

## 2. Database Migration & Hosted PostgreSQL Setup

Local SQLite (`smartcanteen_dev.db`) is suitable **only** for local academic testing because cloud containers (like Render Web Services) use an ephemeral filesystem that resets on redeploys/restarts. Production **must** use hosted PostgreSQL.

### Option A: Render PostgreSQL (via `render.yaml` Blueprint or Dashboard)
1. In the Render Dashboard, create a **PostgreSQL** database named `smartfoodcourt-db` (or deploy directly using the included `render.yaml` Blueprint).
2. Copy its **Internal Database URL** (for a Render Web Service in the same region) or **External Database URL**.
3. Ensure `USE_SQLITE_FALLBACK=false` in the backend environment variables.
4. `backend/app/core/config.py` automatically normalizes `postgres://` and `postgresql://` URLs to `postgresql+psycopg2://` for SQLAlchemy.
5. **Preserve Existing Models & Migrations:** The included Alembic migrations (`database/migrations/versions/0001` through `0006`) create all tables (`users`, `student_profiles`, `staff_profiles`, `food_categories`, `food_items`, `inventory`, `orders`, `order_items`, `payments`, `qr_tokens`, `order_status_history`, `pickup_lane_configs`, `complaints`, `complaint_messages`, `complaint_history`, `student_feedbacks`, `user_notifications`, `demand_predictions`, `food_wastage_records`).
   - All revision identifiers are `<= 32` characters (`0001_initial` → `0002_expand_menu_fields` → `0003_complaints_and_feedback` → `0004_multi_lane_pickup_system` → `0005_student_collection` → `0006_clean_demo_orders_flag`) to satisfy PostgreSQL's default `alembic_version.version_num` `VARCHAR(32)` constraint. If an earlier deploy stopped at `0004_multi_lane_pickup_system`, re-running `alembic upgrade head` automatically resumes cleanly to `0006_clean_demo_orders_flag` without touching existing data or dropping `alembic_version`.

> **Note on existing local SQLite data:** Your local `smartcanteen_dev.db` remains untouched on your computer. On your brand-new cloud PostgreSQL instance, running `alembic upgrade head` + `python database/seed.py` initializes the 12 categories, 148 food items & photo references, 4 pickup racks (`A–D`), demo accounts, and initial ML training safely and idempotently.

---

## 3. Deploy the FastAPI Backend on Render

1. Log in to [Render](https://render.com) → **New +** → **Web Service** (or **Blueprint** to auto-detect `render.yaml`).
2. Connect your GitHub repository (`smartfoodcourt`).
3. Configure service settings:
   - **Name**: `smartfoodcourt-api` (example)
   - **Root Directory**: *(leave empty — repository root)*
   - **Runtime**: `Python 3`
   - **Build Command**:
     ```bash
     pip install -r backend/requirements.txt
     ```
   - **Start Command**:
     ```bash
     cd backend && alembic upgrade head && cd .. && python database/seed.py && uvicorn backend.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'
     ```
   - **Health Check Path**: `/api/health`
4. Add **Backend Environment Variables** in Render → **Environment** (pre-configured when using `render.yaml` Blueprint):

| Key | Value |
| :--- | :--- |
| `PYTHON_VERSION` | `3.11.9` |
| `APP_NAME` | `SmartFoodCourt` |
| `APP_ENV` | `production` |
| `DEBUG` | `false` |
| `USE_SQLITE_FALLBACK` | `false` |
| `DATABASE_URL` | Your Render PostgreSQL Internal/External connection string |
| `SECRET_KEY` | Click **Generate** (or paste a strong 32+ char random string) |
| `QR_HMAC_SECRET` | Click **Generate** (or paste a strong 32+ char random string) |
| `ALLOW_SIMULATED_PAYMENT_FALLBACK` | `true` |
| `RAZORPAY_KEY_ID` | *(Leave blank for Simulated Payment Mode, or enter `rzp_test_...` only)* |
| `RAZORPAY_KEY_SECRET` | *(Leave blank unless using Razorpay TEST mode)* |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173,https://smartfoodcourt-angelotech.netlify.app` |

5. Deploy and verify the backend URL returned by Render:
   - Open `https://<your-backend>.onrender.com/api/health` → should return `{"status":"ok","database_connected":true,"database_mode":"postgresql",...}`.
   - Open `https://<your-backend>.onrender.com/docs` → Swagger UI loads all endpoints.

> **Important Note on Ephemeral Uploads on Render Free Tier:** Seeded food photographs live inside `frontend/public/images/foods/` and are served reliably by Netlify's CDN. Admin custom file uploads (`/static/uploads/`) or complaint attachments stored on local disk reset if a free container restarts unless a persistent disk (Render Disk) or external object storage is attached.

---

## 4. Deploy the React + Vite Frontend on Netlify

The repository includes `netlify.toml` at the root and `frontend/public/_redirects` for SPA routing.

1. Log in to [Netlify](https://app.netlify.com) → **Add new site** → **Import an existing project** → **GitHub**.
2. Select your `smartfoodcourt` repository.
3. Verify the Netlify build settings (auto-loaded from `netlify.toml`):
   - **Base directory**: `frontend`
   - **Build command**: `npm run build`
   - **Publish directory**: `dist`
4. Add **Frontend Environment Variables** (Site configuration → Environment variables):

| Key | Value |
| :--- | :--- |
| `VITE_API_BASE_URL` | `https://<your-backend>.onrender.com` *(exact Render URL, **no trailing slash**)* |

5. Click **Deploy site**.

---

## 5. Connect Netlify Frontend & Render Backend (CORS + Redeploy)

1. Once Netlify finishes building, copy your live Netlify URL (for example: `https://smartfoodcourt-app.netlify.app`).
2. Go back to **Render → your backend Web Service → Environment** and update `CORS_ORIGINS` to match your exact Netlify origin (no trailing slash):
   ```text
   http://localhost:5173,https://your-actual-netlify-domain.netlify.app
   ```
   *(Optional: set `CORS_ORIGIN_REGEX=https://.*\.netlify\.app` if you also want Netlify deploy previews to talk to the API.)*
3. Trigger a manual redeploy / environment save on Render so the updated CORS origins take effect.
4. Also confirm on Netlify that changing `VITE_API_BASE_URL` triggers **Clear cache and deploy site** (Vite bakes `VITE_*` variables at build time).

---

## 6. Post-Deployment Public Website Verification Checklist

Test from a public browser (desktop + mobile) across roles:

1. **SPA Refresh**: Navigate to `/student/menu`, `/student/orders`, `/staff/queue`, `/admin/overview` and press **F5 / Refresh** → pages load cleanly without `404`.
2. **Health & Docs**: Visit `https://<backend>/api/health` and `https://<backend>/docs`.
3. **Logins & RBAC**:
   - Sign in as Student (`student@smartcanteen.edu` / `Student@123`), Staff (`staff@smartcanteen.edu` / `Staff@123`), and Admin (`admin@smartcanteen.edu` / `Admin@123`).
   - Confirm students cannot access `/staff/*` or `/admin/*` endpoints (`403`).
4. **Menu & Images**: Confirm all **148 food items** load with real photographs and filters/search work.
5. **Order + Payment Simulation + QR**: Add items to cart → checkout → complete **Academic Simulated Payment** → confirm balanced Rack Token (`A1`/`Rack A` etc.) and PNG QR code appear.
6. **Student `MARK AS COLLECTED` + QR Expiration**: Open **Student → QR Tokens & History**, click **MARK AS COLLECTED**, confirm `"Have you received your food from the canteen?"` → verify badge turns **`Completed`**, button turns green disabled **`✓ FOOD COLLECTED SUCCESSFULLY`**, Staff Dashboard updates in real time (`Completed`), Admin Order History shows `Completed`, and scanning the QR code on Staff QR Scanner blocks reuse with `"This order has already been collected. QR token expired."`.
7. **Analytics & ML**: Open **Admin → Analytics & AI/ML** and verify Recharts dashboards, Matplotlib charts (`/ml-artifacts/...`), and **Retrain ML Models**.
