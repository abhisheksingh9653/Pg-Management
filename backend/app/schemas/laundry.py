"""
Pydantic Schemas for Smart Laundry, Linen Exchange & Valet Concierge Desk
Milestone 28
"""

from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field


class LaundryOrderBase(BaseModel):
    service_type: str = "Wash & Iron"
    bag_tag_code: Optional[str] = None
    shirt_count: int = 0
    pant_count: int = 0
    innerwear_count: int = 0
    towel_count: int = 0
    bedsheet_count: int = 0
    other_count: int = 0
    total_pieces: int = 0
    total_weight_kg: float = 0.0
    express_service: bool = False
    rate_per_kg: float = 50.0
    extra_charges: float = 0.0
    expected_delivery_date: Optional[date] = None
    notes: Optional[str] = None


class LaundryOrderCreate(LaundryOrderBase):
    pg_id: int
    customer_id: int


class LaundryOrderUpdate(BaseModel):
    service_type: Optional[str] = None
    status: Optional[str] = None
    total_pieces: Optional[int] = None
    total_weight_kg: Optional[float] = None
    shirt_count: Optional[int] = None
    pant_count: Optional[int] = None
    innerwear_count: Optional[int] = None
    towel_count: Optional[int] = None
    bedsheet_count: Optional[int] = None
    other_count: Optional[int] = None
    express_service: Optional[bool] = None
    extra_charges: Optional[float] = None
    rate_per_kg: Optional[float] = None
    expected_delivery_date: Optional[date] = None
    actual_delivered_at: Optional[datetime] = None
    payment_status: Optional[str] = None
    notes: Optional[str] = None
    rating: Optional[int] = None
    feedback_notes: Optional[str] = None


class LaundryStatusUpdate(BaseModel):
    status: str
    actual_delivered_at: Optional[datetime] = None
    notes: Optional[str] = None


class LaundryOrderOut(LaundryOrderBase):
    id: int
    pg_id: int
    customer_id: int
    order_number: str
    status: str
    quota_free_applied_kg: float
    billable_weight_kg: float
    total_amount: float
    payment_status: str
    linked_payment_id: Optional[int] = None
    intake_date: datetime
    actual_delivered_at: Optional[datetime] = None
    rating: Optional[int] = None
    feedback_notes: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    customer_name: Optional[str] = None
    customer_room: Optional[str] = None
    pg_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class LinenExchangeCreate(BaseModel):
    pg_id: int
    customer_id: int
    room_number: Optional[str] = None
    bed_number: Optional[str] = None
    cycle_date: Optional[date] = None
    items_issued: str = "Standard Bedsheet & Pillow Cover"
    status: str = "Issued / Replaced"
    staff_handler: Optional[str] = "Staff Concierge"
    notes: Optional[str] = None


class LinenExchangeUpdate(BaseModel):
    status: Optional[str] = None
    items_issued: Optional[str] = None
    cleanliness_rating: Optional[int] = None
    staff_handler: Optional[str] = None
    notes: Optional[str] = None


class LinenExchangeOut(BaseModel):
    id: int
    pg_id: int
    customer_id: int
    room_number: Optional[str] = None
    bed_number: Optional[str] = None
    cycle_date: date
    items_issued: str
    status: str
    cleanliness_rating: Optional[int] = None
    staff_handler: Optional[str] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    customer_name: Optional[str] = None
    customer_room: Optional[str] = None
    pg_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class LaundryQuotaOut(BaseModel):
    id: int
    pg_id: int
    customer_id: int
    month_year: str
    allocated_kg: float
    used_kg: float
    remaining_kg: float
    extra_spent: float
    created_at: Optional[datetime] = None

    customer_name: Optional[str] = None
    customer_room: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class LaundryStatsOut(BaseModel):
    active_orders: int
    in_wash_cycle: int
    ready_for_pickup: int
    delivered_today: int
    linen_exchanges_due: int
    total_billed_amount: float


class BillToLedgerRequest(BaseModel):
    payment_mode: str = "UPI"
    notes: Optional[str] = None


class TenantPickupRequest(BaseModel):
    service_type: str = "Wash & Iron"
    estimated_pieces: int = 0
    estimated_weight_kg: float = 0.0
    express_service: bool = False
    pickup_slot: str = "Morning (09:00 - 11:00 AM)"
    special_instructions: Optional[str] = None


class TenantLaundryFeedbackRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    feedback_notes: Optional[str] = None
