"""
Pydantic Schemas for Biometric, RFID Keycard & Smart Turnstile Access Control Desk
Milestone 27: Type validation, hardware telemetry, curfew enforcement, and security auditing.
"""

from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field


# ============================================================================
# ACCESS DEVICE SCHEMAS
# ============================================================================

class AccessDeviceBase(BaseModel):
    device_name: str = Field(..., max_length=100)
    device_type: str = Field(default="Turnstile", max_length=50)
    location: str = Field(..., max_length=100)
    ip_address: Optional[str] = Field(default=None, max_length=50)
    status: str = Field(default="Online", max_length=30)
    direction_mode: str = Field(default="Bi-directional", max_length=30)
    curfew_lockout_enabled: bool = True
    curfew_start_time: str = Field(default="22:30", max_length=10)
    curfew_end_time: str = Field(default="06:00", max_length=10)
    emergency_override: str = Field(default="Normal", max_length=30)


class AccessDeviceCreate(AccessDeviceBase):
    pg_id: int
    device_code: Optional[str] = None


class AccessDeviceUpdate(BaseModel):
    device_name: Optional[str] = None
    device_type: Optional[str] = None
    location: Optional[str] = None
    ip_address: Optional[str] = None
    status: Optional[str] = None
    direction_mode: Optional[str] = None
    curfew_lockout_enabled: Optional[bool] = None
    curfew_start_time: Optional[str] = None
    curfew_end_time: Optional[str] = None
    emergency_override: Optional[str] = None


class AccessDeviceResponse(AccessDeviceBase):
    id: int
    pg_id: int
    device_code: str
    created_at: datetime
    updated_at: datetime
    pg_name: Optional[str] = None
    today_punches_count: Optional[int] = 0

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# ACCESS CREDENTIAL SCHEMAS
# ============================================================================

class AccessCredentialBase(BaseModel):
    holder_name: str = Field(..., max_length=100)
    credential_type: str = Field(default="RFID Card", max_length=50)
    card_number: Optional[str] = Field(default=None, max_length=60)
    status: str = Field(default="Active", max_length=30)
    access_tier: str = Field(default="Standard Resident", max_length=50)
    curfew_exempt: bool = False
    allowed_floors: Optional[str] = Field(default="All", max_length=100)
    expires_at: Optional[datetime] = None
    notes: Optional[str] = None


class AccessCredentialCreate(AccessCredentialBase):
    pg_id: int
    customer_id: Optional[int] = None
    staff_id: Optional[int] = None


class AccessCredentialUpdate(BaseModel):
    holder_name: Optional[str] = None
    credential_type: Optional[str] = None
    status: Optional[str] = None
    access_tier: Optional[str] = None
    curfew_exempt: Optional[bool] = None
    allowed_floors: Optional[str] = None
    expires_at: Optional[datetime] = None
    notes: Optional[str] = None


class AccessCredentialResponse(AccessCredentialBase):
    id: int
    pg_id: int
    customer_id: Optional[int] = None
    staff_id: Optional[int] = None
    card_number: str
    issued_at: datetime
    created_at: datetime
    updated_at: datetime
    pg_name: Optional[str] = None
    room_number: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# ACCESS LOG SCHEMAS
# ============================================================================

class AccessLogResponse(BaseModel):
    id: int
    pg_id: int
    device_id: int
    credential_id: Optional[int] = None
    customer_id: Optional[int] = None
    staff_id: Optional[int] = None
    raw_card_uid: str
    holder_name: str
    direction: str
    access_result: str
    reason: Optional[str] = None
    body_temperature: Optional[float] = None
    event_time: datetime
    device_name: Optional[str] = None
    device_location: Optional[str] = None
    pg_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# HARDWARE TELEMETRY & PUNCH REQUEST/RESPONSE
# ============================================================================

class DevicePunchRequest(BaseModel):
    device_code: str
    raw_card_uid: str
    direction: str = Field(default="Entry")  # 'Entry' or 'Exit'
    timestamp: Optional[datetime] = None
    body_temperature: Optional[float] = None


class DevicePunchResponse(BaseModel):
    access_result: str  # 'Granted' or 'Denied - ...'
    relay_trigger: bool
    unlock_duration_seconds: int = 5
    buzz_alarm: bool = False
    holder_name: str
    message: str
    direction: str
    device_name: str
    log_id: Optional[int] = None


class EmergencyOverrideRequest(BaseModel):
    override_mode: str = Field(..., max_length=30)  # 'Normal', 'Lockdown', 'Fire Safety Free Exit'
    device_ids: Optional[List[int]] = None
    notes: Optional[str] = None


# ============================================================================
# KPI STATS SCHEMA
# ============================================================================

class AccessControlStatsResponse(BaseModel):
    total_devices: int
    online_devices: int
    active_credentials: int
    today_punches: int
    today_entries: int
    today_exits: int
    security_alerts: int
    curfew_lockouts_today: int
