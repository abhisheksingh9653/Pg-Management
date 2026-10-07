"""
Pydantic Schemas for Resident Parcel & Courier Delivery Desk
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class ParcelCreate(BaseModel):
    pg_id: int
    customer_id: int
    carrier: str = Field(..., min_length=2, max_length=50, description="Amazon, Flipkart, Blue Dart, etc.")
    tracking_number: Optional[str] = Field(None, max_length=100)
    package_type: Optional[str] = Field("Box / Carton", max_length=50)
    storage_location: Optional[str] = Field("Rack A-1", max_length=50)
    received_by: Optional[str] = Field("Security Desk", max_length=100)
    notes: Optional[str] = None


class ParcelUpdate(BaseModel):
    carrier: Optional[str] = None
    tracking_number: Optional[str] = None
    package_type: Optional[str] = None
    storage_location: Optional[str] = None
    notes: Optional[str] = None
    status: Optional[str] = None


class ParcelHandoverRequest(BaseModel):
    pickup_otp: str = Field(..., min_length=4, max_length=10, description="4-digit OTP provided by resident")
    collected_by: Optional[str] = Field(None, description="Resident name or authorized recipient")
    notes: Optional[str] = None


class ParcelResponse(BaseModel):
    id: int
    pg_id: int
    pg_name: Optional[str] = None
    customer_id: int
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    customer_room: Optional[str] = None
    customer_bed: Optional[str] = None
    carrier: str
    tracking_number: Optional[str] = None
    package_type: str
    storage_location: str
    pickup_otp: str
    status: str
    received_at: datetime
    received_by: str
    collected_at: Optional[datetime] = None
    collected_by: Optional[str] = None
    notes: Optional[str] = None
    notification_sent: bool
    is_overdue: bool = False
    days_in_storage: int = 0

    class Config:
        from_attributes = True


class ParcelStatsResponse(BaseModel):
    total_inward_today: int = 0
    inward_today: int = 0
    awaiting_pickup: int = 0
    collected_today: int = 0
    overdue_packages: int = 0
    total_all_time: int = 0
