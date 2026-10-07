"""
Vendor Directory, Maintenance Work Orders & AMC Contracts Schemas
"""

from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class VendorBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, description="Vendor or Contractor Business Name")
    category: str = Field(..., max_length=50, description="Plumbing, Electrical, HVAC, Pest Control, Lift, DG, etc.")
    contact_person: Optional[str] = Field(None, max_length=100)
    phone: str = Field(..., min_length=7, max_length=20, description="Primary contact phone or mobile")
    email: Optional[str] = Field(None, max_length=100)
    address: Optional[str] = None
    gstin: Optional[str] = Field(None, max_length=20)
    bank_details: Optional[str] = Field(None, max_length=150, description="Bank Account, IFSC, or UPI ID")
    rating: float = Field(5.0, ge=1.0, le=5.0)
    status: str = Field("Active", description="Active, Inactive, Blacklisted")
    notes: Optional[str] = None


class VendorCreate(VendorBase):
    pg_id: int = Field(..., description="Target PG property ID")


class VendorUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    gstin: Optional[str] = None
    bank_details: Optional[str] = None
    rating: Optional[float] = Field(None, ge=1.0, le=5.0)
    status: Optional[str] = None
    notes: Optional[str] = None


class VendorResponse(VendorBase):
    id: int
    pg_id: int
    pg_name: Optional[str] = None
    active_work_orders_count: int = 0
    active_amc_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# WORK ORDERS SCHEMAS
# ============================================================================

class WorkOrderBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=150)
    description: Optional[str] = None
    category: str = Field(..., max_length=50)
    priority: str = Field("Medium", description="Low, Medium, High, Critical / Emergency")
    room_number: Optional[str] = Field(None, max_length=50)
    related_complaint_id: Optional[int] = None
    related_asset_id: Optional[int] = None
    estimated_cost: float = Field(0.0, ge=0.0)
    final_cost: float = Field(0.0, ge=0.0)
    scheduled_date: Optional[date] = None
    notes: Optional[str] = None


class WorkOrderCreate(WorkOrderBase):
    pg_id: int
    vendor_id: Optional[int] = None


class WorkOrderUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    priority: Optional[str] = None
    vendor_id: Optional[int] = None
    room_number: Optional[str] = None
    estimated_cost: Optional[float] = Field(None, ge=0.0)
    final_cost: Optional[float] = Field(None, ge=0.0)
    status: Optional[str] = None
    scheduled_date: Optional[date] = None
    completed_at: Optional[datetime] = None
    invoice_number: Optional[str] = None
    notes: Optional[str] = None


class WorkOrderInvoiceRequest(BaseModel):
    final_cost: float = Field(..., ge=0.0, description="Final billed amount for work order")
    invoice_number: Optional[str] = Field(None, description="Vendor tax invoice or bill number")
    payment_mode: str = Field("UPI", description="UPI, Cash, Bank Transfer, Cheque")
    auto_create_expense: bool = Field(True, description="Automatically record entry in financial Expense Ledger")


class WorkOrderResponse(BaseModel):
    id: int
    work_order_number: str
    pg_id: int
    pg_name: Optional[str] = None
    vendor_id: Optional[int] = None
    vendor_name: Optional[str] = None
    vendor_phone: Optional[str] = None
    vendor_category: Optional[str] = None
    title: str
    description: Optional[str] = None
    category: str
    priority: str
    room_number: Optional[str] = None
    related_complaint_id: Optional[int] = None
    related_asset_id: Optional[int] = None
    estimated_cost: float
    final_cost: float
    status: str
    scheduled_date: Optional[date] = None
    completed_at: Optional[datetime] = None
    expense_id: Optional[int] = None
    invoice_number: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# AMC CONTRACTS & SERVICE LOGS SCHEMAS
# ============================================================================

class AMCServiceLogBase(BaseModel):
    service_date: date
    technician_name: Optional[str] = Field(None, max_length=100)
    work_summary: str = Field(..., min_length=3)
    parts_replaced: Optional[str] = None
    additional_charges: float = Field(0.0, ge=0.0)
    supervisor_signoff: Optional[str] = Field(None, max_length=100)


class AMCServiceLogCreate(AMCServiceLogBase):
    update_next_service_due_days: Optional[int] = Field(None, ge=1, le=365, description="Auto-calculate next service due date")


class AMCServiceLogResponse(AMCServiceLogBase):
    id: int
    amc_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AMCContractBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=150)
    equipment_name: str = Field(..., min_length=2, max_length=100)
    service_scope: Optional[str] = None
    start_date: date
    end_date: date
    service_frequency: str = Field("Monthly", description="Monthly, Bi-Monthly, Quarterly, Half-Yearly, Annual")
    annual_fee: float = Field(0.0, ge=0.0)
    notes: Optional[str] = None


class AMCContractCreate(AMCContractBase):
    pg_id: int
    vendor_id: int
    next_service_due: Optional[date] = None
    record_initial_expense: bool = Field(False, description="Automatically record contract fee in Expense Ledger")


class AMCContractUpdate(BaseModel):
    title: Optional[str] = None
    equipment_name: Optional[str] = None
    service_scope: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    service_frequency: Optional[str] = None
    annual_fee: Optional[float] = Field(None, ge=0.0)
    last_service_date: Optional[date] = None
    next_service_due: Optional[date] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class AMCContractRenewRequest(BaseModel):
    new_start_date: Optional[date] = None
    new_end_date: Optional[date] = None
    annual_fee: Optional[float] = Field(None, ge=0.0)
    service_frequency: Optional[str] = None
    notes: Optional[str] = None


class AMCContractResponse(AMCContractBase):
    id: int
    contract_number: str
    pg_id: int
    pg_name: Optional[str] = None
    vendor_id: int
    vendor_name: Optional[str] = None
    vendor_phone: Optional[str] = None
    vendor_category: Optional[str] = None
    last_service_date: Optional[date] = None
    next_service_due: Optional[date] = None
    status: str
    renewal_parent_id: Optional[int] = None
    expense_id: Optional[int] = None
    days_until_expiry: Optional[int] = None
    days_until_next_service: Optional[int] = None
    service_logs: List[AMCServiceLogResponse] = []
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# KPI DESK METRICS
# ============================================================================

class VendorDeskStatsResponse(BaseModel):
    total_vendors: int
    active_vendors: int
    active_work_orders: int
    emergency_work_orders: int
    completed_work_orders: int
    active_amc_contracts: int
    amc_services_due_soon: int
    total_maintenance_expenses: float
