"""
Router for Asset & Inventory Management Desk
Handles room appliances, furniture tagging, maintenance logs, and physical condition audits.
"""

import csv
import io
import random
from datetime import datetime, date, timedelta
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session
from sqlalchemy import or_, func

from app.database import get_db
from app.models.user import User
from app.models.pg import PG
from app.models.expense import Expense
from app.models.asset import PGAsset, AssetMaintenanceLog, AssetAuditItem
from app.schemas.asset import (
    AssetCreate,
    AssetUpdate,
    AssetResponse,
    AssetMaintenanceLogCreate,
    AssetMaintenanceLogResponse,
    AssetAuditItemCreate,
    AssetAuditItemResponse,
    AssetStatsResponse,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/assets", tags=["Asset & Inventory Management"])


# ============================================================================
# HELPER SERIALIZERS
# ============================================================================

def serialize_asset(a: PGAsset) -> AssetResponse:
    today_val = date.today()
    is_valid = bool(a.warranty_expiry and a.warranty_expiry >= today_val)
    days_left = (a.warranty_expiry - today_val).days if a.warranty_expiry else None
    m_cost = sum(float(m.cost or 0.0) for m in (a.maintenance_logs or []))

    return AssetResponse(
        id=a.id,
        pg_id=a.pg_id,
        pg_name=a.pg.name if a.pg else "Unknown Property",
        asset_tag=a.asset_tag,
        name=a.name,
        category=a.category,
        location_type=a.location_type or "Room",
        room_number=a.room_number,
        brand=a.brand,
        model_number=a.model_number,
        serial_number=a.serial_number,
        purchase_date=a.purchase_date,
        purchase_cost=float(a.purchase_cost or 0.0),
        warranty_expiry=a.warranty_expiry,
        is_warranty_valid=is_valid,
        days_to_warranty_expiry=days_left,
        status=a.status or "Operational",
        condition=a.condition or "Good",
        last_inspected_at=a.last_inspected_at,
        notes=a.notes,
        total_maintenance_cost=round(m_cost, 2),
        created_at=a.created_at or datetime.utcnow(),
    )


def serialize_maintenance(m: AssetMaintenanceLog) -> AssetMaintenanceLogResponse:
    return AssetMaintenanceLogResponse(
        id=m.id,
        asset_id=m.asset_id,
        asset_name=m.asset.name if m.asset else "Unknown Asset",
        asset_tag=m.asset.asset_tag if m.asset else "N/A",
        pg_id=m.pg_id,
        service_type=m.service_type,
        service_date=m.service_date or date.today(),
        cost=float(m.cost or 0.0),
        technician_name=m.technician_name,
        technician_phone=m.technician_phone,
        work_summary=m.work_summary,
        next_service_due=m.next_service_due,
        synced_expense_id=m.synced_expense_id,
        created_at=m.created_at or datetime.utcnow(),
    )


def serialize_audit(au: AssetAuditItem) -> AssetAuditItemResponse:
    return AssetAuditItemResponse(
        id=au.id,
        asset_id=au.asset_id,
        asset_name=au.asset.name if au.asset else "Unknown Asset",
        asset_tag=au.asset.asset_tag if au.asset else "N/A",
        pg_id=au.pg_id,
        audit_date=au.audit_date or date.today(),
        audited_by=au.audited_by or "Caretaker Desk",
        condition_found=au.condition_found,
        action_required=au.action_required or "None",
        estimated_penalty=float(au.estimated_penalty or 0.0),
        notes=au.notes,
        created_at=au.created_at or datetime.utcnow(),
    )


# ============================================================================
# STATS & METRICS
# ============================================================================

@router.get("/stats", response_model=AssetStatsResponse)
def get_asset_stats(
    pg_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns dashboard overview metrics for total assets, operational health, value, and warranty alerts.
    """
    q = db.query(PGAsset)
    if pg_id:
        q = q.filter(PGAsset.pg_id == pg_id)

    all_assets = q.all()
    total_assets = len(all_assets)
    operational = len([a for a in all_assets if a.status == "Operational"])
    under_maint = len([a for a in all_assets if a.status == "Under Maintenance"])
    damaged = len([a for a in all_assets if a.status in ("Damaged", "Broken") or a.condition in ("Needs Repair", "Broken")])
    total_val = sum(float(a.purchase_cost or 0.0) for a in all_assets)

    today_val = date.today()
    thirty_days_later = today_val + timedelta(days=30)
    warranty_soon = len([
        a for a in all_assets
        if a.warranty_expiry and today_val <= a.warranty_expiry <= thirty_days_later
    ])

    current_month_str = today_val.strftime("%Y-%m")
    m_spent = (
        db.query(func.coalesce(func.sum(AssetMaintenanceLog.cost), 0.0))
        .filter(func.strftime("%Y-%m", AssetMaintenanceLog.service_date) == current_month_str)
        .scalar()
    ) or 0.0

    return AssetStatsResponse(
        total_assets=total_assets,
        operational_assets=operational,
        under_maintenance=under_maint,
        damaged_or_broken=damaged,
        total_asset_value=round(total_val, 2),
        warranty_expiring_soon=warranty_soon,
        maintenance_spent_this_month=round(float(m_spent), 2),
    )


# ============================================================================
# WARRANTY ALERTS & ROOM INVENTORY (STATIC PATHS BEFORE ID)
# ============================================================================

@router.get("/warranty-alerts", response_model=List[AssetResponse])
def get_warranty_alerts(
    pg_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lists assets whose warranty is either expired or expiring within the next 45 days.
    """
    today_val = date.today()
    limit_val = today_val + timedelta(days=45)

    q = db.query(PGAsset).filter(
        PGAsset.warranty_expiry != None,
        PGAsset.warranty_expiry <= limit_val,
    )
    if pg_id:
        q = q.filter(PGAsset.pg_id == pg_id)

    items = q.order_by(PGAsset.warranty_expiry.asc()).all()
    return [serialize_asset(a) for a in items]


@router.get("/room-inventory")
def get_room_inventory_breakdown(
    pg_id: Optional[int] = None,
    room_number: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns inventory for a given PG.
    If room_number is specified, returns a flat List of assets in that room.
    Otherwise returns inventory grouped by room number and common areas.
    """
    q = db.query(PGAsset)
    if pg_id:
        q = q.filter(PGAsset.pg_id == pg_id)
    if room_number:
        clean_room = room_number.strip()
        items = q.filter(PGAsset.room_number == clean_room).order_by(PGAsset.name.asc()).all()
        return [serialize_asset(a) for a in items]

    assets = q.order_by(PGAsset.room_number.asc()).all()
    breakdown = {}
    for a in assets:
        loc = f"Room {a.room_number}" if a.room_number else (a.location_type or "Common Area")
        if loc not in breakdown:
            breakdown[loc] = []
        breakdown[loc].append({
            "id": a.id,
            "asset_tag": a.asset_tag,
            "name": a.name,
            "category": a.category,
            "status": a.status,
            "condition": a.condition,
        })
    return breakdown


@router.get("/export")
def export_assets_csv(
    pg_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Streams downloadable CSV register of all property assets with serials, warranties, and costs.
    """
    q = db.query(PGAsset)
    if pg_id:
        q = q.filter(PGAsset.pg_id == pg_id)

    items = q.order_by(PGAsset.room_number.asc(), PGAsset.name.asc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Asset Tag",
        "Name",
        "Category",
        "Property",
        "Location Type",
        "Room Number",
        "Brand",
        "Model Number",
        "Serial Number",
        "Purchase Date",
        "Purchase Cost (Rs.)",
        "Warranty Expiry",
        "Status",
        "Condition",
        "Last Inspected",
        "Total Maintenance Cost (Rs.)",
    ])

    for a in items:
        m_cost = sum(float(m.cost or 0.0) for m in (a.maintenance_logs or []))
        writer.writerow([
            a.asset_tag,
            a.name,
            a.category,
            a.pg.name if a.pg else "N/A",
            a.location_type,
            a.room_number or "Common Area",
            a.brand or "",
            a.model_number or "",
            a.serial_number or "",
            str(a.purchase_date) if a.purchase_date else "",
            f"{a.purchase_cost:.2f}",
            str(a.warranty_expiry) if a.warranty_expiry else "None",
            a.status,
            a.condition,
            str(a.last_inspected_at) if a.last_inspected_at else "",
            f"{m_cost:.2f}",
        ])

    csv_data = output.getvalue()
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=pg_assets_register_{date.today().strftime('%Y%m%d')}.csv"},
    )


# ============================================================================
# ASSET CRUD
# ============================================================================

@router.get("", response_model=List[AssetResponse])
def list_assets(
    pg_id: Optional[int] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    condition: Optional[str] = None,
    room_number: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List assets with optional filters for property, category, room, condition, and keyword search.
    """
    q = db.query(PGAsset)

    if pg_id:
        q = q.filter(PGAsset.pg_id == pg_id)
    if category and category != "All":
        q = q.filter(PGAsset.category == category)
    if status and status != "All":
        q = q.filter(PGAsset.status == status)
    if condition and condition != "All":
        q = q.filter(PGAsset.condition == condition)
    if room_number and room_number != "All":
        q = q.filter(PGAsset.room_number == room_number)
    if search:
        pat = f"%{search.strip()}%"
        q = q.filter(
            or_(
                PGAsset.name.ilike(pat),
                PGAsset.asset_tag.ilike(pat),
                PGAsset.serial_number.ilike(pat),
                PGAsset.brand.ilike(pat),
                PGAsset.room_number.ilike(pat),
            )
        )

    items = q.order_by(PGAsset.room_number.asc(), PGAsset.name.asc()).all()
    return [serialize_asset(a) for a in items]


@router.post("", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
def create_asset(
    payload: AssetCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Registers a new physical asset in the PG inventory.
    """
    pg = db.query(PG).filter(PG.id == payload.pg_id).first()
    if not pg:
        raise HTTPException(status_code=404, detail="Selected Property not found.")

    # Auto-generate asset tag if missing
    tag = payload.asset_tag
    if not tag or not tag.strip():
        cat_prefix = payload.category[:2].upper() if payload.category else "AS"
        rand_suffix = random.randint(1000, 9999)
        room_tag = f"-R{payload.room_number}" if payload.room_number else ""
        tag = f"AST-{cat_prefix}{room_tag}-{rand_suffix}"

    # Ensure uniqueness
    existing = db.query(PGAsset).filter(PGAsset.asset_tag == tag).first()
    if existing:
        tag = f"{tag}-{random.randint(10, 99)}"

    asset = PGAsset(
        pg_id=payload.pg_id,
        asset_tag=tag.strip(),
        name=payload.name.strip(),
        category=payload.category,
        location_type=payload.location_type or "Room",
        room_number=payload.room_number.strip() if payload.room_number else None,
        brand=payload.brand.strip() if payload.brand else None,
        model_number=payload.model_number.strip() if payload.model_number else None,
        serial_number=payload.serial_number.strip() if payload.serial_number else None,
        purchase_date=payload.purchase_date,
        purchase_cost=payload.purchase_cost,
        warranty_expiry=payload.warranty_expiry,
        status=payload.status or "Operational",
        condition=payload.condition or "Good",
        notes=payload.notes,
        created_at=datetime.utcnow(),
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return serialize_asset(asset)


@router.get("/{id:int}", response_model=AssetResponse)
def get_asset_by_id(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    asset = db.query(PGAsset).filter(PGAsset.id == id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found.")
    return serialize_asset(asset)


@router.put("/{id:int}", response_model=AssetResponse)
def update_asset(
    id: int,
    payload: AssetUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    asset = db.query(PGAsset).filter(PGAsset.id == id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found.")

    if payload.pg_id is not None:
        asset.pg_id = payload.pg_id
    if payload.asset_tag is not None:
        asset.asset_tag = payload.asset_tag.strip()
    if payload.name is not None:
        asset.name = payload.name.strip()
    if payload.category is not None:
        asset.category = payload.category
    if payload.location_type is not None:
        asset.location_type = payload.location_type
    if payload.room_number is not None:
        asset.room_number = payload.room_number.strip() if payload.room_number else None
    if payload.brand is not None:
        asset.brand = payload.brand.strip() if payload.brand else None
    if payload.model_number is not None:
        asset.model_number = payload.model_number.strip() if payload.model_number else None
    if payload.serial_number is not None:
        asset.serial_number = payload.serial_number.strip() if payload.serial_number else None
    if payload.purchase_date is not None:
        asset.purchase_date = payload.purchase_date
    if payload.purchase_cost is not None:
        asset.purchase_cost = payload.purchase_cost
    if payload.warranty_expiry is not None:
        asset.warranty_expiry = payload.warranty_expiry
    if payload.status is not None:
        asset.status = payload.status
    if payload.condition is not None:
        asset.condition = payload.condition
    if payload.last_inspected_at is not None:
        asset.last_inspected_at = payload.last_inspected_at
    if payload.notes is not None:
        asset.notes = payload.notes

    db.commit()
    db.refresh(asset)
    return serialize_asset(asset)


@router.delete("/{id:int}")
def delete_asset(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    asset = db.query(PGAsset).filter(PGAsset.id == id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found.")

    db.delete(asset)
    db.commit()
    return {"message": "Asset removed successfully from inventory.", "success": True}


# ============================================================================
# MAINTENANCE LOGS
# ============================================================================

@router.post("/{id:int}/maintenance", response_model=AssetMaintenanceLogResponse, status_code=status.HTTP_201_CREATED)
def record_asset_maintenance(
    id: int,
    payload: AssetMaintenanceLogCreate,
    sync_to_expenses: Optional[bool] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Log servicing, repairs, or maintenance work on an asset.
    Optionally auto-syncs the maintenance cost into Property Expenses under 'Maintenance & Repairs'.
    """
    asset = db.query(PGAsset).filter(PGAsset.id == id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found.")

    should_sync = sync_to_expenses if sync_to_expenses is not None else payload.sync_to_expenses
    synced_exp_id = None
    if should_sync and payload.cost > 0:
        exp_date = payload.service_date or date.today()
        new_exp = Expense(
            pg_id=asset.pg_id,
            owner_id=current_user.id,
            title=f"Asset Maintenance: {asset.name} ({asset.asset_tag})",
            category="Maintenance & Repairs",
            amount=payload.cost,
            expense_date=exp_date,
            billing_month=exp_date.strftime("%Y-%m"),
            payment_mode="UPI",
            reference_number=f"SRV-{asset.asset_tag}",
            notes=f"Service: {payload.service_type}. Technician: {payload.technician_name or 'N/A'}. Work: {payload.work_summary}",
            created_at=datetime.utcnow(),
        )
        db.add(new_exp)
        db.flush()
        synced_exp_id = new_exp.id

    log_entry = AssetMaintenanceLog(
        asset_id=asset.id,
        pg_id=asset.pg_id,
        service_type=payload.service_type,
        service_date=payload.service_date or date.today(),
        cost=payload.cost,
        technician_name=payload.technician_name,
        technician_phone=payload.technician_phone,
        work_summary=payload.work_summary,
        next_service_due=payload.next_service_due,
        synced_expense_id=synced_exp_id,
        created_at=datetime.utcnow(),
    )
    db.add(log_entry)

    # Update asset operational health and last inspected date
    asset.status = "Operational"
    asset.condition = "Good"
    asset.last_inspected_at = payload.service_date or date.today()

    db.commit()
    db.refresh(log_entry)
    return serialize_maintenance(log_entry)


@router.get("/{id:int}/maintenance", response_model=List[AssetMaintenanceLogResponse])
def list_asset_maintenance_logs(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    asset = db.query(PGAsset).filter(PGAsset.id == id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found.")

    logs = (
        db.query(AssetMaintenanceLog)
        .filter(AssetMaintenanceLog.asset_id == id)
        .order_by(AssetMaintenanceLog.service_date.desc(), AssetMaintenanceLog.id.desc())
        .all()
    )
    return [serialize_maintenance(m) for m in logs]


# ============================================================================
# AUDIT ITEMS
# ============================================================================

@router.post("/{id:int}/audit", response_model=AssetAuditItemResponse, status_code=status.HTTP_201_CREATED)
def record_asset_audit(
    id: int,
    payload: AssetAuditItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Log a physical inspection/audit of an asset.
    Updates the asset's current condition and inspection timestamp.
    """
    asset = db.query(PGAsset).filter(PGAsset.id == id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found.")

    audit_entry = AssetAuditItem(
        asset_id=asset.id,
        pg_id=asset.pg_id,
        audit_date=payload.audit_date or date.today(),
        audited_by=payload.audited_by or getattr(current_user, "username", "Admin") or "Inspector",
        condition_found=payload.condition_found,
        action_required=payload.action_required or "None",
        estimated_penalty=payload.estimated_penalty or 0.0,
        notes=payload.notes,
        created_at=datetime.utcnow(),
    )
    db.add(audit_entry)

    # Reflect updated condition onto asset master record
    asset.condition = payload.condition_found
    asset.last_inspected_at = payload.audit_date or date.today()
    if payload.condition_found in ("Damaged / Broken", "Missing"):
        asset.status = "Damaged"
    elif payload.condition_found == "Needs Servicing":
        asset.status = "Under Maintenance"

    db.commit()
    db.refresh(audit_entry)
    return serialize_audit(audit_entry)


@router.get("/{id:int}/audit", response_model=List[AssetAuditItemResponse])
def list_asset_audit_history(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    asset = db.query(PGAsset).filter(PGAsset.id == id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found.")

    audits = (
        db.query(AssetAuditItem)
        .filter(AssetAuditItem.asset_id == id)
        .order_by(AssetAuditItem.audit_date.desc(), AssetAuditItem.id.desc())
        .all()
    )
    return [serialize_audit(au) for au in audits]
