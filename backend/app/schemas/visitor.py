from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel


class VisitorPassBase(BaseModel):
    visitor_name: str
    visitor_phone: str
    relationship: str = "Friend"
    visit_type: str = "Day Visit"  # "Day Visit", "Overnight Stay"
    id_proof_type: str = "Aadhaar"
    id_proof_number: Optional[str] = None
    expected_arrival: datetime
    expected_departure: datetime
    purpose: Optional[str] = None


class VisitorPassCreate(VisitorPassBase):
    pg_id: Optional[int] = None
    customer_id: Optional[int] = None
    charge_per_night: Optional[float] = 0.0


class VisitorPassUpdate(BaseModel):
    status: Optional[str] = None
    actual_check_in: Optional[datetime] = None
    actual_check_out: Optional[datetime] = None
    is_charge_settled: Optional[bool] = None
    admin_notes: Optional[str] = None
    approved_by: Optional[str] = None
    charge_per_night: Optional[float] = None
    total_nights: Optional[int] = None
    total_charges: Optional[float] = None


class VisitorGatePunchRequest(BaseModel):
    pass_code: Optional[str] = None
    visitor_id: Optional[int] = None
    action: str  # "check_in", "check_out"
    gate_notes: Optional[str] = None


class VisitorPassResponse(BaseModel):
    id: int
    pg_id: int
    pg_name: Optional[str] = None
    customer_id: int
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    customer_room: Optional[str] = None
    pass_code: str
    visitor_name: str
    visitor_phone: str
    relationship: str
    visit_type: str
    id_proof_type: str
    id_proof_number: Optional[str] = None
    expected_arrival: datetime
    expected_departure: datetime
    actual_check_in: Optional[datetime] = None
    actual_check_out: Optional[datetime] = None
    status: str
    total_nights: int
    charge_per_night: float
    total_charges: float
    is_charge_settled: bool
    purpose: Optional[str] = None
    admin_notes: Optional[str] = None
    approved_by: Optional[str] = None
    created_at: datetime
    is_overstayed: bool = False

    class Config:
        from_attributes = True


class VisitorStatsResponse(BaseModel):
    total_visitors_today: int
    currently_inside_pg: int
    pending_overnight_requests: int
    overstay_alerts: int
    total_guest_charges_month: float


class GateRegisterResponse(BaseModel):
    date: str
    pg_id: Optional[int] = None
    pg_name: Optional[str] = None
    total_entries: int
    entries: List[VisitorPassResponse]
