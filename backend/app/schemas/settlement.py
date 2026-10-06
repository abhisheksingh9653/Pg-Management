from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class SettlementCreate(BaseModel):
    customer_id: int
    vacate_date: date
    notice_date: Optional[date] = None

    keys_returned: bool = True
    room_inspection_passed: bool = True
    inspection_notes: Optional[str] = None
    inventory_checklist: Optional[str] = None

    security_deposit_held: Optional[float] = None  # If None, retrieved from customer record
    unpaid_rent_deduction: float = Field(default=0.0, ge=0.0)
    utility_charges_deduction: float = Field(default=0.0, ge=0.0)
    damage_repair_deduction: float = Field(default=0.0, ge=0.0)
    cleaning_charges_deduction: float = Field(default=0.0, ge=0.0)
    other_deductions: float = Field(default=0.0, ge=0.0)
    deduction_reasons: Optional[str] = None

    refund_payment_mode: Optional[str] = None  # UPI, Bank Transfer, Cash, Cheque
    refund_transaction_ref: Optional[str] = None
    refund_paid_date: Optional[date] = None
    tenant_bank_account: Optional[str] = None
    tenant_forwarding_address: Optional[str] = None
    cleared_by: Optional[str] = None
    status: str = Field(default="pending")  # pending, under_inspection, approved, refunded, forfeited

    # When true, automatically marks customer as 'vacated' and stamps leaving_date
    auto_vacate_customer: bool = True


class SettlementUpdate(BaseModel):
    vacate_date: Optional[date] = None
    notice_date: Optional[date] = None

    keys_returned: Optional[bool] = None
    room_inspection_passed: Optional[bool] = None
    inspection_notes: Optional[str] = None
    inventory_checklist: Optional[str] = None

    unpaid_rent_deduction: Optional[float] = Field(default=None, ge=0.0)
    utility_charges_deduction: Optional[float] = Field(default=None, ge=0.0)
    damage_repair_deduction: Optional[float] = Field(default=None, ge=0.0)
    cleaning_charges_deduction: Optional[float] = Field(default=None, ge=0.0)
    other_deductions: Optional[float] = Field(default=None, ge=0.0)
    deduction_reasons: Optional[str] = None

    status: Optional[str] = None
    refund_payment_mode: Optional[str] = None
    refund_transaction_ref: Optional[str] = None
    refund_paid_date: Optional[date] = None
    tenant_bank_account: Optional[str] = None
    tenant_forwarding_address: Optional[str] = None
    cleared_by: Optional[str] = None


class SettlementResponse(BaseModel):
    id: int
    user_id: int
    pg_id: Optional[int] = None
    pg_name: Optional[str] = None
    customer_id: int
    customer_name: str
    customer_phone: str
    customer_email: Optional[str] = None
    room_no: Optional[str] = None
    bed_no: Optional[str] = None
    joining_date: Optional[date] = None

    settlement_number: str
    status: str
    notice_date: Optional[date] = None
    vacate_date: date

    keys_returned: bool
    room_inspection_passed: bool
    inspection_notes: Optional[str] = None
    inventory_checklist: Optional[str] = None

    security_deposit_held: float
    unpaid_rent_deduction: float
    utility_charges_deduction: float
    damage_repair_deduction: float
    cleaning_charges_deduction: float
    other_deductions: float
    total_deductions: float
    deduction_reasons: Optional[str] = None
    net_refund_amount: float

    refund_payment_mode: Optional[str] = None
    refund_transaction_ref: Optional[str] = None
    refund_paid_date: Optional[date] = None
    tenant_bank_account: Optional[str] = None
    tenant_forwarding_address: Optional[str] = None
    cleared_by: Optional[str] = None

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SettlementCandidateResponse(BaseModel):
    customer_id: int
    customer_name: str
    customer_phone: str
    customer_email: Optional[str] = None
    pg_id: Optional[int] = None
    pg_name: Optional[str] = None
    room_no: Optional[str] = None
    bed_no: Optional[str] = None
    joining_date: Optional[date] = None
    leaving_date: Optional[date] = None
    customer_status: str
    monthly_rent: float
    security_deposit_held: float
    calculated_pending_dues: float
    suggested_net_refund: float
    has_existing_settlement: bool
    existing_settlement_id: Optional[int] = None
    existing_settlement_status: Optional[str] = None


class SettlementsStatsResponse(BaseModel):
    total_settlements: int
    pending_inspections: int
    approved_clearances: int
    completed_refunds: int
    forfeited_settlements: int
    total_deposits_held_in_system: float
    total_refunded_amount: float
    total_deductions_retained: float


class NoDuesCertificateResponse(BaseModel):
    settlement_number: str
    issue_date: date
    property_name: str
    property_address: Optional[str] = None
    property_contact: Optional[str] = None
    landlord_name: str

    resident_name: str
    resident_phone: str
    resident_email: Optional[str] = None
    room_no: Optional[str] = None
    bed_no: Optional[str] = None
    stay_duration: str  # e.g. "01 Jan 2026 to 15 Oct 2026"
    joining_date: Optional[date] = None
    vacate_date: date

    keys_returned: bool
    room_inspection_passed: bool
    inspection_remarks: Optional[str] = None

    security_deposit: float
    unpaid_rent_deduction: float
    damages_deduction: float
    cleaning_deduction: float
    utility_deduction: float
    other_deduction: float
    total_deductions: float
    net_refund_amount: float

    refund_status: str
    payout_mode: Optional[str] = None
    transaction_ref: Optional[str] = None
    payout_date: Optional[date] = None
    cleared_by: Optional[str] = None
    certificate_verification_hash: str


class TenantNoticeToVacateRequest(BaseModel):
    planned_vacate_date: date
    reason: Optional[str] = None
    refund_upi_or_bank: Optional[str] = None
    forwarding_address: Optional[str] = None
