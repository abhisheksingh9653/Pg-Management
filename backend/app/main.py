import os
from datetime import datetime, timezone
from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import Base, check_db_connection, engine, SessionLocal
from app.routers import auth, pgs, customers, payments, reports, complaints, notices, tenant, expenses, rooms, communications, settlements, mess, visitors, utilities, staff, assets, parcels, onboarding, gate_passes, inquiries, agreements, vendors, access_control, laundry

# Initialize database tables and seed default admin safely
def init_db():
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
    title="PG Customer Management System API",
    description="Multi-PG customer, fee, payment, and document management system backend",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static uploads directory for customer ID proofs and receipts
uploads_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), settings.UPLOAD_DIR)
os.makedirs(uploads_path, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=uploads_path), name="uploads")

# Include routers with exact /api prefix per spec
app.include_router(auth.router, prefix="/api")
app.include_router(pgs.router, prefix="/api")
app.include_router(customers.router, prefix="/api")
app.include_router(payments.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(complaints.router, prefix="/api")
app.include_router(notices.router, prefix="/api")
app.include_router(tenant.router, prefix="/api")
app.include_router(expenses.router, prefix="/api")
app.include_router(rooms.router, prefix="/api")
app.include_router(communications.router, prefix="/api")
app.include_router(settlements.router, prefix="/api")
app.include_router(mess.router, prefix="/api")
app.include_router(visitors.router, prefix="/api")
app.include_router(utilities.router, prefix="/api")
app.include_router(staff.router, prefix="/api")
app.include_router(assets.router, prefix="/api")
app.include_router(parcels.router, prefix="/api")
app.include_router(onboarding.router, prefix="/api")
app.include_router(gate_passes.router, prefix="/api")
app.include_router(inquiries.router, prefix="/api")
app.include_router(agreements.router, prefix="/api")
app.include_router(agreements.docs_router, prefix="/api")
app.include_router(vendors.router, prefix="/api")
app.include_router(access_control.router, prefix="/api")
app.include_router(laundry.router, prefix="/api")



@app.get("/", include_in_schema=False)
def root():
    """Redirect root path to interactive Swagger documentation."""
    return RedirectResponse(url="/docs")


@app.get("/api/health", tags=["Health"])
def health_check():
    """
    Check the health of the API service and its database connection.
    """
    db_connected = check_db_connection()
    current_time = datetime.now(timezone.utc).isoformat()

    response_payload = {
        "status": "healthy" if db_connected else "degraded",
        "service": "pg-management-api",
        "database": "connected" if db_connected else "disconnected",
        "timestamp": current_time,
    }

    status_code = status.HTTP_200_OK if db_connected else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(content=response_payload, status_code=status_code)
