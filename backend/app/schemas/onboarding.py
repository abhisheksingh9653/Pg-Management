"""
Pydantic Schemas for Resident Move-In Onboarding & Police Verification Desk
"""

from datetime import date, datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class OnboardingCreate(BaseModel):
    pg_id: int
    customer_id: int
    police_station_name: Optional[str] = Field("Local Police Station (Jurisdiction)", max_length=150)
    permanent_address: Optional[str] = None
    father_or_guardian_name: Optional[str] = Field(None, max_length=120)
    father_or_guardian_phone: Optional[str] = Field(None, max_length=30)
    occupation_type: Optional[str] = Field("Corporate Employee", max_length=80)
    workplace_or_college: Optional[str] = Field(None, max_length=200)
    work_id_or_student_id: Optional[str] = Field(None, max_length=100)
    checkin_checklist: Optional[str] = None
    checkin_date: Optional[date] = None
    checkin_by: Optional[str] = Field("Operations Staff", max_length=100)
    notes: Optional[str] = None


class OnboardingUpdate(BaseModel):
    police_station_name: Optional[str] = None
    police_verification_status: Optional[str] = None
    submission_date: Optional[date] = None
    verification_date: Optional[date] = None
    acknowledgment_number: Optional[str] = None
    permanent_address: Optional[str] = None
    father_or_guardian_name: Optional[str] = None
    father_or_guardian_phone: Optional[str] = None
    occupation_type: Optional[str] = None
    workplace_or_college: Optional[str] = None
    work_id_or_student_id: Optional[str] = None
    id_document_verified: Optional[bool] = None
    police_form_generated: Optional[bool] = None
    checkin_checklist: Optional[str] = None
    checkin_date: Optional[date] = None
    checkin_by: Optional[str] = None
    notes: Optional[str] = None


class OnboardingStatusUpdate(BaseModel):
    police_verification_status: str = Field(..., description="Pending, Submitted to Police, Verified / Stamped, Rejected")
    acknowledgment_number: Optional[str] = None
    submission_date: Optional[date] = None
    verification_date: Optional[date] = None
    notes: Optional[str] = None


class OnboardingResponse(BaseModel):
    id: int
    pg_id: int
    pg_name: Optional[str] = None
    pg_address: Optional[str] = None
    customer_id: int
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    customer_email: Optional[str] = None
    customer_room: Optional[str] = None
    customer_bed: Optional[str] = None
    joining_date: Optional[date] = None
    id_proof_type: Optional[str] = None
    id_proof_number: Optional[str] = None
    police_station_name: str
    police_verification_status: str
    submission_date: Optional[date] = None
    verification_date: Optional[date] = None
    acknowledgment_number: Optional[str] = None
    permanent_address: Optional[str] = None
    father_or_guardian_name: Optional[str] = None
    father_or_guardian_phone: Optional[str] = None
    occupation_type: Optional[str] = None
    workplace_or_college: Optional[str] = None
    work_id_or_student_id: Optional[str] = None
    id_document_verified: bool = False
    police_form_generated: bool = False
    checkin_checklist: Optional[str] = None
    checkin_date: Optional[date] = None
    checkin_by: Optional[str] = None
    notes: Optional[str] = None
    is_overdue: bool = False
    days_since_joining: int = 0
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class OnboardingStatsResponse(BaseModel):
    total_active_residents: int = 0
    verified_count: int = 0
    submitted_count: int = 0
    pending_verification: int = 0
    overdue_submissions: int = 0
    compliance_percentage: float = 0.0


class PoliceFormResponse(BaseModel):
    onboarding_id: int
    resident_name: str
    resident_phone: str
    resident_email: Optional[str] = None
    room_number: str
    bed_number: Optional[str] = None
    joining_date: str
    permanent_address: str
    father_or_guardian_name: str
    father_or_guardian_phone: str
    occupation: str
    workplace_or_institution: str
    work_or_student_id: Optional[str] = None
    id_proof_type: str
    id_proof_number: str
    pg_property_name: str
    pg_property_address: str
    police_jurisdiction_thana: str
    verification_status: str
    acknowledgment_number: Optional[str] = None
    declaration_text: str
    digital_compliance_hash: str
