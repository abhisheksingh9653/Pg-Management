import os
import shutil
import uuid
from datetime import date, datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.customer import Customer
from app.models.expense import Expense
from app.models.payment import Payment
from app.models.pg import PG
from app.models.user import User
from app.schemas.expense import (
    CategoryShare,
    ExpenseCreate,
    ExpenseResponse,
    ExpenseStatsResponse,
    ExpenseUpdate,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/expenses", tags=["Property Expenses & Profitability"])


def get_user_expense(expense_id: int, user_id: int, db: Session) -> Expense:
    """Fetch an expense verifying owner matches current user."""
    expense = db.query(Expense).filter(Expense.id == expense_id, Expense.owner_id == user_id).first()
    if not expense:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expense record not found or unauthorized.",
        )
    return expense


def to_expense_response(expense: Expense) -> ExpenseResponse:
    return ExpenseResponse(
        id=expense.id,
        pg_id=expense.pg_id,
        pg_name=expense.pg.name if expense.pg else "Global / Overhead",
        title=expense.title,
        category=expense.category,
        amount=expense.amount,
        expense_date=expense.expense_date,
        billing_month=expense.billing_month,
        payment_mode=expense.payment_mode,
        reference_number=expense.reference_number,
        receipt_document=expense.receipt_document,
        notes=expense.notes,
        created_at=expense.created_at,
    )


@router.get("", response_model=List[ExpenseResponse])
def list_expenses(
    pg_id: Optional[int] = Query(None, description="Filter by PG property"),
    category: Optional[str] = Query(None, description="Filter by category"),
    billing_month: Optional[str] = Query(None, description="Filter by month YYYY-MM"),
    search: Optional[str] = Query(None, description="Search description or reference"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieve all operational expenses logged by the property owner with optional filters.
    """
    query = db.query(Expense).filter(Expense.owner_id == current_user.id)

    if pg_id is not None:
        query = query.filter(Expense.pg_id == pg_id)

    if category and category.strip() and category.lower() != "all":
        query = query.filter(func.lower(Expense.category) == category.strip().lower())

    if billing_month and billing_month.strip() and billing_month.lower() != "all":
        query = query.filter(Expense.billing_month == billing_month.strip())

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(Expense.title).like(term),
                func.lower(Expense.reference_number).like(term),
                func.lower(Expense.notes).like(term),
            )
        )

    expenses = query.order_by(Expense.expense_date.desc(), Expense.id.desc()).all()
    return [to_expense_response(e) for e in expenses]


@router.get("/stats", response_model=ExpenseStatsResponse)
def get_expense_stats(
    billing_month: Optional[str] = Query(None, description="Month in YYYY-MM format"),
    pg_id: Optional[int] = Query(None, description="Filter by specific PG property"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Calculate high-level financial health: monthly expenses, category distribution,
    gross rent collected, net monthly profit, and operating profit margin %.
    """
    target_month = (
        billing_month.strip()
        if billing_month and billing_month.strip() and billing_month.lower() != "all"
        else date.today().strftime("%Y-%m")
    )

    # 1. Total expenses in target month
    exp_month_query = db.query(Expense).filter(
        Expense.owner_id == current_user.id,
        Expense.billing_month == target_month,
    )
    if pg_id is not None:
        exp_month_query = exp_month_query.filter(Expense.pg_id == pg_id)
    month_expenses = exp_month_query.all()
    total_expenses_month = sum(e.amount for e in month_expenses)

    # 2. All-time expenses
    exp_all_query = db.query(Expense).filter(Expense.owner_id == current_user.id)
    if pg_id is not None:
        exp_all_query = exp_all_query.filter(Expense.pg_id == pg_id)
    total_expenses_all_time = sum(e.amount for e in exp_all_query.all())

    # 3. Category Breakdown for target month
    cat_totals = {}
    for e in month_expenses:
        cat_totals[e.category] = cat_totals.get(e.category, 0.0) + e.amount

    breakdown = []
    for cat, amt in sorted(cat_totals.items(), key=lambda item: item[1], reverse=True):
        pct = round((amt / total_expenses_month) * 100, 1) if total_expenses_month > 0 else 0.0
        breakdown.append(CategoryShare(category=cat, amount=round(amt, 2), percent=pct))

    # 4. Gross Rent Collected in target month for net profit calculation
    payment_query = (
        db.query(Payment)
        .join(Customer, Payment.customer_id == Customer.id)
        .join(PG, Customer.pg_id == PG.id)
        .filter(
            PG.owner_id == current_user.id,
            Payment.billing_month == target_month,
            Payment.status == "paid",
        )
    )
    if pg_id is not None:
        payment_query = payment_query.filter(PG.id == pg_id)
    gross_collected = sum(p.amount_paid for p in payment_query.all())

    net_profit = round(gross_collected - total_expenses_month, 2)
    profit_margin = round((net_profit / gross_collected) * 100, 1) if gross_collected > 0 else 0.0

    return ExpenseStatsResponse(
        billing_month=target_month,
        total_expenses_month=round(total_expenses_month, 2),
        total_expenses_all_time=round(total_expenses_all_time, 2),
        gross_collected_month=round(gross_collected, 2),
        net_profit_month=net_profit,
        profit_margin_percent=profit_margin,
        category_breakdown=breakdown,
    )


@router.post("", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
def create_expense(
    payload: ExpenseCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Log a new operational expense (Electricity, Wi-Fi, Food, Maintenance, Salaries, etc.).
    """
    if payload.pg_id is not None and payload.pg_id != 0:
        pg = db.query(PG).filter(PG.id == payload.pg_id, PG.owner_id == current_user.id).first()
        if not pg:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Property not found or unauthorized.",
            )
        assigned_pg_id = payload.pg_id
    else:
        assigned_pg_id = None

    billing_m = payload.billing_month
    if not billing_m:
        billing_m = payload.expense_date.strftime("%Y-%m")

    expense = Expense(
        owner_id=current_user.id,
        pg_id=assigned_pg_id,
        title=payload.title.strip(),
        category=payload.category.strip(),
        amount=round(float(payload.amount), 2),
        expense_date=payload.expense_date,
        billing_month=billing_m,
        payment_mode=payload.payment_mode.strip(),
        reference_number=payload.reference_number.strip() if payload.reference_number else None,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(expense)
    db.commit()
    db.refresh(expense)

    return to_expense_response(expense)


@router.get("/{expense_id}", response_model=ExpenseResponse)
def get_expense(
    expense_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get single expense record.
    """
    expense = get_user_expense(expense_id, current_user.id, db)
    return to_expense_response(expense)


@router.put("/{expense_id}", response_model=ExpenseResponse)
def update_expense(
    expense_id: int,
    payload: ExpenseUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Update an expense record.
    """
    expense = get_user_expense(expense_id, current_user.id, db)

    if payload.pg_id is not None:
        if payload.pg_id == 0:
            expense.pg_id = None
        else:
            pg = db.query(PG).filter(PG.id == payload.pg_id, PG.owner_id == current_user.id).first()
            if not pg:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
            expense.pg_id = payload.pg_id

    if payload.title is not None:
        expense.title = payload.title.strip()
    if payload.category is not None:
        expense.category = payload.category.strip()
    if payload.amount is not None:
        expense.amount = round(float(payload.amount), 2)
    if payload.expense_date is not None:
        expense.expense_date = payload.expense_date
    if payload.billing_month is not None:
        expense.billing_month = payload.billing_month.strip()
    if payload.payment_mode is not None:
        expense.payment_mode = payload.payment_mode.strip()
    if payload.reference_number is not None:
        expense.reference_number = payload.reference_number.strip()
    if payload.notes is not None:
        expense.notes = payload.notes.strip()

    db.commit()
    db.refresh(expense)
    return to_expense_response(expense)


@router.delete("/{expense_id}", status_code=status.HTTP_200_OK)
def delete_expense(
    expense_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Delete an expense record.
    """
    expense = get_user_expense(expense_id, current_user.id, db)
    db.delete(expense)
    db.commit()
    return {"message": "Expense record deleted successfully", "id": expense_id}


@router.post("/{expense_id}/receipt", response_model=ExpenseResponse)
async def upload_expense_receipt(
    expense_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Upload a bill or receipt file (PDF, JPG, PNG) for an expense.
    """
    expense = get_user_expense(expense_id, current_user.id, db)

    ext = os.path.splitext(file.filename)[1].lower()
    allowed_exts = {".pdf", ".jpg", ".jpeg", ".png", ".webp"}
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file extension. Allowed formats: {', '.join(allowed_exts)}",
        )

    unique_filename = f"expense_{expense_id}_{uuid.uuid4().hex[:8]}{ext}"
    upload_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), settings.UPLOAD_DIR)
    os.makedirs(upload_dir, exist_ok=True)
    destination = os.path.join(upload_dir, unique_filename)

    with open(destination, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    expense.receipt_document = unique_filename
    db.commit()
    db.refresh(expense)

    return to_expense_response(expense)
