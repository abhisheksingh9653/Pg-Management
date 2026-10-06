from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class TenantLoginRequest(BaseModel):
    phone: str = Field(..., description="Registered 10-digit mobile number")
    pin: Optional[str] = Field(None, description="4-digit access PIN (defaults to last 4 digits of phone)")


class TenantTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    tenant: dict


class TenantProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    phone: str
    email: Optional[str] = None
    room_no: str
    bed_no: Optional[str] = None
    joining_date: date
    monthly_rent: float
    security_deposit: float
    status: str
    pg_id: int
    pg_name: str
    pg_city: Optional[str] = None
    pg_address: Optional[str] = None
    pg_contact: Optional[str] = None


class TenantDuesResponse(BaseModel):
    billing_month: str
    monthly_rent: float
    amount_paid: float
    balance_due: float
    status: str  # paid, partial, unpaid
    upi_id: str
    upi_name: str
    upi_qr_data_url: Optional[str] = None


class TenantPaymentItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    receipt_number: str
    amount_paid: float
    payment_date: date
    payment_mode: str
    payment_status: str
    notes: Optional[str] = None


class TenantComplaintCreate(BaseModel):
    category: str = Field(default="Plumbing", description="Plumbing, Electrical, Wi-Fi, Cleaning, Carpentry, Other")
    title: str = Field(..., min_length=3, max_length=200, description="Brief summary of issue")
    description: Optional[str] = Field(None, description="Detailed explanation or timing")
    priority: str = Field(default="Medium", description="Low, Medium, High, Urgent")


class TenantComplaintItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    room_no: str
    category: str
    priority: str
    status: str
    title: str
    description: Optional[str] = None
    resolution_notes: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None


class TenantChangePinRequest(BaseModel):
    old_pin: str = Field(..., min_length=4, max_length=10)
    new_pin: str = Field(..., min_length=4, max_length=10)


class TenantReceiptResponse(BaseModel):
    receipt_number: str
    payment_date: date
    billing_month: str
    amount_paid: float
    total_due: Optional[float] = None
    balance_due: Optional[float] = 0.0
    payment_mode: str
    transaction_reference: Optional[str] = None
    status: str
    notes: Optional[str] = None
    customer: dict
    property: dict

