from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class GatePassBase(BaseModel):
    pass_type: str = "Night-Out Stay"
    departure_datetime: datetime
    expected_return_datetime: datetime
    destination_address: Optional[str] = None
    purpose: Optional[str] = None
    guardian_contact: Optional[str] = None
    guardian_notified: bool = False


class GatePassCreate(GatePassBase):
    pg_id: int
    customer_id: int
    approved_by: Optional[str] = "Warden / Manager"


class TenantGatePassCreate(GatePassBase):
    pass


class GatePassUpdate(BaseModel):
    pass_type: Optional[str] = None
    departure_datetime: Optional[datetime] = None
    expected_return_datetime: Optional[datetime] = None
    destination_address: Optional[str] = None
    purpose: Optional[str] = None
    guardian_contact: Optional[str] = None
    guardian_notified: Optional[bool] = None
    status: Optional[str] = None
    approved_by: Optional[str] = None
    gate_security_notes: Optional[str] = None


class GatePassPunch(BaseModel):
    action: str  # "punch_out" or "punch_in"
    notes: Optional[str] = None


class GatePassStatusUpdate(BaseModel):
    status: str
    gate_security_notes: Optional[str] = None


class GatePassVerifyRequest(BaseModel):
    pass_code: str


class GatePassResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pg_id: int
    customer_id: int
    pass_code: str
    pass_type: str
    departure_datetime: datetime
    expected_return_datetime: datetime
    actual_exit_at: Optional[datetime] = None
    actual_return_at: Optional[datetime] = None
    destination_address: Optional[str] = None
    purpose: Optional[str] = None
    guardian_contact: Optional[str] = None
    guardian_notified: bool = False
    status: str
    approved_by: Optional[str] = None
    gate_security_notes: Optional[str] = None
    created_at: Optional[datetime] = None

    # Enriched fields
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    customer_room: Optional[str] = None
    customer_bed: Optional[str] = None
    pg_name: Optional[str] = None
    is_overdue: bool = False


class GatePassStatsResponse(BaseModel):
    total_active_outside: int = 0
    curfew_breaches: int = 0
    today_requests: int = 0
    pending_approval: int = 0
    total_returned_history: int = 0
