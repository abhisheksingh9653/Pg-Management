from datetime import date, datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.complaint import Complaint
from app.models.customer import Customer
from app.models.notice import Notice
from app.models.payment import Payment
from app.models.room import Room
from app.schemas.tenant import (
    TenantChangePinRequest,
    TenantComplaintCreate,
    TenantComplaintItem,
    TenantDuesResponse,
    TenantLoginRequest,
    TenantPaymentItem,
    TenantProfileResponse,
    TenantReceiptResponse,
    TenantRoomResponse,
    TenantTokenResponse,
)
from app.utils.deps import get_current_tenant
from app.utils.security import create_access_token

router = APIRouter(prefix="/tenant", tags=["Tenant Portal"])

DEFAULT_RENT_DUE_DAY = 5


def _expected_pin(customer: Customer) -> str:
    if customer.portal_pin and customer.portal_pin.strip():
        return customer.portal_pin.strip()
    digits = "".join(filter(str.isdigit, customer.phone or ""))
    return digits[-4:] if len(digits) >= 4 else "1234"


@router.post("/login", response_model=TenantTokenResponse)
def tenant_login(login_data: TenantLoginRequest, db: Session = Depends(get_db)):
    """Authenticate tenant using registered mobile number and PIN."""
    clean_phone = "".join(filter(str.isdigit, login_data.phone.strip()))
    if len(clean_phone) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a valid 10-digit registered mobile number.",
        )

    search_term = clean_phone[-10:]
    customer = (
        db.query(Customer)
        .filter(Customer.phone.endswith(search_term), Customer.status.in_(["active", "vacated"]))
        .first()
    )
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid mobile number or PIN.",
        )

    if login_data.pin.strip() != _expected_pin(customer):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid mobile number or PIN. (Default PIN is the last 4 digits of your phone number.)",
        )

    token = create_access_token(
        data={
            "sub": str(customer.id),
            "role": "tenant",
            "phone": customer.phone,
            "name": customer.name,
            "pg_id": customer.pg_id,
        }
    )
    pg = customer.pg
    return TenantTokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        tenant={
            "id": customer.id,
            "name": customer.name,
            "phone": customer.phone,
            "room_no": customer.room_no,
            "bed_no": customer.bed_no,
            "pg_name": pg.name if pg else "PG",
        },
    )


@router.get("/me", response_model=TenantProfileResponse)
def get_tenant_profile(current_tenant: Customer = Depends(get_current_tenant)):
    """Retrieve logged-in tenant profile and PG owner contact details."""
    pg = current_tenant.pg
    owner = pg.owner if pg else None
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
        owner_name=owner.username if owner else None,
        owner_email=owner.email if owner else None,
    )


@router.get("/room", response_model=TenantRoomResponse)
def get_tenant_room(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Retrieve only the logged-in tenant's own room details (no other residents' info)."""
    pg = current_tenant.pg
    room = (
        db.query(Room)
        .filter(Room.pg_id == current_tenant.pg_id, Room.room_number == current_tenant.room_no)
        .first()
    )
    return TenantRoomResponse(
        pg_name=pg.name if pg else "PG Accommodation",
        pg_address=pg.address if pg else None,
        pg_city=pg.city if pg else None,
        pg_contact=pg.contact_number if pg else None,
        room_no=current_tenant.room_no,
        bed_no=current_tenant.bed_no,
        floor=room.floor if room else None,
        sharing_type=room.sharing_type if room else None,
        monthly_rent=current_tenant.monthly_rent,
        security_deposit=current_tenant.security_deposit,
        joining_date=current_tenant.joining_date,
    )


@router.get("/dues", response_model=TenantDuesResponse)
def get_tenant_dues(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Calculate current billing month rent, paid amount (including partial), and balance."""
    today = date.today()
    billing_month = today.strftime("%Y-%m")
    due_date_obj = date(today.year, today.month, DEFAULT_RENT_DUE_DAY)

    payments = (
        db.query(Payment)
        .filter(
            Payment.customer_id == current_tenant.id,
            Payment.billing_month == billing_month,
        )
        .all()
    )
    amount_paid = round(sum(p.amount_paid for p in payments), 2)
    balance_due = round(max(0.0, (current_tenant.monthly_rent or 0.0) - amount_paid), 2)

    if balance_due == 0.0:
        pay_status = "paid"
    elif amount_paid > 0.0:
        pay_status = "partial"
    elif today > due_date_obj:
        pay_status = "overdue"
    else:
        pay_status = "pending"

    pg_name = current_tenant.pg.name if current_tenant.pg else "PG"
    clean_pg_name = "".join(filter(str.isalnum, pg_name.lower())) or "pg"
    upi_id = f"{clean_pg_name}.rent@upi"

    return TenantDuesResponse(
        billing_month=billing_month,
        monthly_rent=round(current_tenant.monthly_rent or 0.0, 2),
        amount_paid=amount_paid,
        balance_due=balance_due,
        due_date=due_date_obj.isoformat(),
        status=pay_status,
        upi_id=upi_id,
        upi_name=pg_name,
    )


@router.get("/payments", response_model=List[TenantPaymentItem])
def list_tenant_payments(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """List only the logged-in tenant's payment history."""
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
            billing_month=p.billing_month,
            amount_paid=p.amount_paid,
            total_due=p.total_due,
            payment_date=p.payment_date,
            payment_mode=p.payment_mode,
            payment_status=p.status,
            transaction_reference=p.transaction_reference,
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
    """Retrieve printable receipt for a payment owned by this tenant."""
    payment = (
        db.query(Payment)
        .filter(Payment.id == payment_id, Payment.customer_id == current_tenant.id)
        .first()
    )
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Receipt not found.",
        )

    pg = current_tenant.pg
    balance = round(max(0.0, (payment.total_due or 0.0) - (payment.amount_paid or 0.0)), 2)

    return TenantReceiptResponse(
        receipt_number=payment.receipt_number,
        payment_date=payment.payment_date,
        billing_month=payment.billing_month,
        amount_paid=payment.amount_paid,
        total_due=payment.total_due or 0.0,
        balance_due=balance,
        payment_mode=payment.payment_mode,
        transaction_reference=payment.transaction_reference,
        status=payment.status,
        notes=payment.notes,
        customer={
            "id": current_tenant.id,
            "name": current_tenant.name,
            "phone": current_tenant.phone,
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
    """Retrieve PG notices for this tenant's property or all properties."""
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
    """List only complaints raised by this tenant (prevents viewing roommates' complaints)."""
    return (
        db.query(Complaint)
        .filter(Complaint.customer_id == current_tenant.id)
        .order_by(Complaint.created_at.desc())
        .all()
    )


@router.post("/complaints", response_model=TenantComplaintItem, status_code=status.HTTP_201_CREATED)
def lodge_tenant_complaint(
    payload: TenantComplaintCreate,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Raise a new complaint for the tenant's assigned room."""
    complaint = Complaint(
        pg_id=current_tenant.pg_id,
        customer_id=current_tenant.id,
        room_no=current_tenant.room_no,
        category=payload.category.strip(),
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        priority=payload.priority.strip(),
        status="Open",
        created_at=datetime.now(timezone.utc),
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
    """Change the tenant's portal login PIN."""
    if payload.old_pin.strip() != _expected_pin(current_tenant):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current PIN is incorrect.",
        )
    new_pin = payload.new_pin.strip()
    if len(new_pin) < 4:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New PIN must be at least 4 characters.",
        )
    current_tenant.portal_pin = new_pin
    db.commit()
    return {"message": "PIN updated successfully."}
