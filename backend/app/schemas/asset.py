"""
Pydantic Schemas for Asset & Inventory Management Desk
"""

from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict


# ============================================================================
# ASSET SCHEMAS
# ============================================================================

class AssetCreate(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    pg_id: int
    asset_tag: Optional[str] = None
    name: str = Field(..., min_length=2, max_length=100)
    category: str = Field(
        ...,
        description="Electronics & Appliances, Furniture & Fixtures, Plumbing & Sanitary, Kitchen & Dining, Safety & Security, Network & IT",
    )
    location_type: Optional[str] = "Room"
    room_number: Optional[str] = None
    brand: Optional[str] = None
    model_number: Optional[str] = None
    serial_number: Optional[str] = None
    purchase_date: Optional[date] = None
    purchase_cost: float = Field(default=0.0, ge=0)
    warranty_expiry: Optional[date] = None
    status: Optional[str] = "Operational"
    condition: Optional[str] = "Good"
    notes: Optional[str] = None


class AssetUpdate(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    pg_id: Optional[int] = None
    asset_tag: Optional[str] = None
    name: Optional[str] = None
    category: Optional[str] = None
    location_type: Optional[str] = None
    room_number: Optional[str] = None
    brand: Optional[str] = None
    model_number: Optional[str] = None
    serial_number: Optional[str] = None
    purchase_date: Optional[date] = None
    purchase_cost: Optional[float] = None
    warranty_expiry: Optional[date] = None
    status: Optional[str] = None
    condition: Optional[str] = None
    last_inspected_at: Optional[date] = None
    notes: Optional[str] = None


class AssetResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=(), from_attributes=True)

    id: int
    pg_id: int
    pg_name: Optional[str] = None
    asset_tag: str
    name: str
    category: str
    location_type: str
    room_number: Optional[str] = None
    brand: Optional[str] = None
    model_number: Optional[str] = None
    serial_number: Optional[str] = None
    purchase_date: Optional[date] = None
    purchase_cost: float
    warranty_expiry: Optional[date] = None
    is_warranty_valid: bool = False
    days_to_warranty_expiry: Optional[int] = None
    status: str
    condition: str
    last_inspected_at: Optional[date] = None
    notes: Optional[str] = None
    total_maintenance_cost: float = 0.0
    created_at: datetime


# ============================================================================
# MAINTENANCE LOG SCHEMAS
# ============================================================================

class AssetMaintenanceLogCreate(BaseModel):
    asset_id: Optional[int] = None
    service_type: str = Field(
        ...,
        description="Routine Servicing, Breakdown Repair, Deep Cleaning, Parts Replacement, Inspection",
    )
    service_date: Optional[date] = None
    cost: float = Field(default=0.0, ge=0)
    technician_name: Optional[str] = None
    technician_phone: Optional[str] = None
    work_summary: str = Field(..., min_length=3)
    next_service_due: Optional[date] = None
    sync_to_expenses: bool = False


class AssetMaintenanceLogResponse(BaseModel):
    id: int
    asset_id: int
    asset_name: Optional[str] = None
    asset_tag: Optional[str] = None
    pg_id: int
    service_type: str
    service_date: date
    cost: float
    technician_name: Optional[str] = None
    technician_phone: Optional[str] = None
    work_summary: str
    next_service_due: Optional[date] = None
    synced_expense_id: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# AUDIT ITEM SCHEMAS
# ============================================================================

class AssetAuditItemCreate(BaseModel):
    audit_date: Optional[date] = None
    audited_by: Optional[str] = None
    condition_found: str = Field(
        ...,
        description="Functional & Clean, Minor Wear, Needs Servicing, Damaged / Broken, Missing",
    )
    action_required: Optional[str] = "None"
    estimated_penalty: float = Field(default=0.0, ge=0)
    notes: Optional[str] = None


class AssetAuditItemResponse(BaseModel):
    id: int
    asset_id: int
    asset_name: Optional[str] = None
    asset_tag: Optional[str] = None
    pg_id: int
    audit_date: date
    audited_by: Optional[str] = None
    condition_found: str
    action_required: str
    estimated_penalty: float
    notes: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# METRICS & STATS SCHEMAS
# ============================================================================

class AssetStatsResponse(BaseModel):
    total_assets: int
    operational_assets: int
    under_maintenance: int
    damaged_or_broken: int
    total_asset_value: float
    warranty_expiring_soon: int
    maintenance_spent_this_month: float


# ============================================================================
# RESIDENT PORTAL REPORT
# ============================================================================

class TenantAssetReport(BaseModel):
    asset_id: int
    issue_description: Optional[str] = None
    defect_description: Optional[str] = None
    severity: Optional[str] = "Normal"  # "Low", "Normal", "Urgent"
    urgency: Optional[str] = None
