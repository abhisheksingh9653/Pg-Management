"""
Rental Agreement & Tenant Document Vault Pydantic Schemas
"""

from datetime import date, datetime
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator


class AgreementBase(BaseModel):
    customer_id: int = Field(..., description="ID of the resident customer")
    room_number: str = Field(..., min_length=1, max_length=50, description="Assigned room number")
    bed_number: Optional[str] = Field("Bed A", max_length=50, description="Assigned bed label")
    start_date: date = Field(..., description="Agreement commencement date")
    end_date: Optional[date] = Field(None, description="Agreement expiration date (defaults to 11 months)")
    lock_in_period_months: int = Field(3, ge=0, le=12, description="Lock-in duration in months")
    notice_period_days: int = Field(30, ge=7, le=90, description="Mandatory notice period in days")
    monthly_rent: float = Field(..., ge=0.0, description="Agreed monthly rent amount in INR")
    security_deposit: float = Field(..., ge=0.0, description="Security deposit amount in INR")
    maintenance_charges: float = Field(0.0, ge=0.0, description="Monthly maintenance fee if applicable")
    utility_terms: Optional[str] = Field(None, description="Submeter and electricity billing terms")
    house_rules: Optional[str] = Field(None, description="House rules, curfew, visitor policy, and conduct clauses")
    e_stamp_number: Optional[str] = Field(None, description="E-Stamp certificate or serial number")
    e_stamp_amount: float = Field(100.0, ge=0.0, description="Stamp duty nominal value (Rs. 100 or Rs. 200)")
    notes: Optional[str] = Field(None, description="Custom agreement terms or remarks")


class AgreementCreate(AgreementBase):
    pg_id: int = Field(..., description="ID of the PG property")


class AgreementUpdate(BaseModel):
    room_number: Optional[str] = None
    bed_number: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    lock_in_period_months: Optional[int] = Field(None, ge=0, le=12)
    notice_period_days: Optional[int] = Field(None, ge=7, le=90)
    monthly_rent: Optional[float] = Field(None, ge=0.0)
    security_deposit: Optional[float] = Field(None, ge=0.0)
    maintenance_charges: Optional[float] = Field(None, ge=0.0)
    utility_terms: Optional[str] = None
    house_rules: Optional[str] = None
    e_stamp_number: Optional[str] = None
    e_stamp_amount: Optional[float] = Field(None, ge=0.0)
    status: Optional[str] = None
    notes: Optional[str] = None


class AgreementSignRequest(BaseModel):
    signatory_type: Optional[str] = Field("manager", description="'manager' or 'resident'")
    role: Optional[str] = None
    signatory_name: str = Field(..., min_length=2, max_length=100, description="Full legal name of the signatory")
    signature_declaration: Optional[str] = Field(
        "I hereby execute this digital agreement and affirm compliance with all specified terms.",
        description="Legal affirmation declaration"
    )

    @model_validator(mode="before")
    @classmethod
    def check_signatory_type(cls, data: Any):
        if isinstance(data, dict):
            if "role" in data and ("signatory_type" not in data or not data.get("signatory_type")):
                data["signatory_type"] = data["role"]
        return data


class AgreementRenewRequest(BaseModel):
    new_start_date: Optional[date] = Field(None, description="New agreement start date (defaults to day after current agreement ends)")
    new_end_date: Optional[date] = None
    monthly_rent: Optional[float] = Field(None, ge=0.0)
    new_monthly_rent: Optional[float] = Field(None, ge=0.0)
    security_deposit: Optional[float] = Field(None, ge=0.0)
    new_security_deposit: Optional[float] = Field(None, ge=0.0)
    lock_in_period_months: Optional[int] = Field(None, ge=0, le=12)
    notice_period_days: Optional[int] = Field(None, ge=7, le=90)
    e_stamp_number: Optional[str] = Field(None, description="New E-stamp certificate number")
    e_stamp_amount: Optional[float] = Field(None, ge=0.0)
    notes: Optional[str] = Field(None, description="Renewal remarks")


class AgreementResponse(BaseModel):
    id: int
    agreement_number: str
    pg_id: int
    pg_name: Optional[str] = None
    customer_id: int
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    customer_email: Optional[str] = None
    room_number: str
    bed_number: Optional[str] = None
    start_date: date
    end_date: date
    tenure_months: int = 11
    lock_in_period_months: int
    notice_period_days: int
    monthly_rent: float
    security_deposit: float
    maintenance_charges: float
    utility_terms: str
    house_rules: str
    status: str
    e_stamp_number: Optional[str] = None
    e_stamp_amount: float
    manager_signed_at: Optional[datetime] = None
    manager_signatory_name: Optional[str] = None
    resident_signed_at: Optional[datetime] = None
    resident_signatory_name: Optional[str] = None
    resident_signature_ip: Optional[str] = None
    digital_seal_hash: Optional[str] = None
    is_fully_executed: bool = False
    days_until_expiry: Optional[int] = None
    renewal_parent_id: Optional[int] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AgreementStatsResponse(BaseModel):
    total_agreements: int
    active_agreements: int
    pending_resident_signature: int
    fully_executed: int
    expiring_in_30_days: int
    vault_documents_count: int
    total_documents_in_vault: int = 0


class PrintableAgreementResponse(BaseModel):
    agreement_number: str
    status: str
    e_stamp_number: Optional[str]
    e_stamp_amount: float
    pg_name: str
    pg_address: Optional[str]
    manager_name: str
    resident_name: str
    resident_phone: str
    resident_email: Optional[str]
    room_number: str
    bed_number: str
    start_date: str
    end_date: str
    tenure_months: int
    monthly_rent: float
    security_deposit: float
    maintenance_charges: float
    lock_in_period_months: int
    notice_period_days: int
    utility_terms: str
    house_rules: List[str]
    clauses: List[str] = []
    manager_signed_at: Optional[str]
    manager_signatory_name: Optional[str]
    resident_signed_at: Optional[str]
    resident_signatory_name: Optional[str]
    resident_signature_ip: Optional[str]
    digital_seal_hash: Optional[str]
    is_fully_executed: bool


# ============================================================================
# TENANT DOCUMENT VAULT SCHEMAS
# ============================================================================

class TenantDocumentBase(BaseModel):
    document_type: str = Field(..., description="Aadhaar Card, PAN Card, College / Workplace ID, etc.")
    document_title: str = Field(..., min_length=2, max_length=150, description="Label or description of the document")
    document_number: Optional[str] = Field(None, max_length=100, description="ID / License / Serial Number")
    file_url: Optional[str] = Field(None, max_length=255, description="File path or URL")
    notes: Optional[str] = Field(None, description="Document notes")


class TenantDocumentCreate(TenantDocumentBase):
    customer_id: Optional[int] = Field(None, description="Resident customer ID (auto-resolved in tenant portal)")
    pg_id: Optional[int] = Field(None, description="PG Property ID (auto-resolved if omitted)")


class TenantDocumentVerifyRequest(BaseModel):
    verification_status: Optional[str] = Field(None, description="'Verified / Approved' or 'Rejected / Re-upload Required'")
    status: Optional[str] = None
    verified_by: Optional[str] = None
    rejection_reason: Optional[str] = Field(None, description="Reason if document is rejected")
    notes: Optional[str] = Field(None, description="Verification remarks")

    @model_validator(mode="before")
    @classmethod
    def check_verification_status(cls, data: Any):
        if isinstance(data, dict):
            if "status" in data and not data.get("verification_status"):
                data["verification_status"] = data["status"]
            if not data.get("verification_status"):
                data["verification_status"] = "Verified / Approved"
        return data


class TenantDocumentResponse(TenantDocumentBase):
    id: int
    pg_id: int
    customer_id: int
    customer_name: Optional[str] = None
    verification_status: str
    verified_by: Optional[str] = None
    verified_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
