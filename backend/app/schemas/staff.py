"""
Pydantic Schemas for Staff, Housekeeping & Service Task Roster
"""

from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, Field


# ============================================================================
# STAFF MEMBER SCHEMAS
# ============================================================================

class StaffMemberCreate(BaseModel):
    pg_id: Optional[int] = None
    name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., min_length=10, max_length=15)
    role: str = Field(..., description="Housekeeping, Cook, Security Guard, Electrician, Plumber, Caretaker")
    shift_timings: Optional[str] = "Morning (08:00 - 16:00)"
    monthly_salary: float = Field(default=12000.0, ge=0)
    status: Optional[str] = "active"  # "active", "on_leave", "inactive"
    joining_date: Optional[date] = None
    id_proof_number: Optional[str] = None
    notes: Optional[str] = None


class StaffMemberUpdate(BaseModel):
    pg_id: Optional[int] = None
    name: Optional[str] = None
    phone: Optional[str] = None
    role: Optional[str] = None
    shift_timings: Optional[str] = None
    monthly_salary: Optional[float] = None
    status: Optional[str] = None
    joining_date: Optional[date] = None
    id_proof_number: Optional[str] = None
    notes: Optional[str] = None


class StaffMemberResponse(BaseModel):
    id: int
    pg_id: Optional[int] = None
    pg_name: Optional[str] = "All Properties"
    name: str
    phone: str
    role: str
    shift_timings: str
    monthly_salary: float
    status: str
    joining_date: date
    id_proof_number: Optional[str] = None
    notes: Optional[str] = None
    active_tasks_count: int = 0
    created_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# HOUSEKEEPING REQUEST SCHEMAS
# ============================================================================

class HousekeepingRequestCreate(BaseModel):
    pg_id: Optional[int] = None
    customer_id: Optional[int] = None
    room_number: Optional[str] = None
    service_type: str = Field(default="Room Cleaning", description="Room Cleaning, Deep Bathroom Clean, Bed Linen Change, Dusting & Mopping, Trash Disposal")
    requested_date: Optional[date] = None
    time_slot: Optional[str] = "Morning (09:00 - 12:00)"
    special_instructions: Optional[str] = None


class HousekeepingRequestAssign(BaseModel):
    assigned_staff_id: int
    status: Optional[str] = "Assigned"


class HousekeepingRequestStatusUpdate(BaseModel):
    status: str = Field(..., description="Requested, Assigned, In Progress, Completed, Cancelled")
    completion_notes: Optional[str] = None


class HousekeepingRequestReview(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    feedback: Optional[str] = None


class HousekeepingRequestResponse(BaseModel):
    id: int
    pg_id: int
    pg_name: Optional[str] = None
    customer_id: int
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    room_number: str
    service_type: str
    requested_date: date
    time_slot: str
    special_instructions: Optional[str] = None
    assigned_staff_id: Optional[int] = None
    assigned_staff_name: Optional[str] = None
    assigned_staff_role: Optional[str] = None
    status: str
    completed_at: Optional[datetime] = None
    completion_notes: Optional[str] = None
    rating: Optional[int] = None
    feedback: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# SALARY DISBURSEMENT SCHEMAS
# ============================================================================

class StaffSalaryPaymentCreate(BaseModel):
    staff_id: int
    pg_id: Optional[int] = None
    salary_month: str = Field(..., pattern=r"^\d{4}-\d{2}$", description="YYYY-MM")
    amount: float = Field(..., gt=0)
    payment_date: Optional[date] = None
    payment_mode: Optional[str] = "UPI"
    transaction_ref: Optional[str] = None
    notes: Optional[str] = None
    sync_to_expenses: bool = False  # Automatically log as property Expense under Salaries


class StaffSalaryPaymentResponse(BaseModel):
    id: int
    staff_id: int
    staff_name: str
    staff_role: str
    pg_id: Optional[int] = None
    pg_name: Optional[str] = None
    salary_month: str
    amount: float
    payment_date: date
    payment_mode: str
    transaction_ref: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# OVERVIEW & METRIC SCHEMAS
# ============================================================================

class StaffStatsResponse(BaseModel):
    total_staff: int
    active_staff: int
    pending_housekeeping_requests: int
    completed_today: int
    average_rating: float
    total_wages_this_month: float
