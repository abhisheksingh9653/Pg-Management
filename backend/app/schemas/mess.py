from datetime import date, datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


# ============================================================================
# 1. MESS MENU SCHEMAS
# ============================================================================

class MessMenuBase(BaseModel):
    day_of_week: str = Field(..., description="Day of week (Monday, Tuesday, etc.)")
    meal_type: str = Field(..., description="Breakfast, Lunch, Snacks, Dinner")
    title: str = Field(..., max_length=100, description="Headline dish name")
    items_description: Optional[str] = Field(None, description="Detailed items & accompaniments")
    dietary_type: str = Field("Veg", description="Veg, Non-Veg, or Egg")
    is_special: bool = Field(False, description="Flag for special weekend or festival meals")
    timings: Optional[str] = Field(None, description="Serving window hours")


class MessMenuCreate(MessMenuBase):
    pg_id: int


class MessMenuUpdate(BaseModel):
    title: Optional[str] = None
    items_description: Optional[str] = None
    dietary_type: Optional[str] = None
    is_special: Optional[bool] = None
    timings: Optional[str] = None


class MessMenuResponse(MessMenuBase):
    id: int
    pg_id: int
    pg_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DayMenu(BaseModel):
    day: str
    meals: Dict[str, Optional[MessMenuResponse]]  # e.g. {"Breakfast": ..., "Lunch": ...}
    meal_list: Optional[List[MessMenuResponse]] = None


class WeeklyMenuResponse(BaseModel):
    pg_id: int
    pg_name: str
    schedule: List[DayMenu]
    days: Optional[List[DayMenu]] = None
    total_items: int = 0


# ============================================================================
# 2. MEAL ATTENDANCE & HEADCOUNT SCHEMAS
# ============================================================================

class MealAttendanceRecord(BaseModel):
    customer_id: int
    customer_name: str
    phone: Optional[str] = None
    room_no: Optional[str] = None
    bed_no: Optional[str] = None
    pg_id: Optional[int] = None
    pg_name: Optional[str] = None
    meal_type: str = "Dinner"
    status: str = "Attended"  # Attended, Skipped, Leave
    marked_by: str = "Caretaker"
    is_on_leave: bool = False
    meals: Optional[Dict[str, str]] = None


class MealAttendanceBatchRequest(BaseModel):
    pg_id: int
    date: date
    meal_type: str  # Breakfast, Lunch, Snacks, Dinner
    attendance_list: Optional[List[dict]] = None  # list of {"customer_id": int, "status": str}
    attendances: Optional[List[dict]] = None


class HeadcountBreakdown(BaseModel):
    meal_type: str
    menu_title: Optional[str] = None
    planned_menu: Optional[str] = None
    items: Optional[str] = None
    timings: Optional[str] = None
    expected_diners: int = 0
    expected_headcount: int = 0
    attending_count: int = 0
    skipped_count: int = 0
    on_leave_count: int = 0
    leave_count: int = 0
    total_active_residents: int = 0


class DailyHeadcountResponse(BaseModel):
    date: date
    pg_id: int
    pg_name: str
    total_active_residents: int
    headcount: Dict[str, HeadcountBreakdown]
    attending_residents: List[MealAttendanceRecord]
    residents: Optional[List[MealAttendanceRecord]] = None


class MessStatsResponse(BaseModel):
    today_date: date
    total_active_residents: int
    today_breakfast_headcount: int
    breakfast_headcount: Optional[int] = None
    today_lunch_headcount: int
    lunch_headcount: Optional[int] = None
    today_dinner_headcount: int
    dinner_headcount: Optional[int] = None
    residents_on_leave_today: int
    active_leaves_today: Optional[int] = None
    pending_leave_applications: int
    pending_leave_requests: Optional[int] = None
    approved_rebates_this_month: float
    total_rebate_estimated: Optional[float] = None
    total_meals_saved_this_month: int



# ============================================================================
# 3. MEAL LEAVE & REBATE SCHEMAS
# ============================================================================

class MealLeaveCreate(BaseModel):
    customer_id: Optional[int] = None  # Admin can specify, or derived from tenant token
    start_date: date
    end_date: date
    meals_affected: str = "All"  # All, Lunch Only, Dinner Only, etc.
    reason: Optional[str] = None


class MealLeaveUpdate(BaseModel):
    status: Optional[str] = None  # Approved, Rejected, Cancelled
    rebate_eligible: Optional[bool] = None
    rebate_amount_per_day: Optional[float] = None
    is_rebate_credited: Optional[bool] = None
    admin_notes: Optional[str] = None


class MealLeaveResponse(BaseModel):
    id: int
    pg_id: int
    pg_name: Optional[str] = None
    customer_id: int
    customer_name: str
    customer_phone: str
    room_no: Optional[str] = None
    bed_no: Optional[str] = None
    start_date: date
    end_date: date
    total_days: int
    meals_affected: str
    reason: Optional[str] = None
    status: str
    rebate_eligible: bool
    rebate_amount_per_day: float
    total_rebate_amount: float
    is_rebate_credited: bool
    admin_notes: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# 4. RESIDENT TENANT PORTAL SCHEMAS
# ============================================================================

class TenantMealOptOutRequest(BaseModel):
    date: date
    meal_type: str  # Breakfast, Lunch, Snacks, Dinner
    status: str = "Skipped"  # Skipped or Attended
    notes: Optional[str] = None


class TenantMealStatusResponse(BaseModel):
    today_date: date
    today_day: str
    day_of_week: Optional[str] = None
    today_menu: Dict[str, Optional[MessMenuResponse]]
    today_attendance: Dict[str, str]  # e.g. {"Breakfast": "Attended", "Dinner": "Skipped"}
    active_leave: Optional[MealLeaveResponse] = None
    rebate_credited_this_month: float = 0.0
    meals_today: Optional[List[dict]] = None


# ============================================================================
# 5. KITCHEN PREPARATION SHEET
# ============================================================================

class KitchenPrepSheetResponse(BaseModel):
    date: date
    day: str
    day_of_week: Optional[str] = None
    property_name: str
    pg_name: Optional[str] = None
    property_address: Optional[str] = None
    total_capacity: int
    total_residents: Optional[int] = None
    meals: List[HeadcountBreakdown]
    dietary_summary: Dict[str, int]  # {"Veg": ..., "Non-Veg": ..., "Egg": ...}
    absent_residents: Optional[List[dict]] = None
    notes: Optional[str] = None
