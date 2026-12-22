import os
from datetime import datetime, timezone
from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import Base, check_db_connection, engine, SessionLocal
from app.routers import (
    auth,
    pgs,
    rooms,
    customers,
    payments,
    expenses,
    complaints,
    notices,
    reports,
    tenant,
)


def init_db():
    """Initialize core database tables and ensure default admin user exists."""
    try:
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            from app.seed import seed_admin_user
            seed_admin_user(db)
        finally:
            db.close()
    except Exception as e:
        print(f"[WARN] Database initialization deferred: {e}")


init_db()

app = FastAPI(
    title="PG Management System API",
    description="Simple and practical PG management backend for owners and tenants",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

uploads_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), settings.UPLOAD_DIR)
os.makedirs(uploads_path, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=uploads_path), name="uploads")

# Core API routes
app.include_router(auth.router, prefix="/api")
app.include_router(pgs.router, prefix="/api")
app.include_router(rooms.router, prefix="/api")
app.include_router(customers.router, prefix="/api")
app.include_router(payments.router, prefix="/api")
app.include_router(expenses.router, prefix="/api")
app.include_router(complaints.router, prefix="/api")
app.include_router(notices.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(tenant.router, prefix="/api")


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


@app.get("/api/health", tags=["Health"])
def health_check():
    db_connected = check_db_connection()
    payload = {
        "status": "healthy" if db_connected else "degraded",
        "service": "pg-management-api",
        "database": "connected" if db_connected else "disconnected",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    code = status.HTTP_200_OK if db_connected else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(content=payload, status_code=code)
