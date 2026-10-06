import re
from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class PaymentBase(BaseModel):
    amount_paid: float = Field(..., ge=0, description="Amount paid in INR")
    total_due: Optional[float] = Field(None, ge=0, description="Total amount due for the month")
    billing_month: str = Field(..., description="Billing month in YYYY-MM format (e.g. 2026-10)")
    payment_date: date = Field(..., description="Date payment was received")
    payment_mode: str = Field("UPI", description="Payment mode: UPI, Cash, Bank Transfer, Cheque, Card")
    transaction_reference: Optional[str] = Field(None, max_length=100, description="UTR, UPI reference, or cheque number")
    notes: Optional[str] = Field(None, description="Notes / memo")

    @field_validator("billing_month")
    @classmethod
    def validate_billing_month(cls, v: str) -> str:
        clean = v.strip()
        if not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", clean):
            raise ValueError("Billing month must be in YYYY-MM format (e.g. 2026-10).")
        return clean

    @field_validator("payment_mode")
    @classmethod
    def validate_payment_mode(cls, v: str) -> str:
        clean = v.strip()
        valid_modes = {"UPI", "Cash", "Bank Transfer", "Cheque", "Card", "Other"}
        if clean not in valid_modes:
            raise ValueError(f"Payment mode must be one of: {', '.join(valid_modes)}.")
        return clean


class PaymentCreate(PaymentBase):
    customer_id: int = Field(..., description="ID of the resident making the payment")


class PaymentUpdate(BaseModel):
    amount_paid: Optional[float] = Field(None, ge=0)
    total_due: Optional[float] = Field(None, ge=0)
    billing_month: Optional[str] = None
    payment_date: Optional[date] = None
    payment_mode: Optional[str] = None
    transaction_reference: Optional[str] = None
    notes: Optional[str] = None

    @field_validator("billing_month")
    @classmethod
    def validate_billing_month(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip()
        if not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", clean):
            raise ValueError("Billing month must be in YYYY-MM format (e.g. 2026-10).")
        return clean


class PaymentResponse(PaymentBase):
    id: int
    customer_id: int
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    pg_id: Optional[int] = None
    pg_name: Optional[str] = None
    room_no: Optional[str] = None
    status: str
    receipt_number: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaymentStatsResponse(BaseModel):
    total_collected_month: float = 0.0
    total_collected_all_time: float = 0.0
    total_pending_dues: float = 0.0
    paid_transactions_count: int = 0
    pending_residents_count: int = 0


class PendingDueResponse(BaseModel):
    customer_id: int
    customer_name: str
    customer_phone: str
    pg_id: int
    pg_name: str
    room_no: str
    monthly_rent: float
    billing_month: str
    amount_paid: float
    balance_due: float
    status: str  # 'unpaid' or 'partial'

    model_config = ConfigDict(from_attributes=True)
