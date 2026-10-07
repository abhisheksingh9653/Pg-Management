import os
import shutil
import uuid
from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.customer import Customer
from app.models.pg import PG
from app.models.user import User
from app.schemas.customer import (
    CustomerCreate,
    CustomerResponse,
    CustomerStatsResponse,
    CustomerUpdate,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/customers", tags=["Customers"])


def get_user_customer(customer_id: int, user_id: int, db: Session) -> Customer:
    """Helper to fetch a customer verifying that the owning PG belongs to the current user."""
    customer = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(Customer.id == customer_id, PG.owner_id == user_id)
        .first()
    )
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found or unauthorized.",
        )
    return customer


def to_customer_response(customer: Customer, pg_name: Optional[str] = None) -> CustomerResponse:
    """Helper to construct CustomerResponse with pg_name populated."""
    return CustomerResponse(
        id=customer.id,
        pg_id=customer.pg_id,
        pg_name=pg_name or (customer.pg.name if customer.pg else None),
        name=customer.name,
        phone=customer.phone,
        email=customer.email,
        room_no=customer.room_no,
        bed_no=customer.bed_no,
        joining_date=customer.joining_date,
        leaving_date=customer.leaving_date,
        monthly_rent=customer.monthly_rent,
        security_deposit=customer.security_deposit,
        id_proof_type=customer.id_proof_type,
        id_proof_number=customer.id_proof_number,
        id_proof_document=customer.id_proof_document,
        emergency_contact_name=customer.emergency_contact_name,
        emergency_contact_phone=customer.emergency_contact_phone,
        address=customer.address,
        status=customer.status,
        notes=customer.notes,
        created_at=customer.created_at,
        updated_at=customer.updated_at,
    )


@router.get("", response_model=List[CustomerResponse])
def list_customers(
    pg_id: Optional[int] = Query(None, description="Filter customers by PG property ID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status ('active'/'vacated')"),
    search: Optional[str] = Query(None, description="Search by name, phone, or room number"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List all customers across all PGs owned by the logged-in user.
    Supports filtering by PG ID, active/vacated status, and keyword search.
    """
    query = (
        db.query(Customer, PG.name.label("pg_name"))
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
    )

    if pg_id is not None:
        query = query.filter(Customer.pg_id == pg_id)

    if status_filter and status_filter.strip().lower() in {"active", "vacated", "inactive"}:
        query = query.filter(Customer.status == status_filter.strip().lower())

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(Customer.name).like(term),
                func.lower(Customer.phone).like(term),
                func.lower(Customer.room_no).like(term),
                func.lower(Customer.bed_no).like(term),
            )
        )

    results = query.order_by(
        Customer.status.asc(),
        Customer.joining_date.desc(),
        Customer.id.desc(),
    ).all()

    return [to_customer_response(cust, pg_name) for cust, pg_name in results]


@router.get("/stats", response_model=CustomerStatsResponse)
def get_customer_stats(
    pg_id: Optional[int] = Query(None, description="Optional PG ID to calculate stats for a single PG"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Aggregates metrics: total customers, active count, vacated count, active rent roll, and deposits.
    """
    base_query = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
    )
    if pg_id is not None:
        base_query = base_query.filter(Customer.pg_id == pg_id)

    all_custs = base_query.all()

    total = len(all_custs)
    active = sum(1 for c in all_custs if c.status == "active")
    vacated = sum(1 for c in all_custs if c.status == "vacated")
    total_rent = sum(c.monthly_rent for c in all_custs if c.status == "active")
    total_deposit = sum(c.security_deposit for c in all_custs if c.status == "active")

    return CustomerStatsResponse(
        total_customers=total,
        active_customers=active,
        vacated_customers=vacated,
        total_monthly_rent=round(total_rent, 2),
        total_deposit_held=round(total_deposit, 2),
    )


@router.post("", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
def create_customer(
    customer_data: CustomerCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Register a new customer/resident into a PG property owned by the user.
    """
    # Verify that the specified PG exists and belongs to the logged-in user
    pg = db.query(PG).filter(PG.id == customer_data.pg_id, PG.owner_id == current_user.id).first()
    if not pg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"PG property with ID {customer_data.pg_id} not found in your account.",
        )

    new_customer = Customer(
        pg_id=customer_data.pg_id,
        name=customer_data.name.strip(),
        phone=customer_data.phone.strip(),
        email=str(customer_data.email).strip().lower() if customer_data.email else None,
        room_no=customer_data.room_no.strip(),
        bed_no=customer_data.bed_no.strip() if customer_data.bed_no else None,
        joining_date=customer_data.joining_date,
        leaving_date=customer_data.leaving_date,
        monthly_rent=customer_data.monthly_rent,
        security_deposit=customer_data.security_deposit,
        id_proof_type=customer_data.id_proof_type.strip() if customer_data.id_proof_type else None,
        id_proof_number=customer_data.id_proof_number.strip() if customer_data.id_proof_number else None,
        emergency_contact_name=customer_data.emergency_contact_name.strip() if customer_data.emergency_contact_name else None,
        emergency_contact_phone=customer_data.emergency_contact_phone.strip() if customer_data.emergency_contact_phone else None,
        address=customer_data.address.strip() if customer_data.address else None,
        status=customer_data.status.strip().lower(),
        notes=customer_data.notes.strip() if customer_data.notes else None,
    )

    db.add(new_customer)
    db.commit()
    db.refresh(new_customer)

    return to_customer_response(new_customer, pg.name)


@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(
    customer_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieve full details for a specific customer.
    """
    customer = get_user_customer(customer_id, current_user.id, db)
    return to_customer_response(customer)


@router.put("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: int,
    customer_update: CustomerUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Update resident information.
    """
    customer = get_user_customer(customer_id, current_user.id, db)

    update_dict = customer_update.model_dump(exclude_unset=True)

    for field, value in update_dict.items():
        if value is not None and isinstance(value, str):
            value = value.strip()
        setattr(customer, field, value)

    db.commit()
    db.refresh(customer)

    return to_customer_response(customer)


@router.post("/{customer_id}/vacate", response_model=CustomerResponse)
def vacate_customer(
    customer_id: int,
    leaving_date: Optional[date] = Query(None, description="Check-out / leaving date"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Marks a customer as 'vacated' and stamps the leaving date.
    """
    customer = get_user_customer(customer_id, current_user.id, db)

    customer.status = "vacated"
    customer.leaving_date = leaving_date or date.today()

    db.commit()
    db.refresh(customer)

    return to_customer_response(customer)


@router.delete("/{customer_id}")
def delete_customer(
    customer_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customer = get_user_customer(customer_id, current_user.id, db)

    # Clean up any child or related records in SQLite to prevent orphan constraint issues
    try:
        from app.models.tenant_onboarding import TenantOnboarding
        db.query(TenantOnboarding).filter(TenantOnboarding.customer_id == customer_id).delete(synchronize_session=False)
    except Exception:
        pass

    try:
        from app.models.agreement import RentalAgreement, TenantDocument
        db.query(RentalAgreement).filter(RentalAgreement.customer_id == customer_id).delete(synchronize_session=False)
        db.query(TenantDocument).filter(TenantDocument.customer_id == customer_id).delete(synchronize_session=False)
    except Exception:
        pass

    try:
        from app.models.inquiry import Inquiry
        db.query(Inquiry).filter(Inquiry.converted_customer_id == customer_id).update({Inquiry.converted_customer_id: None}, synchronize_session=False)
    except Exception:
        pass

    db.delete(customer)
    db.commit()

    return {"message": "Customer record deleted successfully"}


@router.post("/{customer_id}/upload-document")
def upload_customer_document(
    customer_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Upload an ID document (Aadhaar, PAN, Passport, Photo) for a customer.
    Enforces file size limit (5MB) and supported formats (PDF, JPG, PNG).
    """
    customer = get_user_customer(customer_id, current_user.id, db)

    # Validate file extension
    ext = os.path.splitext(file.filename or "")[1].lower()
    allowed_extensions = {".pdf", ".jpg", ".jpeg", ".png", ".webp"}
    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Allowed: {', '.join(allowed_extensions)}",
        )

    # Ensure uploads directory exists
    upload_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        settings.UPLOAD_DIR,
    )
    os.makedirs(upload_dir, exist_ok=True)

    # Unique filename
    clean_id = f"cust_{customer.id}_{uuid.uuid4().hex[:8]}{ext}"
    target_path = os.path.join(upload_dir, clean_id)

    # Stream file to disk checking max size
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    size_count = 0

    try:
        with open(target_path, "wb") as buffer:
            while chunk := file.file.read(1024 * 64):
                size_count += len(chunk)
                if size_count > max_bytes:
                    buffer.close()
                    if os.path.exists(target_path):
                        os.remove(target_path)
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_MB} MB.",
                    )
                buffer.write(chunk)
    except HTTPException:
        raise
    except Exception as e:
        if os.path.exists(target_path):
            os.remove(target_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"File upload error: {str(e)}",
        )

    # Remove previous document if any
    if customer.id_proof_document:
        prev_file = os.path.join(upload_dir, customer.id_proof_document)
        if os.path.exists(prev_file):
            try:
                os.remove(prev_file)
            except Exception:
                pass

    # Save to customer model
    customer.id_proof_document = clean_id
    db.commit()
    db.refresh(customer)

    return {
        "message": "Document uploaded successfully",
        "filename": clean_id,
        "url": f"/uploads/{clean_id}",
    }
