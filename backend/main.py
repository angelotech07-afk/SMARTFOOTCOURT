from pathlib import Path
import logging
import sys

# Ensure backend directory and repo root are importable when invoked from any directory
BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
for p in (str(BACKEND_DIR), str(ROOT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api import admin, analytics, auth, complaints, inventory, menu, orders, payments, staff, ws
from app.core.config import get_settings
from app.database.base import Base
from app.database.session import engine, get_db
import app.models  # noqa: F401

settings = get_settings()
logger = logging.getLogger("smartfoodcourt")

if settings.APP_ENV.lower() == "production":
    if not settings.SECRET_KEY.strip() or "replace-with" in settings.SECRET_KEY:
        raise RuntimeError("SECRET_KEY must be set to a secure random value in production.")
    if not settings.QR_HMAC_SECRET.strip() or "replace-with" in settings.QR_HMAC_SECRET:
        raise RuntimeError("QR_HMAC_SECRET must be set to a secure random value in production.")
    if "dev-jwt-secret" in settings.SECRET_KEY or "academic" in settings.SECRET_KEY:
        logger.warning("SECURITY WARNING: Replace dev SECRET_KEY in production environment variables.")
    if "academic" in settings.QR_HMAC_SECRET:
        logger.warning("SECURITY WARNING: Replace dev QR_HMAC_SECRET in production environment variables.")

app = FastAPI(
    title="SmartFoodCourt – AI-Based Smart Ordering & Queue Management API",
    description=(
        "REST & WebSocket backend for SmartFoodCourt featuring JWT RBAC, Razorpay Test/Academic Simulated "
        "payments, cryptographic QR collection verification, and Scikit-learn demand & peak-hour forecasting."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX.strip() or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure static directories exist and mount them
uploads_dir = settings.resolved_upload_dir
uploads_dir.mkdir(parents=True, exist_ok=True)
ml_dir = settings.resolved_ml_models_dir
ml_dir.mkdir(parents=True, exist_ok=True)
foods_img_dir = ROOT_DIR / "frontend" / "public" / "images" / "foods"
foods_img_dir.mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(BACKEND_DIR / "static")), name="static")
app.mount("/images/foods", StaticFiles(directory=str(foods_img_dir)), name="food-images")
app.mount("/ml-artifacts", StaticFiles(directory=str(ml_dir)), name="ml-artifacts")

# Ensure tables exist cleanly on boot (idempotent if Alembic already created them)
Base.metadata.create_all(bind=engine)

if settings.AUTO_SEED_ON_STARTUP:
    from database.seed import seed_database
    seed_database()

app.include_router(auth.router)
app.include_router(menu.router)
app.include_router(inventory.router)
app.include_router(orders.router)
app.include_router(payments.router)
app.include_router(staff.router)
app.include_router(admin.router)
app.include_router(analytics.router)
app.include_router(complaints.router)
app.include_router(ws.router)


@app.get("/", tags=["Health"])
def root_status():
    return {
        "service": settings.APP_NAME,
        "status": "running",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", tags=["Health"])
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database health check failed: {type(exc).__name__}",
        )
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database_connected": True,
        "database_mode": "sqlite_dev_fallback" if settings.USE_SQLITE_FALLBACK else "postgresql",
        "payment_mode": "razorpay_test" if settings.razorpay_configured else "simulated_academic",
    }
