from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from app.utils.validators import validate_indian_mobile


class CustomerBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, description="Customer's full name")
    phone: str = Field(..., description="Primary 10-digit mobile number")
    email: Optional[EmailStr] = Field(None, description="Optional email address")
    room_no: str = Field(..., min_length=1, max_length=20, description="Assigned room number")
    bed_no: Optional[str] = Field(None, max_length=20, description="Assigned bed number or label")
    joining_date: date = Field(..., description="Date of check-in / joining")
    leaving_date: Optional[date] = Field(None, description="Date of check-out / leaving")
    monthly_rent: float = Field(..., ge=0, description="Agreed monthly rent amount in INR")
    security_deposit: float = Field(0.0, ge=0, description="Security deposit received in INR")
    id_proof_type: Optional[str] = Field(None, max_length=50, description="Type of ID Proof (Aadhaar, PAN, Passport, etc.)")
    id_proof_number: Optional[str] = Field(None, max_length=50, description="ID document number")
    emergency_contact_name: Optional[str] = Field(None, max_length=100, description="Emergency contact person name")
    emergency_contact_phone: Optional[str] = Field(None, description="Emergency contact phone number")
    address: Optional[str] = Field(None, max_length=255, description="Permanent home address")
    status: str = Field("active", description="Status: 'active' or 'vacated'")
    notes: Optional[str] = Field(None, description="Additional customer remarks")

    @field_validator("phone")
    @classmethod
    def validate_primary_phone(cls, v: str) -> str:
        clean = validate_indian_mobile(v)
        if not clean:
            raise ValueError("Primary phone number is required and must be a valid 10-digit number.")
        return clean

    @field_validator("emergency_contact_phone")
    @classmethod
    def validate_emergency_phone(cls, v: Optional[str]) -> Optional[str]:
        if not v or not v.strip():
            return None
        return validate_indian_mobile(v)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        clean = v.strip().lower()
        if clean not in {"active", "vacated", "inactive"}:
            raise ValueError("Status must be 'active', 'vacated', or 'inactive'.")
        return clean


class CustomerCreate(CustomerBase):
    pg_id: int = Field(..., description="ID of the PG property the customer belongs to")


class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    room_no: Optional[str] = Field(None, min_length=1, max_length=20)
    bed_no: Optional[str] = Field(None, max_length=20)
    joining_date: Optional[date] = None
    leaving_date: Optional[date] = None
    monthly_rent: Optional[float] = Field(None, ge=0)
    security_deposit: Optional[float] = Field(None, ge=0)
    id_proof_type: Optional[str] = Field(None, max_length=50)
    id_proof_number: Optional[str] = Field(None, max_length=50)
    emergency_contact_name: Optional[str] = Field(None, max_length=100)
    emergency_contact_phone: Optional[str] = None
    address: Optional[str] = Field(None, max_length=255)
    status: Optional[str] = None
    notes: Optional[str] = None

    @field_validator("phone")
    @classmethod
    def validate_primary_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return validate_indian_mobile(v)

    @field_validator("emergency_contact_phone")
    @classmethod
    def validate_emergency_phone(cls, v: Optional[str]) -> Optional[str]:
        if not v or not v.strip():
            return None
        return validate_indian_mobile(v)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip().lower()
        if clean not in {"active", "vacated", "inactive"}:
            raise ValueError("Status must be 'active', 'vacated', or 'inactive'.")
        return clean


class CustomerResponse(CustomerBase):
    id: int
    pg_id: int
    pg_name: Optional[str] = None
    id_proof_document: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class CustomerStatsResponse(BaseModel):
    total_customers: int = 0
    active_customers: int = 0
    vacated_customers: int = 0
    total_monthly_rent: float = 0.0
    total_deposit_held: float = 0.0


class CustomerCheckoutRequest(BaseModel):
    leaving_date: Optional[date] = None
    deductions: float = Field(0.0, ge=0, description="Pending rent or damage deductions in INR")
    deduction_notes: Optional[str] = Field(None, max_length=255)
    refund_mode: str = Field("UPI", description="UPI, Cash, Bank Transfer")
    refund_reference: Optional[str] = Field(None, max_length=100)

