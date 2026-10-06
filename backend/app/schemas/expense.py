import re
from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ExpenseBase(BaseModel):
    pg_id: Optional[int] = Field(None, description="PG property ID (null means global overhead)")
    title: str = Field(..., min_length=2, max_length=200, description="Expense description/title")
    category: str = Field(default="Electricity", description="Electricity, Water, Wi-Fi, Food & Mess, Salaries & Staff, Maintenance & Repairs, Rent / Lease, Other")
    amount: float = Field(..., gt=0, description="Expense amount in INR")
    expense_date: date = Field(..., description="Date expense occurred")
    billing_month: Optional[str] = Field(None, description="Billing month in YYYY-MM format")
    payment_mode: str = Field(default="UPI", description="UPI, Cash, Bank Transfer, Cheque, Card, Other")
    reference_number: Optional[str] = Field(None, max_length=100, description="Bill/invoice number or transaction reference")
    notes: Optional[str] = Field(None, description="Additional remarks")

    @field_validator("billing_month")
    @classmethod
    def validate_billing_month(cls, v: Optional[str], values) -> Optional[str]:
        if v is not None and v.strip():
            clean = v.strip()
            if not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", clean):
                raise ValueError("Billing month must be in YYYY-MM format (e.g. 2026-10).")
            return clean
        return v


class ExpenseCreate(ExpenseBase):
    pass


class ExpenseUpdate(BaseModel):
    pg_id: Optional[int] = None
    title: Optional[str] = None
    category: Optional[str] = None
    amount: Optional[float] = Field(None, gt=0)
    expense_date: Optional[date] = None
    billing_month: Optional[str] = None
    payment_mode: Optional[str] = None
    reference_number: Optional[str] = None
    notes: Optional[str] = None


class ExpenseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pg_id: Optional[int] = None
    pg_name: Optional[str] = None
    title: str
    category: str
    amount: float
    expense_date: date
    billing_month: str
    payment_mode: str
    reference_number: Optional[str] = None
    receipt_document: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime


class CategoryShare(BaseModel):
    category: str
    amount: float
    percent: float


class ExpenseStatsResponse(BaseModel):
    billing_month: str
    total_expenses_month: float
    total_expenses_all_time: float
    gross_collected_month: float
    net_profit_month: float
    profit_margin_percent: float
    category_breakdown: List[CategoryShare]
