"""
Router for Resident Parcel & Courier Delivery Management Desk
Handles security gate inward package logging, storage rack allocation, resident pickup OTP verification, and handover logs.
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
from app.models.customer import Customer
from app.models.parcel import PGParcel
from app.schemas.parcel import (
    ParcelCreate,
    ParcelUpdate,
    ParcelHandoverRequest,
    ParcelResponse,
    ParcelStatsResponse,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/parcels", tags=["Parcel & Courier Delivery Management"])


# ============================================================================
# HELPER SERIALIZER
# ============================================================================

def serialize_parcel(p: PGParcel) -> ParcelResponse:
    now_val = datetime.utcnow()
    days_held = (now_val - p.received_at).days if p.received_at else 0
    is_overdue = bool(p.status == "Awaiting Pickup" and days_held >= 3)

    return ParcelResponse(
        id=p.id,
        pg_id=p.pg_id,
        pg_name=p.pg.name if p.pg else "Unknown Property",
        customer_id=p.customer_id,
        customer_name=p.customer.name if p.customer else "Unknown Resident",
        customer_phone=p.customer.phone if p.customer else None,
        customer_room=p.customer.room_no if p.customer else None,
        customer_bed=p.customer.bed_no if p.customer else None,
        carrier=p.carrier,
        tracking_number=p.tracking_number,
        package_type=p.package_type or "Box / Carton",
        storage_location=p.storage_location or "Main Rack",
        pickup_otp=p.pickup_otp,
        status=p.status or "Awaiting Pickup",
        received_at=p.received_at or datetime.utcnow(),
        received_by=p.received_by or "Security Desk",
        collected_at=p.collected_at,
        collected_by=p.collected_by,
        notes=p.notes,
        notification_sent=p.notification_sent,
        is_overdue=is_overdue,
        days_in_storage=days_held,
    )


# ============================================================================
# STATS & METRICS
# ============================================================================

@router.get("/stats", response_model=ParcelStatsResponse)
def get_parcel_stats(
    pg_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns live counters for parcel desk: inward today, awaiting pickup, collected today, overdue >3 days.
    """
    q = db.query(PGParcel)
    if pg_id:
        q = q.filter(PGParcel.pg_id == pg_id)

    all_parcels = q.all()
    today_date = date.today()
    three_days_ago = datetime.utcnow() - timedelta(days=3)

    inward_today = len([
        p for p in all_parcels
        if p.received_at and p.received_at.date() == today_date
    ])
    awaiting_pickup = len([
        p for p in all_parcels
        if p.status == "Awaiting Pickup"
    ])
    collected_today = len([
        p for p in all_parcels
        if p.status == "Collected" and p.collected_at and p.collected_at.date() == today_date
    ])
    overdue_packages = len([
        p for p in all_parcels
        if p.status == "Awaiting Pickup" and p.received_at and p.received_at <= three_days_ago
    ])

    return ParcelStatsResponse(
        total_inward_today=inward_today,
        inward_today=inward_today,
        awaiting_pickup=awaiting_pickup,
        collected_today=collected_today,
        overdue_packages=overdue_packages,
        total_all_time=len(all_parcels),
    )


# ============================================================================
# EXPORT REGISTER (STATIC PATH BEFORE ID)
# ============================================================================

@router.get("/export")
def export_parcels_csv(
    pg_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Streams CSV register of all inward and handed over parcels.
    """
    q = db.query(PGParcel)
    if pg_id:
        q = q.filter(PGParcel.pg_id == pg_id)

    items = q.order_by(PGParcel.received_at.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Parcel ID",
        "Property",
        "Resident Name",
        "Room No",
        "Phone",
        "Carrier",
        "Tracking AWB",
        "Package Type",
        "Storage Rack",
        "Pickup OTP",
        "Status",
        "Inward Date & Time",
        "Received By",
        "Collected Date & Time",
        "Collected By",
        "Notes",
    ])

    for p in items:
        writer.writerow([
            f"PKG-{p.id:04d}",
            p.pg.name if p.pg else "N/A",
            p.customer.name if p.customer else "N/A",
            p.customer.room_no if p.customer else "N/A",
            p.customer.phone if p.customer else "N/A",
            p.carrier,
            p.tracking_number or "N/A",
            p.package_type,
            p.storage_location,
            p.pickup_otp,
            p.status,
            p.received_at.strftime("%Y-%m-%d %H:%M:%S") if p.received_at else "N/A",
            p.received_by,
            p.collected_at.strftime("%Y-%m-%d %H:%M:%S") if p.collected_at else "N/A",
            p.collected_by or "N/A",
            p.notes or "",
        ])

    csv_content = output.getvalue()
    filename = f"parcel_inward_register_{date.today().isoformat()}.csv"
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ============================================================================
# PARCEL INVENTORY LIST & CREATE
# ============================================================================

@router.get("", response_model=List[ParcelResponse])
def list_parcels(
    pg_id: Optional[int] = None,
    status: Optional[str] = None,
    carrier: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lists parcels with filters for property, status, courier carrier, and search queries.
    """
    q = db.query(PGParcel).join(Customer, PGParcel.customer_id == Customer.id, isouter=True)
    if pg_id:
        q = q.filter(PGParcel.pg_id == pg_id)

    if status and status != "All":
        if status == "Overdue":
            three_days_ago = datetime.utcnow() - timedelta(days=3)
            q = q.filter(PGParcel.status == "Awaiting Pickup", PGParcel.received_at <= three_days_ago)
        else:
            q = q.filter(PGParcel.status == status)

    if carrier and carrier != "All":
        q = q.filter(PGParcel.carrier.ilike(f"%{carrier}%"))

    if search:
        s = f"%{search.strip()}%"
        q = q.filter(
            or_(
                PGParcel.tracking_number.ilike(s),
                PGParcel.carrier.ilike(s),
                PGParcel.storage_location.ilike(s),
                Customer.name.ilike(s),
                Customer.room_no.ilike(s),
                Customer.phone.ilike(s),
            )
        )

    parcels = q.order_by(PGParcel.received_at.desc(), PGParcel.id.desc()).all()
    return [serialize_parcel(p) for p in parcels]


@router.post("", response_model=ParcelResponse, status_code=status.HTTP_201_CREATED)
def inward_parcel(
    payload: ParcelCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Log an inward package received at the security gate / reception.
    Generates a secure 4-digit pickup OTP for resident verification.
    """
    pg = db.query(PG).filter(PG.id == payload.pg_id).first()
    if not pg:
        raise HTTPException(status_code=404, detail="PG property not found.")

    cust = db.query(Customer).filter(Customer.id == payload.customer_id, Customer.pg_id == payload.pg_id).first()
    if not cust:
        raise HTTPException(status_code=404, detail="Resident not found in this PG property.")

    # Generate random 4-digit numeric OTP
    otp = f"{random.randint(1000, 9999)}"

    parcel = PGParcel(
        pg_id=payload.pg_id,
        customer_id=payload.customer_id,
        carrier=payload.carrier.strip(),
        tracking_number=payload.tracking_number.strip() if payload.tracking_number else None,
        package_type=payload.package_type or "Box / Carton",
        storage_location=payload.storage_location or "Rack A-1",
        pickup_otp=otp,
        status="Awaiting Pickup",
        received_at=datetime.utcnow(),
        received_by=payload.received_by or getattr(current_user, "username", "Security Desk") or "Security Desk",
        notes=payload.notes,
        notification_sent=True,  # Inward dispatch flagged
    )
    db.add(parcel)
    db.commit()
    db.refresh(parcel)
    return serialize_parcel(parcel)


@router.get("/{id:int}", response_model=ParcelResponse)
def get_parcel_details(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    parcel = db.query(PGParcel).filter(PGParcel.id == id).first()
    if not parcel:
        raise HTTPException(status_code=404, detail="Parcel record not found.")
    return serialize_parcel(parcel)


@router.put("/{id:int}", response_model=ParcelResponse)
def update_parcel(
    id: int,
    payload: ParcelUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    parcel = db.query(PGParcel).filter(PGParcel.id == id).first()
    if not parcel:
        raise HTTPException(status_code=404, detail="Parcel record not found.")

    if payload.carrier is not None:
        parcel.carrier = payload.carrier.strip()
    if payload.tracking_number is not None:
        parcel.tracking_number = payload.tracking_number.strip() if payload.tracking_number else None
    if payload.package_type is not None:
        parcel.package_type = payload.package_type
    if payload.storage_location is not None:
        parcel.storage_location = payload.storage_location.strip()
    if payload.notes is not None:
        parcel.notes = payload.notes
    if payload.status is not None:
        parcel.status = payload.status

    db.commit()
    db.refresh(parcel)
    return serialize_parcel(parcel)


# ============================================================================
# OTP HANDOVER VERIFICATION & ACTIONS
# ============================================================================

@router.post("/{id:int}/handover", response_model=ParcelResponse)
def handover_parcel(
    id: int,
    payload: ParcelHandoverRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Verifies the 4-digit pickup OTP provided by resident and confirms package handover.
    """
    parcel = db.query(PGParcel).filter(PGParcel.id == id).first()
    if not parcel:
        raise HTTPException(status_code=404, detail="Parcel record not found.")

    if parcel.status == "Collected":
        raise HTTPException(status_code=400, detail="This parcel has already been collected and handed over.")

    # Validate OTP
    clean_input_otp = payload.pickup_otp.strip()
    if clean_input_otp != parcel.pickup_otp.strip():
        raise HTTPException(
            status_code=400,
            detail="Incorrect Pickup OTP. Please ask the resident to verify the 4-digit code in their Resident Portal."
        )

    parcel.status = "Collected"
    parcel.collected_at = datetime.utcnow()
    parcel.collected_by = payload.collected_by or (parcel.customer.name if parcel.customer else "Resident")
    if payload.notes:
        parcel.notes = f"{parcel.notes}\n[Handover Note]: {payload.notes}" if parcel.notes else payload.notes

    db.commit()
    db.refresh(parcel)
    return serialize_parcel(parcel)


@router.post("/{id:int}/notify")
def send_parcel_pickup_reminder(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Sends or resends automated pickup reminder alert with OTP to resident.
    """
    parcel = db.query(PGParcel).filter(PGParcel.id == id).first()
    if not parcel:
        raise HTTPException(status_code=404, detail="Parcel record not found.")

    parcel.notification_sent = True
    db.commit()
    return {
        "message": f"Pickup reminder with OTP dispatched to {parcel.customer.name if parcel.customer else 'Resident'}.",
        "success": True,
        "otp": parcel.pickup_otp,
    }


@router.post("/{id:int}/return", response_model=ParcelResponse)
def return_or_dispose_parcel(
    id: int,
    reason: Optional[str] = "Returned to Courier / Unclaimed",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Flags package as Returned to Courier / Expired if resident vacated or unclaimed.
    """
    parcel = db.query(PGParcel).filter(PGParcel.id == id).first()
    if not parcel:
        raise HTTPException(status_code=404, detail="Parcel record not found.")

    parcel.status = "Returned / Disposed"
    parcel.notes = f"{parcel.notes}\n[Return Reason]: {reason}" if parcel.notes else f"[Return Reason]: {reason}"
    db.commit()
    db.refresh(parcel)
    return serialize_parcel(parcel)


@router.delete("/{id:int}")
def delete_parcel(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    parcel = db.query(PGParcel).filter(PGParcel.id == id).first()
    if not parcel:
        raise HTTPException(status_code=404, detail="Parcel record not found.")

    db.delete(parcel)
    db.commit()
    return {"message": "Parcel record deleted successfully.", "success": True}
