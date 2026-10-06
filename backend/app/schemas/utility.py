from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel


class UtilityBillSplitResponse(BaseModel):
    id: int
    reading_id: int
    customer_id: int
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    customer_bed: Optional[str] = None
    pg_id: int
    room_number: str
    billing_cycle: str
    share_percentage: float
    units_share: float
    amount: float
    status: str  # "Unpaid", "Paid"
    paid_at: Optional[datetime] = None
    payment_mode: Optional[str] = None
    transaction_ref: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ElectricityMeterReadingCreate(BaseModel):
    pg_id: int
    room_number: str
    meter_number: Optional[str] = "MTR-MAIN"
    billing_cycle: str  # "YYYY-MM" e.g. "2026-10"
    previous_reading: float
    current_reading: float
    rate_per_unit: Optional[float] = 10.0
    reading_date: Optional[date] = None
    notes: Optional[str] = None


class ElectricityMeterReadingUpdate(BaseModel):
    meter_number: Optional[str] = None
    previous_reading: Optional[float] = None
    current_reading: Optional[float] = None
    rate_per_unit: Optional[float] = None
    reading_date: Optional[date] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class ElectricityMeterReadingResponse(BaseModel):
    id: int
    pg_id: int
    pg_name: Optional[str] = None
    room_number: str
    meter_number: str
    billing_cycle: str
    previous_reading: float
    current_reading: float
    units_consumed: float
    rate_per_unit: float
    total_amount: float
    reading_date: date
    status: str
    notes: Optional[str] = None
    occupant_count: int
    created_at: datetime
    splits: List[UtilityBillSplitResponse] = []

    class Config:
        from_attributes = True


class UtilityStatsResponse(BaseModel):
    billing_cycle: str
    total_units_consumed: float
    total_bill_amount: float
    total_collected_amount: float
    total_pending_amount: float
    total_rooms_metered: int
    unpaid_splits_count: int


class UtilitySplitPaymentRequest(BaseModel):
    payment_mode: Optional[str] = "UPI"  # "UPI", "Cash", "Bank Transfer", "Rent Adjustment"
    transaction_ref: Optional[str] = None
    notes: Optional[str] = None


class RoomOccupantInfo(BaseModel):
    customer_id: int
    customer_name: str
    phone: str
    bed_no: Optional[str] = None


class RoomPreviousReadingResponse(BaseModel):
    pg_id: int
    room_number: str
    meter_number: str
    last_reading: float
    last_billing_cycle: Optional[str] = None
    active_occupants: List[RoomOccupantInfo] = []


class TenantUtilityOverviewResponse(BaseModel):
    room_number: str
    meter_number: str
    latest_reading: float = 0.0
    latest_units_consumed: float = 0.0
    latest_total_room_bill: float = 0.0
    active_roommates_count: int = 1
    unpaid_splits_count: int = 0
    total_unpaid_amount: float = 0.0
    tenant_unpaid_balance: float = 0.0
    billing_cycle: Optional[str] = None
    current_reading: float = 0.0
    current_cycle_units: float = 0.0
    current_cycle_total_bill: float = 0.0
    active_occupants_count: int = 1
    splits: List[UtilityBillSplitResponse] = []

