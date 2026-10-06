from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class RoomBase(BaseModel):
    room_number: str = Field(..., min_length=1, max_length=20)
    floor: str = Field(default="1st Floor", max_length=50)
    sharing_type: int = Field(default=2, ge=1, le=8, description="1 (Single), 2 (Double), 3 (Triple), etc.")
    base_rent: float = Field(default=0.0, ge=0.0)
    has_attached_bathroom: bool = True
    has_ac: bool = False
    has_balcony: bool = False


class RoomCreate(RoomBase):
    pg_id: int = Field(..., gt=0)


class RoomUpdate(BaseModel):
    room_number: Optional[str] = Field(None, min_length=1, max_length=20)
    floor: Optional[str] = Field(None, max_length=50)
    sharing_type: Optional[int] = Field(None, ge=1, le=8)
    base_rent: Optional[float] = Field(None, ge=0.0)
    has_attached_bathroom: Optional[bool] = None
    has_ac: Optional[bool] = None
    has_balcony: Optional[bool] = None


class BulkGenerateRooms(BaseModel):
    pg_id: int = Field(..., gt=0)
    floor: str = Field(default="1st Floor", max_length=50)
    prefix: str = Field(default="10", max_length=10)
    start_number: int = Field(default=1, ge=1)
    count: int = Field(default=5, ge=1, le=50)
    sharing_type: int = Field(default=2, ge=1, le=8)
    base_rent: float = Field(default=8500.0, ge=0.0)
    has_attached_bathroom: bool = True
    has_ac: bool = False
    has_balcony: bool = False


class RoomTransferRequest(BaseModel):
    customer_id: int = Field(..., gt=0)
    new_pg_id: int = Field(..., gt=0)
    new_room_no: str = Field(..., min_length=1, max_length=20)
    new_bed_no: Optional[str] = Field(None, max_length=20)
    new_monthly_rent: Optional[float] = Field(None, ge=0.0)
    reason: Optional[str] = None


class BedCustomerInfo(BaseModel):
    id: int
    name: str
    phone: str
    monthly_rent: float
    joining_date: str
    status: str


class BedSlot(BaseModel):
    bed_no: str
    is_occupied: bool
    customer: Optional[BedCustomerInfo] = None


class RoomDetailItem(BaseModel):
    id: int
    pg_id: int
    pg_name: str
    room_number: str
    floor: str
    sharing_type: int
    base_rent: float
    has_attached_bathroom: bool
    has_ac: bool
    has_balcony: bool
    total_beds: int
    occupied_count: int
    vacant_count: int
    status: str
    beds: List[BedSlot]


class FloorSection(BaseModel):
    floor_name: str
    total_rooms: int
    total_beds: int
    occupied_beds: int
    vacant_beds: int
    rooms: List[RoomDetailItem]


class MatrixSummary(BaseModel):
    total_properties: int
    total_rooms: int
    total_capacity_beds: int
    occupied_beds: int
    vacant_beds: int
    occupancy_rate_percent: float


class OccupancyMatrixResponse(BaseModel):
    pg_id: Optional[int] = None
    pg_name: Optional[str] = None
    summary: MatrixSummary
    floors: List[FloorSection]


class RoomResponse(BaseModel):
    id: int
    pg_id: int
    pg_name: str
    room_number: str
    floor: str
    sharing_type: int
    base_rent: float
    has_attached_bathroom: bool
    has_ac: bool
    has_balcony: bool
    total_beds: int
    occupied_count: int
    vacant_count: int
    status: str
    created_at: datetime
