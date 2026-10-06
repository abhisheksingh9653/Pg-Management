from datetime import date, datetime
from typing import List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.complaint import Complaint
from app.models.customer import Customer
from app.models.notice import Notice
from app.models.payment import Payment
from app.models.pg import PG
from app.schemas.tenant import (
    TenantChangePinRequest,
    TenantComplaintCreate,
    TenantComplaintItem,
    TenantDuesResponse,
    TenantLoginRequest,
    TenantPaymentItem,
    TenantProfileResponse,
    TenantReceiptResponse,
    TenantTokenResponse,
)
from app.utils.deps import get_current_tenant
from app.utils.security import create_access_token

router = APIRouter(prefix="/tenant", tags=["Tenant Self-Service Portal"])


@router.post("/login", response_model=TenantTokenResponse)
def tenant_login(login_data: TenantLoginRequest, db: Session = Depends(get_db)):
    """
    Authenticate tenant via registered mobile number and PIN.
    Default PIN is the last 4 digits of their phone number.
    """
    clean_phone = "".join(filter(str.isdigit, login_data.phone.strip()))
    if not clean_phone:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid registered phone number.",
        )

    # Match last 10 digits or exact phone
    search_term = clean_phone[-10:] if len(clean_phone) >= 10 else clean_phone
    customer = (
        db.query(Customer)
        .filter(Customer.phone.endswith(search_term), Customer.status == "active")
        .first()
    )

    if not customer:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No active resident found with this phone number. Please contact your PG manager.",
        )

    # Determine expected PIN
    expected_pin = customer.portal_pin
    if not expected_pin:
        # Default to last 4 digits of phone
        phone_digits = "".join(filter(str.isdigit, customer.phone))
        expected_pin = phone_digits[-4:] if len(phone_digits) >= 4 else "1234"

    # If pin is provided, verify it
    if login_data.pin is not None and login_data.pin.strip():
        if login_data.pin.strip() != expected_pin:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid PIN. (Default PIN is the last 4 digits of your phone number)",
            )

    token_payload = {
        "sub": str(customer.id),
        "role": "tenant",
        "phone": customer.phone,
        "name": customer.name,
        "pg_id": customer.pg_id,
    }
    access_token = create_access_token(data=token_payload)
    expires_in_seconds = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60

    pg = customer.pg
    return TenantTokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in_seconds,
        tenant={
            "id": customer.id,
            "name": customer.name,
            "phone": customer.phone,
            "room_no": customer.room_no,
            "bed_no": customer.bed_no,
            "pg_name": pg.name if pg else "PG Accommodation",
        },
    )


@router.get("/me", response_model=TenantProfileResponse)
def get_tenant_profile(current_tenant: Customer = Depends(get_current_tenant)):
    """
    Retrieve profile details, room allocation, and PG contact info for the logged-in resident.
    """
    pg = current_tenant.pg
    return TenantProfileResponse(
        id=current_tenant.id,
        name=current_tenant.name,
        phone=current_tenant.phone,
        email=current_tenant.email,
        room_no=current_tenant.room_no,
        bed_no=current_tenant.bed_no,
        joining_date=current_tenant.joining_date,
        monthly_rent=current_tenant.monthly_rent,
        security_deposit=current_tenant.security_deposit,
        status=current_tenant.status,
        pg_id=current_tenant.pg_id,
        pg_name=pg.name if pg else "PG Accommodation",
        pg_city=pg.city if pg else None,
        pg_address=pg.address if pg else None,
        pg_contact=pg.contact_number if pg else None,
    )


@router.get("/dues", response_model=TenantDuesResponse)
def get_tenant_dues(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Calculate and retrieve current billing month rent dues and dynamic UPI payment details.
    """
    billing_month = date.today().strftime("%Y-%m")
    paid_payments = (
        db.query(Payment)
        .filter(
            Payment.customer_id == current_tenant.id,
            Payment.billing_month == billing_month,
            Payment.status == "paid",
        )
        .all()
    )
    amount_paid = sum(p.amount_paid for p in paid_payments)
    balance_due = max(0.0, current_tenant.monthly_rent - amount_paid)

    if balance_due == 0.0:
        pay_status = "paid"
    elif amount_paid > 0.0:
        pay_status = "partial"
    else:
        pay_status = "unpaid"

    pg_name = current_tenant.pg.name if current_tenant.pg else "PG Manager"
    clean_pg_name = "".join(filter(str.isalnum, pg_name.lower()))
    upi_id = f"{clean_pg_name}.rent@upi"
    upi_uri = (
        f"upi://pay?pa={upi_id}"
        f"&pn={quote(pg_name)}"
        f"&am={balance_due}"
        f"&cu=INR"
        f"&tn={quote(f'Rent {billing_month} - {current_tenant.name}')}"
    )
    qr_data_url = f"https://api.qrserver.com/v1/create-qr-code/?size=250x250&margin=4&data={quote(upi_uri)}"

    return TenantDuesResponse(
        billing_month=billing_month,
        monthly_rent=current_tenant.monthly_rent,
        amount_paid=amount_paid,
        balance_due=balance_due,
        status=pay_status,
        upi_id=upi_id,
        upi_name=pg_name,
        upi_qr_data_url=qr_data_url,
    )


@router.get("/payments", response_model=List[TenantPaymentItem])
def list_tenant_payments(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    List all rent payment transactions and receipts for the logged-in resident.
    """
    payments = (
        db.query(Payment)
        .filter(Payment.customer_id == current_tenant.id)
        .order_by(Payment.payment_date.desc(), Payment.id.desc())
        .all()
    )
    return [
        TenantPaymentItem(
            id=p.id,
            receipt_number=p.receipt_number,
            amount_paid=p.amount_paid,
            payment_date=p.payment_date,
            payment_mode=p.payment_mode,
            payment_status=p.status,
            notes=p.notes,
        )
        for p in payments
    ]


@router.get("/payments/{payment_id}/receipt", response_model=TenantReceiptResponse)
def get_tenant_receipt(
    payment_id: int,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Retrieve full printable receipt for a specific payment made by this resident.
    """
    payment = (
        db.query(Payment)
        .filter(Payment.id == payment_id, Payment.customer_id == current_tenant.id)
        .first()
    )
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Receipt not found or unauthorized.",
        )

    pg = current_tenant.pg
    return TenantReceiptResponse(
        receipt_number=payment.receipt_number,
        payment_date=payment.payment_date,
        billing_month=payment.billing_month,
        amount_paid=payment.amount_paid,
        total_due=payment.total_due,
        balance_due=payment.balance_due,
        payment_mode=payment.payment_mode,
        transaction_reference=payment.transaction_reference,
        status=payment.status,
        notes=payment.notes,
        customer={
            "id": current_tenant.id,
            "name": current_tenant.name,
            "phone": current_tenant.phone,
            "email": current_tenant.email,
            "room_no": current_tenant.room_no,
            "bed_no": current_tenant.bed_no,
        },
        property={
            "id": pg.id if pg else 0,
            "name": pg.name if pg else "PG Accommodation",
            "city": pg.city if pg else None,
            "address": pg.address if pg else None,
            "contact_number": pg.contact_number if pg else None,
        },
    )


@router.get("/notices")
def list_tenant_notices(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Retrieve notice board circulars published for this resident's property or global announcements.
    """
    notices = (
        db.query(Notice)
        .filter((Notice.pg_id == current_tenant.pg_id) | (Notice.pg_id.is_(None)))
        .order_by(Notice.is_pinned.desc(), Notice.created_at.desc())
        .all()
    )
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "category": n.category,
            "priority": n.priority,
            "is_pinned": n.is_pinned,
            "pg_name": n.pg.name if n.pg else "All Properties",
            "created_at": n.created_at.isoformat(),
        }
        for n in notices
    ]


@router.get("/complaints", response_model=List[TenantComplaintItem])
def list_tenant_complaints(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Retrieve maintenance tickets raised by this resident or logged for their assigned room.
    """
    complaints = (
        db.query(Complaint)
        .filter(
            (Complaint.customer_id == current_tenant.id)
            | (
                (Complaint.pg_id == current_tenant.pg_id)
                & (Complaint.room_no == current_tenant.room_no)
            )
        )
        .order_by(Complaint.created_at.desc())
        .all()
    )
    return complaints


@router.post("/complaints", response_model=TenantComplaintItem, status_code=status.HTTP_201_CREATED)
def lodge_tenant_complaint(
    payload: TenantComplaintCreate,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Allows a tenant to lodge a maintenance request or report an issue in their room.
    """
    complaint = Complaint(
        pg_id=current_tenant.pg_id,
        customer_id=current_tenant.id,
        room_no=current_tenant.room_no,
        category=payload.category,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        priority=payload.priority,
        status="Open",
        created_at=datetime.utcnow(),
    )
    db.add(complaint)
    db.commit()
    db.refresh(complaint)

    return complaint


@router.put("/change-pin")
def change_tenant_pin(
    payload: TenantChangePinRequest,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Update resident's 4-digit portal access PIN.
    """
    expected_pin = current_tenant.portal_pin
    if not expected_pin:
        phone_digits = "".join(filter(str.isdigit, current_tenant.phone))
        expected_pin = phone_digits[-4:] if len(phone_digits) >= 4 else "1234"

    if payload.old_pin.strip() != expected_pin:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current PIN is incorrect.",
        )

    new_pin = payload.new_pin.strip()
    if len(new_pin) < 4:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New PIN must be at least 4 digits.",
        )

    current_tenant.portal_pin = new_pin
    db.commit()

    return {"message": "Portal PIN updated successfully."}
