from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.customer import Customer
from app.models.payment import Payment
from app.models.pg import PG
from app.models.user import User
from app.schemas.payment import (
    PaymentCreate,
    PaymentResponse,
    PaymentStatsResponse,
    PaymentUpdate,
    PendingDueResponse,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/payments", tags=["Payments"])


def get_user_payment(payment_id: int, user_id: int, db: Session) -> Payment:
    """Helper to fetch a payment verifying the associated PG belongs to the user."""
    payment = (
        db.query(Payment)
        .join(Customer, Payment.customer_id == Customer.id)
        .join(PG, Customer.pg_id == PG.id)
        .filter(Payment.id == payment_id, PG.owner_id == user_id)
        .first()
    )
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment record not found or unauthorized.",
        )
    return payment


def generate_receipt_number(billing_month: str, db: Session) -> str:
    """Generates a structured, unique receipt number e.g. REC-202610-0001."""
    clean_m = billing_month.replace("-", "")
    prefix = f"REC-{clean_m}-"
    count = db.query(Payment).filter(Payment.receipt_number.like(f"{prefix}%")).count()
    seq = count + 1

    while True:
        candidate = f"{prefix}{seq:04d}"
        exists = db.query(Payment).filter(Payment.receipt_number == candidate).first()
        if not exists:
            return candidate
        seq += 1


def compute_status(amount_paid: float, total_due: float) -> str:
    """Computes payment status: 'paid', 'partial', or 'unpaid'."""
    if total_due <= 0:
        return "paid" if amount_paid > 0 else "unpaid"
    if amount_paid >= total_due:
        return "paid"
    elif amount_paid > 0:
        return "partial"
    return "unpaid"


def to_payment_response(payment: Payment) -> PaymentResponse:
    customer = payment.customer
    pg = customer.pg if customer else None

    return PaymentResponse(
        id=payment.id,
        customer_id=payment.customer_id,
        customer_name=customer.name if customer else "Unknown",
        customer_phone=customer.phone if customer else "",
        pg_id=customer.pg_id if customer else None,
        pg_name=pg.name if pg else None,
        room_no=customer.room_no if customer else "",
        amount_paid=payment.amount_paid,
        total_due=payment.total_due,
        billing_month=payment.billing_month,
        payment_date=payment.payment_date,
        payment_mode=payment.payment_mode,
        status=payment.status,
        receipt_number=payment.receipt_number,
        transaction_reference=payment.transaction_reference,
        notes=payment.notes,
        created_at=payment.created_at,
    )


@router.get("", response_model=List[PaymentResponse])
def list_payments(
    pg_id: Optional[int] = Query(None, description="Filter by PG property ID"),
    customer_id: Optional[int] = Query(None, description="Filter by customer ID"),
    billing_month: Optional[str] = Query(None, description="Filter by billing month (YYYY-MM)"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (paid/partial/unpaid)"),
    payment_mode: Optional[str] = Query(None, description="Filter by payment mode (UPI/Cash/etc)"),
    search: Optional[str] = Query(None, description="Search by resident name, receipt, or room"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List all recorded payments across the logged-in user's properties.
    Supports filtering by month, property, resident, and payment status.
    """
    query = (
        db.query(Payment)
        .join(Customer, Payment.customer_id == Customer.id)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
    )

    if pg_id is not None:
        query = query.filter(Customer.pg_id == pg_id)

    if customer_id is not None:
        query = query.filter(Payment.customer_id == customer_id)

    if billing_month and billing_month.strip():
        query = query.filter(Payment.billing_month == billing_month.strip())

    if status_filter and status_filter.strip().lower() in {"paid", "partial", "unpaid"}:
        query = query.filter(Payment.status == status_filter.strip().lower())

    if payment_mode and payment_mode.strip():
        query = query.filter(Payment.payment_mode == payment_mode.strip())

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(Payment.receipt_number).like(term),
                func.lower(Payment.transaction_reference).like(term),
                func.lower(Customer.name).like(term),
                func.lower(Customer.room_no).like(term),
            )
        )

    payments = query.order_by(Payment.payment_date.desc(), Payment.id.desc()).all()
    return [to_payment_response(p) for p in payments]


@router.get("/stats", response_model=PaymentStatsResponse)
def get_payment_stats(
    billing_month: Optional[str] = Query(None, description="Month in YYYY-MM format"),
    pg_id: Optional[int] = Query(None, description="Optional property ID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Financial summary metrics: collected this month, all-time collections, outstanding dues, transaction counts.
    """
    target_month = billing_month.strip() if billing_month and billing_month.strip() else datetime.now().strftime("%Y-%m")

    # All-time collection query
    all_time_query = (
        db.query(func.sum(Payment.amount_paid))
        .join(Customer, Payment.customer_id == Customer.id)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
    )
    if pg_id is not None:
        all_time_query = all_time_query.filter(Customer.pg_id == pg_id)
    total_all_time = all_time_query.scalar() or 0.0

    # Monthly collection query
    month_query = (
        db.query(func.sum(Payment.amount_paid), func.count(Payment.id))
        .join(Customer, Payment.customer_id == Customer.id)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id, Payment.billing_month == target_month)
    )
    if pg_id is not None:
        month_query = month_query.filter(Customer.pg_id == pg_id)
    month_sum, month_count = month_query.first() or (0.0, 0)
    month_sum = month_sum or 0.0
    month_count = month_count or 0

    # Outstanding dues for active residents for this month
    cust_query = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id, Customer.status == "active")
    )
    if pg_id is not None:
        cust_query = cust_query.filter(Customer.pg_id == pg_id)
    active_custs = cust_query.all()

    total_pending = 0.0
    pending_residents = 0

    for c in active_custs:
        # Sum paid by this customer in target_month
        paid_for_month = (
            db.query(func.sum(Payment.amount_paid))
            .filter(Payment.customer_id == c.id, Payment.billing_month == target_month)
            .scalar()
            or 0.0
        )
        if paid_for_month < c.monthly_rent:
            total_pending += (c.monthly_rent - paid_for_month)
            pending_residents += 1

    return PaymentStatsResponse(
        total_collected_month=round(month_sum, 2),
        total_collected_all_time=round(total_all_time, 2),
        total_pending_dues=round(total_pending, 2),
        paid_transactions_count=month_count,
        pending_residents_count=pending_residents,
    )


@router.get("/pending-dues", response_model=List[PendingDueResponse])
def get_pending_dues(
    billing_month: Optional[str] = Query(None, description="Month in YYYY-MM format"),
    pg_id: Optional[int] = Query(None, description="Optional property ID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List of active residents who have unpaid or partially paid rent for the specified billing month.
    """
    target_month = billing_month.strip() if billing_month and billing_month.strip() else datetime.now().strftime("%Y-%m")

    cust_query = (
        db.query(Customer, PG.name.label("pg_name"))
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id, Customer.status == "active")
    )
    if pg_id is not None:
        cust_query = cust_query.filter(Customer.pg_id == pg_id)

    customers_with_pg = cust_query.all()
    results = []

    today = datetime.now().date()
    try:
        year_s, month_s = target_month.split("-")
        due_date_obj = today.replace(year=int(year_s), month=int(month_s), day=5)
    except Exception:
        due_date_obj = today

    for cust, pg_name in customers_with_pg:
        paid_amount = (
            db.query(func.sum(Payment.amount_paid))
            .filter(Payment.customer_id == cust.id, Payment.billing_month == target_month)
            .scalar()
            or 0.0
        )
        balance = cust.monthly_rent - paid_amount
        if balance > 0:
            if paid_amount > 0:
                status_label = "partial"
            elif today > due_date_obj:
                status_label = "overdue"
            else:
                status_label = "pending"
            results.append(
                PendingDueResponse(
                    customer_id=cust.id,
                    customer_name=cust.name,
                    customer_phone=cust.phone,
                    pg_id=cust.pg_id,
                    pg_name=pg_name,
                    room_no=cust.room_no,
                    monthly_rent=cust.monthly_rent,
                    billing_month=target_month,
                    amount_paid=round(paid_amount, 2),
                    balance_due=round(balance, 2),
                    status=status_label,
                )
            )

    return results


@router.post("", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
def record_payment(
    payment_data: PaymentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Record a new rent payment and generate a unique receipt.
    """
    customer = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(Customer.id == payment_data.customer_id, PG.owner_id == current_user.id)
        .first()
    )
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resident not found or unauthorized.",
        )

    # Use customer's monthly rent as total_due if not explicitly supplied
    due = payment_data.total_due if payment_data.total_due is not None else customer.monthly_rent
    payment_status = compute_status(payment_data.amount_paid, due)
    receipt_no = generate_receipt_number(payment_data.billing_month, db)

    new_payment = Payment(
        customer_id=customer.id,
        amount_paid=payment_data.amount_paid,
        total_due=due,
        billing_month=payment_data.billing_month,
        payment_date=payment_data.payment_date,
        payment_mode=payment_data.payment_mode,
        status=payment_status,
        receipt_number=receipt_no,
        transaction_reference=payment_data.transaction_reference.strip() if payment_data.transaction_reference else None,
        notes=payment_data.notes.strip() if payment_data.notes else None,
    )

    db.add(new_payment)
    db.commit()
    db.refresh(new_payment)

    return to_payment_response(new_payment)


@router.get("/{payment_id}", response_model=PaymentResponse)
def get_payment(
    payment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieve details of a specific payment.
    """
    payment = get_user_payment(payment_id, current_user.id, db)
    return to_payment_response(payment)


@router.get("/{payment_id}/receipt")
def get_receipt_data(
    payment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns printable/exportable receipt data including property details and customer info.
    """
    payment = get_user_payment(payment_id, current_user.id, db)
    customer = payment.customer
    pg = customer.pg

    return {
        "receipt_number": payment.receipt_number,
        "payment_date": payment.payment_date.isoformat(),
        "billing_month": payment.billing_month,
        "amount_paid": payment.amount_paid,
        "total_due": payment.total_due,
        "balance_remaining": max(0.0, round(payment.total_due - payment.amount_paid, 2)),
        "payment_mode": payment.payment_mode,
        "status": payment.status,
        "transaction_reference": payment.transaction_reference,
        "notes": payment.notes,
        "customer": {
            "id": customer.id,
            "name": customer.name,
            "phone": customer.phone,
            "room_no": customer.room_no,
            "bed_no": customer.bed_no,
        },
        "property": {
            "id": pg.id,
            "name": pg.name,
            "city": pg.city,
            "address": pg.address,
            "contact_number": pg.contact_number,
        },
        "landlord": {
            "name": current_user.username,
            "email": current_user.email,
        },
    }


@router.put("/{payment_id}", response_model=PaymentResponse)
def update_payment(
    payment_id: int,
    payment_update: PaymentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Update payment details and re-evaluate status.
    """
    payment = get_user_payment(payment_id, current_user.id, db)

    if payment_update.amount_paid is not None:
        payment.amount_paid = payment_update.amount_paid

    if payment_update.total_due is not None:
        payment.total_due = payment_update.total_due

    if payment_update.billing_month is not None:
        payment.billing_month = payment_update.billing_month

    if payment_update.payment_date is not None:
        payment.payment_date = payment_update.payment_date

    if payment_update.payment_mode is not None:
        payment.payment_mode = payment_update.payment_mode

    if payment_update.transaction_reference is not None:
        payment.transaction_reference = payment_update.transaction_reference.strip() if payment_update.transaction_reference else None

    if payment_update.notes is not None:
        payment.notes = payment_update.notes.strip() if payment_update.notes else None

    # Re-calculate status
    payment.status = compute_status(payment.amount_paid, payment.total_due)

    db.commit()
    db.refresh(payment)

    return to_payment_response(payment)


@router.delete("/{payment_id}")
def delete_payment(
    payment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Delete a payment transaction record.
    """
    payment = get_user_payment(payment_id, current_user.id, db)
    db.delete(payment)
    db.commit()

    return {"message": "Payment record deleted successfully"}
