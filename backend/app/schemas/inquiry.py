"""
Pydantic Schemas for Inquiries, Bed Reservations & Token Advance CRM
"""

from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, Field


class InquiryBase(BaseModel):
    pg_id: int
    prospect_name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., min_length=7, max_length=20)
    email: Optional[str] = None
    gender: Optional[str] = "Any"
    lead_source: Optional[str] = "Walk-in"
    preferred_sharing: Optional[str] = "2-Sharing"
    budget_max: Optional[float] = 0.0
    expected_move_in_date: Optional[date] = None
    notes: Optional[str] = None


class InquiryCreate(InquiryBase):
    assigned_staff: Optional[str] = "Front Desk / Warden"
    status: Optional[str] = "New Inquiry"


class PublicInquiryCreate(BaseModel):
    pg_id: int
    prospect_name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., min_length=7, max_length=20)
    email: Optional[str] = None
    gender: Optional[str] = "Any"
    preferred_sharing: Optional[str] = "2-Sharing"
    budget_max: Optional[float] = 0.0
    expected_move_in_date: Optional[date] = None
    notes: Optional[str] = None


class InquiryUpdate(BaseModel):
    prospect_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    gender: Optional[str] = None
    lead_source: Optional[str] = None
    preferred_sharing: Optional[str] = None
    budget_max: Optional[float] = None
    expected_move_in_date: Optional[date] = None
    status: Optional[str] = None
    visit_scheduled_at: Optional[datetime] = None
    visit_conducted_at: Optional[datetime] = None
    visit_notes: Optional[str] = None
    next_follow_up_date: Optional[date] = None
    assigned_staff: Optional[str] = None
    lost_reason: Optional[str] = None
    notes: Optional[str] = None


class BedReservationRequest(BaseModel):
    room_number: str = Field(..., min_length=1, max_length=20)
    bed_number: Optional[str] = "Bed A"
    token_amount_paid: float = Field(..., gt=0)
    token_payment_mode: Optional[str] = "UPI"
    token_payment_ref: Optional[str] = None
    reservation_valid_until: Optional[datetime] = None
    notes: Optional[str] = None


class ConvertResidentRequest(BaseModel):
    joining_date: Optional[date] = None
    monthly_rent: Optional[float] = None
    security_deposit: Optional[float] = None
    room_number: Optional[str] = None
    bed_number: Optional[str] = None
    apply_token_to: Optional[str] = "deposit"  # "deposit" or "rent"
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    id_proof_type: Optional[str] = "Aadhaar Card"
    id_proof_number: Optional[str] = None
    notes: Optional[str] = None


class ReleaseReservationRequest(BaseModel):
    action: str = Field(..., description="'refund' or 'forfeit'")
    reason: Optional[str] = None


class InquiryResponse(BaseModel):
    id: int
    inquiry_number: str
    pg_id: int
    prospect_name: str
    phone: str
    email: Optional[str] = None
    gender: Optional[str] = None
    lead_source: str
    preferred_sharing: str
    budget_max: float
    expected_move_in_date: Optional[date] = None
    status: str
    visit_scheduled_at: Optional[datetime] = None
    visit_conducted_at: Optional[datetime] = None
    visit_notes: Optional[str] = None
    next_follow_up_date: Optional[date] = None
    assigned_staff: Optional[str] = None
    reserved_room_number: Optional[str] = None
    reserved_bed_number: Optional[str] = None
    token_amount_paid: float
    token_payment_mode: Optional[str] = None
    token_payment_ref: Optional[str] = None
    token_paid_at: Optional[datetime] = None
    reservation_valid_until: Optional[datetime] = None
    token_status: str
    converted_customer_id: Optional[int] = None
    conversion_date: Optional[date] = None
    lost_reason: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    # Augmented fields
    pg_name: Optional[str] = None
    converted_customer_name: Optional[str] = None
    is_reservation_expired: Optional[bool] = False

    class Config:
        from_attributes = True


class InquiryStatsResponse(BaseModel):
    total_active_leads: int
    site_visits_scheduled: int
    reserved_beds_count: int
    converted_this_month: int
    total_all_time_leads: int
    conversion_rate_percentage: float
    total_token_advance_held: float
