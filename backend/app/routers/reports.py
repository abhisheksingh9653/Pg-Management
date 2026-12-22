import csv
import io
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.complaint import Complaint
from app.models.customer import Customer
from app.models.expense import Expense
from app.models.payment import Payment
from app.models.pg import PG
from app.models.room import Room
from app.models.user import User
from app.utils.deps import get_current_user

router = APIRouter(prefix="/reports", tags=["Dashboard Overview"])


@router.get("/overview")
def get_dashboard_overview(
    billing_month: Optional[str] = Query(None, description="Month in YYYY-MM format"),
    pg_id: Optional[int] = Query(None, description="Optional PG property ID filter"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns essential owner dashboard numbers in a single fast call:
    total rooms, total/occupied/available beds, monthly rent collected,
    accurate per-tenant pending rent, pending complaints, and recent payments.
    """
    target_month = (
        billing_month.strip()
        if billing_month and billing_month.strip()
        else datetime.now().strftime("%Y-%m")
    )

    pg_query = db.query(PG).filter(PG.owner_id == current_user.id)
    if pg_id is not None:
        pg_query = pg_query.filter(PG.id == pg_id)
    pgs = pg_query.all()
    pg_ids = [p.id for p in pgs]

    if not pg_ids:
        return {
            "billing_month": target_month,
            "properties": {"total": 0, "active": 0},
            "rooms": {"total_rooms": 0, "total_beds": 0, "occupied_beds": 0, "available_beds": 0},
            "residents": {"total": 0, "active": 0, "vacated": 0},
            "complaints": {"pending": 0},
            "financials": {
                "expected_monthly_rent": 0.0,
                "collected_this_month": 0.0,
                "pending_this_month": 0.0,
                "total_deposit_held": 0.0,
                "total_expenses_this_month": 0.0,
                "all_time_collected": 0.0,
                "collection_rate_percent": 0.0,
                "net_profit_this_month": 0.0,
                "profit_margin_percent": 0.0,
            },
            "recent_payments": [],
            "recent_checkins": [],
        }

    # Rooms & Beds
    rooms = db.query(Room).filter(Room.pg_id.in_(pg_ids)).all()
    customers = db.query(Customer).filter(Customer.pg_id.in_(pg_ids)).all()
    active_customers = [c for c in customers if c.status == "active"]

    configured_keys = {(r.pg_id, r.room_number.strip().lower()) for r in rooms}
    extra_room_counts = {}
    for c in active_customers:
        key = (c.pg_id, c.room_no.strip().lower())
        if key not in configured_keys:
            extra_room_counts[key] = extra_room_counts.get(key, 0) + 1

    total_rooms = len(rooms) + len(extra_room_counts)
    total_beds = sum(r.sharing_type for r in rooms) + sum(extra_room_counts.values())
    occupied_beds = len(active_customers)
    available_beds = max(0, total_beds - occupied_beds)

    # Monthly payments grouped by customer (prevents overpayment from masking another tenant's due)
    month_payments = (
        db.query(Payment)
        .join(Customer, Payment.customer_id == Customer.id)
        .filter(Customer.pg_id.in_(pg_ids), Payment.billing_month == target_month)
        .all()
    )
    paid_by_customer = {}
    for p in month_payments:
        paid_by_customer[p.customer_id] = paid_by_customer.get(p.customer_id, 0.0) + p.amount_paid

    expected_monthly_rent = sum(c.monthly_rent or 0.0 for c in active_customers)
    collected_month = sum(p.amount_paid for p in month_payments)
    pending_dues_month = sum(
        max(0.0, (c.monthly_rent or 0.0) - paid_by_customer.get(c.id, 0.0))
        for c in active_customers
    )
    total_deposit_held = sum(c.security_deposit or 0.0 for c in active_customers)
    collection_rate = (
        round(min(100.0, (collected_month / expected_monthly_rent) * 100), 1)
        if expected_monthly_rent > 0
        else 100.0
    )

    all_time_collected = (
        db.query(func.sum(Payment.amount_paid))
        .join(Customer, Payment.customer_id == Customer.id)
        .filter(Customer.pg_id.in_(pg_ids))
        .scalar()
        or 0.0
    )

    # Expenses
    exp_query = db.query(Expense).filter(
        Expense.owner_id == current_user.id,
        Expense.billing_month == target_month,
    )
    if pg_id is not None:
        exp_query = exp_query.filter(Expense.pg_id == pg_id)
    total_expenses_month = sum(e.amount for e in exp_query.all())
    net_profit_month = round(collected_month - total_expenses_month, 2)
    profit_margin_percent = (
        round((net_profit_month / collected_month) * 100, 1)
        if collected_month > 0
        else 0.0
    )

    # Pending complaints (DB stores 'Open' or 'Pending')
    pending_complaints = (
        db.query(Complaint)
        .filter(
            Complaint.pg_id.in_(pg_ids),
            func.lower(Complaint.status).in_(["open", "pending", "in progress"]),
        )
        .count()
    )

    recent_payments = (
        db.query(Payment)
        .join(Customer, Payment.customer_id == Customer.id)
        .filter(Customer.pg_id.in_(pg_ids))
        .order_by(Payment.payment_date.desc(), Payment.id.desc())
        .limit(5)
        .all()
    )
    recent_checkins = (
        db.query(Customer)
        .filter(Customer.pg_id.in_(pg_ids))
        .order_by(Customer.joining_date.desc(), Customer.id.desc())
        .limit(5)
        .all()
    )

    return {
        "billing_month": target_month,
        "properties": {
            "total": len(pgs),
            "active": sum(1 for p in pgs if p.status == "active"),
        },
        "rooms": {
            "total_rooms": total_rooms,
            "total_beds": total_beds,
            "occupied_beds": occupied_beds,
            "available_beds": available_beds,
        },
        "residents": {
            "total": len(customers),
            "active": occupied_beds,
            "vacated": sum(1 for c in customers if c.status == "vacated"),
        },
        "complaints": {
            "pending": pending_complaints,
        },
        "financials": {
            "expected_monthly_rent": round(expected_monthly_rent, 2),
            "collected_this_month": round(collected_month, 2),
            "pending_this_month": round(pending_dues_month, 2),
            "collection_rate_percent": collection_rate,
            "all_time_collected": round(all_time_collected, 2),
            "total_deposit_held": round(total_deposit_held, 2),
            "total_expenses_this_month": round(total_expenses_month, 2),
            "net_profit_this_month": net_profit_month,
            "profit_margin_percent": profit_margin_percent,
        },
        "recent_payments": [
            {
                "id": p.id,
                "receipt_number": p.receipt_number,
                "resident_name": p.customer.name if p.customer else "Unknown",
                "pg_name": p.customer.pg.name if p.customer and p.customer.pg else "",
                "room_no": p.customer.room_no if p.customer else "",
                "amount": p.amount_paid,
                "payment_date": p.payment_date.isoformat(),
                "status": p.status,
                "payment_mode": p.payment_mode,
            }
            for p in recent_payments
        ],
        "recent_checkins": [
            {
                "id": c.id,
                "name": c.name,
                "pg_name": c.pg.name if c.pg else "",
                "room_no": c.room_no,
                "joining_date": c.joining_date.isoformat(),
                "status": c.status,
            }
            for c in recent_checkins
        ],
    }


@router.get("/export/payments")
def export_payments_csv(
    billing_month: Optional[str] = Query(None),
    pg_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Payment)
        .join(Customer, Payment.customer_id == Customer.id)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
    )
    if pg_id is not None:
        query = query.filter(Customer.pg_id == pg_id)
    if billing_month and billing_month.strip():
        query = query.filter(Payment.billing_month == billing_month.strip())

    payments = query.order_by(Payment.payment_date.desc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Receipt No", "Date", "Month", "Tenant", "PG", "Room", "Paid (INR)", "Due (INR)", "Mode", "Status", "Ref"])
    for p in payments:
        cust = p.customer
        pg = cust.pg if cust else None
        writer.writerow([
            p.receipt_number,
            p.payment_date.isoformat() if p.payment_date else "",
            p.billing_month,
            cust.name if cust else "",
            pg.name if pg else "",
            cust.room_no if cust else "",
            p.amount_paid,
            p.total_due,
            p.payment_mode,
            p.status,
            p.transaction_reference or "",
        ])
    output.seek(0)
    filename = f"payments_{datetime.now().strftime('%Y%m%d')}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
