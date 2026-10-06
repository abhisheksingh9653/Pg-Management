import csv
import io
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.customer import Customer
from app.models.expense import Expense
from app.models.payment import Payment
from app.models.pg import PG
from app.models.user import User
from app.utils.deps import get_current_user

router = APIRouter(prefix="/reports", tags=["Reports & Analytics"])


@router.get("/overview")
def get_analytics_overview(
    billing_month: Optional[str] = Query(None, description="Month in YYYY-MM format"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns high-level business intelligence KPIs for the owner:
    occupancy counts, revenue metrics, collection efficiency rate, and recent activity.
    """
    target_month = (
        billing_month.strip()
        if billing_month and billing_month.strip()
        else datetime.now().strftime("%Y-%m")
    )

    # 1. Properties
    pgs = db.query(PG).filter(PG.owner_id == current_user.id).all()
    total_pgs = len(pgs)
    active_pgs = sum(1 for p in pgs if p.status == "active")

    # 2. Customers
    customers = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
        .all()
    )
    total_customers = len(customers)
    active_customers = sum(1 for c in customers if c.status == "active")
    vacated_customers = sum(1 for c in customers if c.status == "vacated")

    # 3. Monthly Financials
    expected_monthly_rent = sum(c.monthly_rent for c in customers if c.status == "active")
    total_deposit_held = sum(c.security_deposit for c in customers if c.status == "active")

    # Payments in target_month
    month_payments = (
        db.query(Payment)
        .join(Customer, Payment.customer_id == Customer.id)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id, Payment.billing_month == target_month)
        .all()
    )
    collected_month = sum(p.amount_paid for p in month_payments)

    # Pending dues calculation
    pending_dues_month = max(0.0, expected_monthly_rent - collected_month)
    collection_rate = (
        round((collected_month / expected_monthly_rent * 100), 1)
        if expected_monthly_rent > 0
        else 100.0
    )

    # All-time collections
    all_time_collected = (
        db.query(func.sum(Payment.amount_paid))
        .join(Customer, Payment.customer_id == Customer.id)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
        .scalar()
        or 0.0
    )

    # 4. Recent activity: Last 5 payments
    recent_payments = (
        db.query(Payment)
        .join(Customer, Payment.customer_id == Customer.id)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
        .order_by(Payment.payment_date.desc(), Payment.id.desc())
        .limit(5)
        .all()
    )
    recent_payments_data = [
        {
            "id": p.id,
            "receipt_number": p.receipt_number,
            "resident_name": p.customer.name if p.customer else "Unknown",
            "pg_name": p.customer.pg.name if p.customer and p.customer.pg else "",
            "amount": p.amount_paid,
            "payment_date": p.payment_date.isoformat(),
            "status": p.status,
            "payment_mode": p.payment_mode,
        }
        for p in recent_payments
    ]

    # Recent activity: Last 5 check-ins
    recent_checkins = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
        .order_by(Customer.joining_date.desc(), Customer.id.desc())
        .limit(5)
        .all()
    )
    recent_checkins_data = [
        {
            "id": c.id,
            "name": c.name,
            "pg_name": c.pg.name if c.pg else "",
            "room_no": c.room_no,
            "joining_date": c.joining_date.isoformat(),
            "status": c.status,
        }
        for c in recent_checkins
    ]

    # 4. Expenses and Net Profitability
    month_expenses = (
        db.query(Expense)
        .filter(Expense.owner_id == current_user.id, Expense.billing_month == target_month)
        .all()
    )
    total_expenses_month = sum(e.amount for e in month_expenses)
    net_profit_month = round(collected_month - total_expenses_month, 2)
    profit_margin_percent = (
        round((net_profit_month / collected_month * 100), 1)
        if collected_month > 0
        else 0.0
    )

    return {
        "billing_month": target_month,
        "properties": {
            "total": total_pgs,
            "active": active_pgs,
        },
        "residents": {
            "total": total_customers,
            "active": active_customers,
            "vacated": vacated_customers,
        },
        "financials": {
            "expected_monthly_rent": round(expected_monthly_rent, 2),
            "collected_this_month": round(collected_month, 2),
            "pending_this_month": round(pending_dues_month, 2),
            "collection_rate_percent": min(100.0, collection_rate),
            "all_time_collected": round(all_time_collected, 2),
            "total_deposit_held": round(total_deposit_held, 2),
            "total_expenses_this_month": round(total_expenses_month, 2),
            "net_profit_this_month": net_profit_month,
            "profit_margin_percent": profit_margin_percent,
        },
        "recent_payments": recent_payments_data,
        "recent_checkins": recent_checkins_data,
    }


@router.get("/export/customers")
def export_customers_csv(
    pg_id: Optional[int] = Query(None, description="Optional PG property ID filter"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Exports all resident records as a formatted CSV file.
    """
    query = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
    )
    if pg_id is not None:
        query = query.filter(Customer.pg_id == pg_id)

    customers = query.order_by(Customer.pg_id.asc(), Customer.room_no.asc()).all()

    output = io.StringIO()
    writer = csv.writer(output)

    # Headers
    writer.writerow([
        "Resident ID",
        "Full Name",
        "Phone Number",
        "Email",
        "Property Name",
        "Room Number",
        "Bed Number",
        "Monthly Rent (INR)",
        "Security Deposit (INR)",
        "Check-in Date",
        "Check-out Date",
        "Status",
        "ID Proof Type",
        "ID Proof Number",
        "Emergency Contact Name",
        "Emergency Contact Phone",
        "Address",
    ])

    for c in customers:
        writer.writerow([
            c.id,
            c.name,
            c.phone,
            c.email or "",
            c.pg.name if c.pg else "",
            c.room_no,
            c.bed_no or "",
            c.monthly_rent,
            c.security_deposit,
            c.joining_date.isoformat() if c.joining_date else "",
            c.leaving_date.isoformat() if c.leaving_date else "",
            c.status,
            c.id_proof_type or "",
            c.id_proof_number or "",
            c.emergency_contact_name or "",
            c.emergency_contact_phone or "",
            c.address or "",
        ])

    output.seek(0)
    filename = f"residents_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/export/payments")
def export_payments_csv(
    billing_month: Optional[str] = Query(None, description="Optional month YYYY-MM filter"),
    pg_id: Optional[int] = Query(None, description="Optional PG property ID filter"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Exports payment transactions and receipts as a formatted CSV file.
    """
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

    # Headers
    writer.writerow([
        "Receipt Number",
        "Payment Date",
        "Billing Month",
        "Resident Name",
        "Property Name",
        "Room Number",
        "Amount Paid (INR)",
        "Total Rent Due (INR)",
        "Payment Mode",
        "Status",
        "Transaction Reference",
        "Notes",
    ])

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
            p.notes or "",
        ])

    output.seek(0)
    filename = f"payments_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/export/pending-dues")
def export_pending_dues_csv(
    billing_month: Optional[str] = Query(None, description="Optional month YYYY-MM"),
    pg_id: Optional[int] = Query(None, description="Optional PG property ID filter"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Exports pending rent balances for active residents as a CSV file.
    """
    target_month = (
        billing_month.strip()
        if billing_month and billing_month.strip()
        else datetime.now().strftime("%Y-%m")
    )

    query = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id, Customer.status == "active")
    )
    if pg_id is not None:
        query = query.filter(Customer.pg_id == pg_id)

    active_customers = query.all()

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Billing Month",
        "Resident Name",
        "Phone Number",
        "Property Name",
        "Room Number",
        "Monthly Rent (INR)",
        "Paid So Far (INR)",
        "Pending Balance (INR)",
        "Status",
    ])

    for cust in active_customers:
        paid = (
            db.query(func.sum(Payment.amount_paid))
            .filter(Payment.customer_id == cust.id, Payment.billing_month == target_month)
            .scalar()
            or 0.0
        )
        balance = cust.monthly_rent - paid
        if balance > 0:
            writer.writerow([
                target_month,
                cust.name,
                cust.phone,
                cust.pg.name if cust.pg else "",
                cust.room_no,
                cust.monthly_rent,
                round(paid, 2),
                round(balance, 2),
                "Partial" if paid > 0 else "Unpaid",
            ])

    output.seek(0)
    filename = f"pending_dues_{target_month}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/export/expenses")
def export_expenses_csv(
    pg_id: Optional[int] = Query(None, description="Optional PG property ID filter"),
    billing_month: Optional[str] = Query(None, description="Optional billing month filter YYYY-MM"),
    category: Optional[str] = Query(None, description="Optional category filter"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Exports operational expenses as a formatted CSV file.
    """
    query = db.query(Expense).filter(Expense.owner_id == current_user.id)
    if pg_id is not None:
        query = query.filter(Expense.pg_id == pg_id)
    if billing_month and billing_month.strip() and billing_month.lower() != "all":
        query = query.filter(Expense.billing_month == billing_month.strip())
    if category and category.strip() and category.lower() != "all":
        query = query.filter(func.lower(Expense.category) == category.strip().lower())

    expenses = query.order_by(Expense.expense_date.desc(), Expense.id.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Expense ID",
        "Property",
        "Title",
        "Category",
        "Amount (INR)",
        "Expense Date",
        "Billing Month",
        "Payment Mode",
        "Reference Number",
        "Notes",
    ])

    for e in expenses:
        writer.writerow([
            e.id,
            e.pg.name if e.pg else "Overhead / Global",
            e.title,
            e.category,
            round(e.amount, 2),
            e.expense_date.isoformat() if e.expense_date else "",
            e.billing_month or "",
            e.payment_mode or "",
            e.reference_number or "",
            e.notes or "",
        ])

    output.seek(0)
    filename = f"expenses_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
