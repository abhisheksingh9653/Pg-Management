import os
import uuid
from datetime import date, datetime, timezone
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
    CustomerCheckoutRequest,
    CustomerCreate,
    CustomerResponse,
    CustomerStatsResponse,
    CustomerUpdate,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/customers", tags=["Tenants"])


def normalize_bed(bed_no: Optional[str]) -> str:
    """Normalize bed labels so 'Bed-B', 'Bed B', and 'bedb' compare equal."""
    if not bed_no:
        return ""
    return bed_no.strip().lower().replace(" ", "").replace("-", "")


def ensure_bed_available(
    pg_id: int,
    room_no: str,
    bed_no: Optional[str],
    db: Session,
    exclude_customer_id: Optional[int] = None,
):
    """Prevent duplicate active bed allocation inside the same PG & room."""
    norm_bed = normalize_bed(bed_no)
    if not norm_bed:
        return

    query = db.query(Customer).filter(
        Customer.pg_id == pg_id,
        func.lower(Customer.room_no) == room_no.strip().lower(),
        Customer.status == "active",
    )
    if exclude_customer_id is not None:
        query = query.filter(Customer.id != exclude_customer_id)

    for existing in query.all():
        if normalize_bed(existing.bed_no) == norm_bed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Room {room_no} ({bed_no}) is already occupied by {existing.name}. Please choose another bed.",
            )


def get_user_customer(customer_id: int, user_id: int, db: Session) -> Customer:
    customer = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(Customer.id == customer_id, PG.owner_id == user_id)
        .first()
    )
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found.",
        )
    return customer


def to_customer_response(customer: Customer, pg_name: Optional[str] = None) -> CustomerResponse:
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
    pg_id: Optional[int] = Query(None, description="Filter by PG ID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (active/vacated)"),
    search: Optional[str] = Query(None, description="Search by name, phone, room, or bed"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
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
    pg_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    base_query = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
    )
    if pg_id is not None:
        base_query = base_query.filter(Customer.pg_id == pg_id)

    all_custs = base_query.all()
    active_custs = [c for c in all_custs if c.status == "active"]

    return CustomerStatsResponse(
        total_customers=len(all_custs),
        active_customers=len(active_custs),
        vacated_customers=sum(1 for c in all_custs if c.status == "vacated"),
        total_monthly_rent=round(sum(c.monthly_rent for c in active_custs), 2),
        total_deposit_held=round(sum(c.security_deposit for c in active_custs), 2),
    )


@router.post("", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
def create_customer(
    customer_data: CustomerCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pg = db.query(PG).filter(PG.id == customer_data.pg_id, PG.owner_id == current_user.id).first()
    if not pg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PG property not found.",
        )

    cleaned_status = customer_data.status.strip().lower()
    cleaned_room = customer_data.room_no.strip()
    cleaned_bed = customer_data.bed_no.strip() if customer_data.bed_no else None

    if cleaned_status == "active":
        ensure_bed_available(customer_data.pg_id, cleaned_room, cleaned_bed, db)

    new_customer = Customer(
        pg_id=customer_data.pg_id,
        name=customer_data.name.strip(),
        phone=customer_data.phone.strip(),
        email=str(customer_data.email).strip().lower() if customer_data.email else None,
        room_no=cleaned_room,
        bed_no=cleaned_bed,
        joining_date=customer_data.joining_date,
        leaving_date=customer_data.leaving_date,
        monthly_rent=customer_data.monthly_rent,
        security_deposit=customer_data.security_deposit,
        id_proof_type=customer_data.id_proof_type.strip() if customer_data.id_proof_type else None,
        id_proof_number=customer_data.id_proof_number.strip() if customer_data.id_proof_number else None,
        emergency_contact_name=customer_data.emergency_contact_name.strip() if customer_data.emergency_contact_name else None,
        emergency_contact_phone=customer_data.emergency_contact_phone.strip() if customer_data.emergency_contact_phone else None,
        address=customer_data.address.strip() if customer_data.address else None,
        status=cleaned_status,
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
    return to_customer_response(get_user_customer(customer_id, current_user.id, db))


@router.put("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: int,
    customer_update: CustomerUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customer = get_user_customer(customer_id, current_user.id, db)
    update_dict = customer_update.model_dump(exclude_unset=True)

    next_room = update_dict.get("room_no", customer.room_no)
    next_bed = update_dict.get("bed_no", customer.bed_no)
    next_status = update_dict.get("status", customer.status)

    if next_status and next_status.strip().lower() == "active":
        ensure_bed_available(
            customer.pg_id,
            next_room.strip() if next_room else customer.room_no,
            next_bed.strip() if isinstance(next_bed, str) else next_bed,
            db,
            exclude_customer_id=customer.id,
        )

    for field, value in update_dict.items():
        if value is not None and isinstance(value, str):
            value = value.strip()
        setattr(customer, field, value)

    db.commit()
    db.refresh(customer)
    return to_customer_response(customer)


@router.post("/{customer_id}/checkout")
def checkout_customer(
    customer_id: int,
    payload: CustomerCheckoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Simple tenant checkout with deposit settlement calculation."""
    customer = get_user_customer(customer_id, current_user.id, db)
    checkout_date = payload.leaving_date or date.today()
    deposit = round(float(customer.security_deposit or 0.0), 2)
    deductions = round(float(payload.deductions or 0.0), 2)
    net_refund = round(max(0.0, deposit - deductions), 2)
    extra_due = round(max(0.0, deductions - deposit), 2)

    customer.status = "vacated"
    customer.leaving_date = checkout_date

    summary = (
        f"[Checkout {checkout_date.isoformat()}] Deposit: Rs {deposit:.2f} | "
        f"Deductions: Rs {deductions:.2f} | Net Refund: Rs {net_refund:.2f} ({payload.refund_mode})"
    )
    if payload.refund_reference and payload.refund_reference.strip():
        summary += f" Ref: {payload.refund_reference.strip()}"
    if payload.deduction_notes and payload.deduction_notes.strip():
        summary += f" | Reason: {payload.deduction_notes.strip()}"
    if extra_due > 0:
        summary += f" | Balance Payable by Tenant: Rs {extra_due:.2f}"

    customer.notes = f"{customer.notes}\n{summary}" if customer.notes else summary
    db.commit()
    db.refresh(customer)

    return {
        "message": f"{customer.name} checked out successfully.",
        "customer": to_customer_response(customer),
        "settlement": {
            "leaving_date": checkout_date.isoformat(),
            "security_deposit": deposit,
            "deductions": deductions,
            "net_refund": net_refund,
            "extra_due": extra_due,
            "refund_mode": payload.refund_mode,
            "refund_reference": payload.refund_reference,
        },
    }


@router.post("/{customer_id}/vacate", response_model=CustomerResponse)
def vacate_customer(
    customer_id: int,
    leaving_date: Optional[date] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Mark a tenant as checked out (vacated)."""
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
    db.delete(customer)
    db.commit()
    return {"message": "Tenant record deleted successfully"}


@router.post("/{customer_id}/upload-document")
def upload_customer_document(
    customer_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customer = get_user_customer(customer_id, current_user.id, db)

    ext = os.path.splitext(file.filename or "")[1].lower()
    allowed_extensions = {".pdf", ".jpg", ".jpeg", ".png", ".webp"}
    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Allowed: {', '.join(allowed_extensions)}",
        )

    upload_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        settings.UPLOAD_DIR,
    )
    os.makedirs(upload_dir, exist_ok=True)

    clean_id = f"cust_{customer.id}_{uuid.uuid4().hex[:8]}{ext}"
    target_path = os.path.join(upload_dir, clean_id)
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

    if customer.id_proof_document:
        prev_file = os.path.join(upload_dir, customer.id_proof_document)
        if os.path.exists(prev_file):
            try:
                os.remove(prev_file)
            except Exception:
                pass

    customer.id_proof_document = clean_id
    db.commit()
    db.refresh(customer)

    return {
        "message": "ID proof uploaded successfully",
        "filename": clean_id,
        "url": f"/uploads/{clean_id}",
    }
