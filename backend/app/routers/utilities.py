import csv
import io
from datetime import date, datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.customer import Customer
from app.models.pg import PG
from app.models.user import User
from app.models.utility import ElectricityMeterReading, UtilityBillSplit
from app.schemas.utility import (
    ElectricityMeterReadingCreate,
    ElectricityMeterReadingResponse,
    ElectricityMeterReadingUpdate,
    RoomOccupantInfo,
    RoomPreviousReadingResponse,
    UtilityBillSplitResponse,
    UtilitySplitPaymentRequest,
    UtilityStatsResponse,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/utilities", tags=["Utility & Electricity Billing"])


def serialize_split(s: UtilityBillSplit) -> UtilityBillSplitResponse:
    c = s.customer
    return UtilityBillSplitResponse(
        id=s.id,
        reading_id=s.reading_id,
        customer_id=s.customer_id,
        customer_name=c.name if c else "Unknown Resident",
        customer_phone=c.phone if c else None,
        customer_bed=c.bed_no if c else None,
        pg_id=s.pg_id,
        room_number=s.room_number,
        billing_cycle=s.billing_cycle,
        share_percentage=float(s.share_percentage or 0.0),
        units_share=float(s.units_share or 0.0),
        amount=float(s.amount or 0.0),
        status=s.status,
        paid_at=s.paid_at,
        payment_mode=s.payment_mode,
        transaction_ref=s.transaction_ref,
        notes=s.notes,
        created_at=s.created_at,
    )


def serialize_reading(r: ElectricityMeterReading) -> ElectricityMeterReadingResponse:
    return ElectricityMeterReadingResponse(
        id=r.id,
        pg_id=r.pg_id,
        pg_name=r.pg.name if r.pg else "Unknown PG",
        room_number=r.room_number,
        meter_number=r.meter_number,
        billing_cycle=r.billing_cycle,
        previous_reading=float(r.previous_reading or 0.0),
        current_reading=float(r.current_reading or 0.0),
        units_consumed=float(r.units_consumed or 0.0),
        rate_per_unit=float(r.rate_per_unit or 0.0),
        total_amount=float(r.total_amount or 0.0),
        reading_date=r.reading_date,
        status=r.status,
        notes=r.notes,
        occupant_count=len(r.splits),
        created_at=r.created_at,
        splits=[serialize_split(s) for s in r.splits],
    )


@router.get("/stats", response_model=UtilityStatsResponse)
def get_utility_stats(
    pg_id: Optional[int] = Query(None, description="Optional PG ID filter"),
    billing_cycle: Optional[str] = Query(None, description="Billing cycle, e.g. 2026-10"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns aggregated utility and electricity billing KPIs."""
    target_cycle = billing_cycle or datetime.now(timezone.utc).strftime("%Y-%m")

    # Get landlord's PGs
    owner_pg_ids = [p.id for p in db.query(PG).filter(PG.owner_id == current_user.id).all()]
    if pg_id:
        if pg_id not in owner_pg_ids:
            raise HTTPException(status_code=403, detail="Not authorized to access this property")
        filtered_pg_ids = [pg_id]
    else:
        filtered_pg_ids = owner_pg_ids

    readings_query = db.query(ElectricityMeterReading).filter(
        ElectricityMeterReading.pg_id.in_(filtered_pg_ids),
        ElectricityMeterReading.billing_cycle == target_cycle,
    )
    readings = readings_query.all()

    total_units = sum(float(r.units_consumed or 0.0) for r in readings)
    total_bill = sum(float(r.total_amount or 0.0) for r in readings)
    rooms_metered = len(readings)

    # Calculate collection across splits for this cycle
    splits_query = db.query(UtilityBillSplit).filter(
        UtilityBillSplit.pg_id.in_(filtered_pg_ids),
        UtilityBillSplit.billing_cycle == target_cycle,
    )
    splits = splits_query.all()

    total_collected = sum(float(s.amount or 0.0) for s in splits if s.status == "Paid")
    total_pending = sum(float(s.amount or 0.0) for s in splits if s.status != "Paid")
    unpaid_count = sum(1 for s in splits if s.status != "Paid")

    return UtilityStatsResponse(
        billing_cycle=target_cycle,
        total_units_consumed=round(total_units, 2),
        total_bill_amount=round(total_bill, 2),
        total_collected_amount=round(total_collected, 2),
        total_pending_amount=round(total_pending, 2),
        total_rooms_metered=rooms_metered,
        unpaid_splits_count=unpaid_count,
    )


@router.get("/room-previous-reading", response_model=RoomPreviousReadingResponse)
def get_room_previous_reading(
    pg_id: int = Query(..., description="PG Property ID"),
    room_number: str = Query(..., description="Room Number"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Looks up the latest recorded meter reading for a room and fetches
    the active roommates currently assigned to that room.
    """
    pg = db.query(PG).filter(PG.id == pg_id, PG.owner_id == current_user.id).first()
    if not pg:
        raise HTTPException(status_code=404, detail="Property not found or unauthorized")

    last_record = (
        db.query(ElectricityMeterReading)
        .filter(
            ElectricityMeterReading.pg_id == pg_id,
            ElectricityMeterReading.room_number == room_number.strip(),
        )
        .order_by(ElectricityMeterReading.reading_date.desc(), ElectricityMeterReading.id.desc())
        .first()
    )

    last_val = float(last_record.current_reading) if last_record else 0.0
    last_cycle = last_record.billing_cycle if last_record else None
    meter_num = last_record.meter_number if last_record else f"MTR-{room_number.strip()}"

    # Active occupants
    occupants = (
        db.query(Customer)
        .filter(
            Customer.pg_id == pg_id,
            Customer.room_no == room_number.strip(),
            Customer.status == "active",
        )
        .all()
    )

    occupants_info = [
        RoomOccupantInfo(
            customer_id=c.id,
            customer_name=c.name,
            phone=c.phone,
            bed_no=c.bed_no,
        )
        for c in occupants
    ]

    return RoomPreviousReadingResponse(
        pg_id=pg_id,
        room_number=room_number.strip(),
        meter_number=meter_num,
        last_reading=last_val,
        last_billing_cycle=last_cycle,
        active_occupants=occupants_info,
    )


@router.get("/readings", response_model=List[ElectricityMeterReadingResponse])
def get_meter_readings(
    pg_id: Optional[int] = Query(None, description="Optional PG ID filter"),
    billing_cycle: Optional[str] = Query(None, description="Optional billing cycle"),
    room_number: Optional[str] = Query(None, description="Optional room number"),
    search: Optional[str] = Query(None, description="Search term for room or meter"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List electricity meter readings with multi-occupant split details."""
    owner_pg_ids = [p.id for p in db.query(PG).filter(PG.owner_id == current_user.id).all()]
    query = db.query(ElectricityMeterReading).filter(ElectricityMeterReading.pg_id.in_(owner_pg_ids))

    if pg_id:
        if pg_id not in owner_pg_ids:
            raise HTTPException(status_code=403, detail="Unauthorized for this property")
        query = query.filter(ElectricityMeterReading.pg_id == pg_id)

    if billing_cycle:
        query = query.filter(ElectricityMeterReading.billing_cycle == billing_cycle.strip())

    if room_number:
        query = query.filter(ElectricityMeterReading.room_number == room_number.strip())

    if search:
        s = f"%{search.strip()}%"
        query = query.filter(
            (ElectricityMeterReading.room_number.ilike(s))
            | (ElectricityMeterReading.meter_number.ilike(s))
            | (ElectricityMeterReading.notes.ilike(s))
        )

    readings = query.order_by(ElectricityMeterReading.reading_date.desc(), ElectricityMeterReading.id.desc()).all()
    return [serialize_reading(r) for r in readings]


@router.get("/readings/{reading_id}", response_model=ElectricityMeterReadingResponse)
def get_meter_reading_detail(
    reading_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve detailed electricity meter reading and roommate splits."""
    reading = db.query(ElectricityMeterReading).filter(ElectricityMeterReading.id == reading_id).first()
    if not reading:
        raise HTTPException(status_code=404, detail="Meter reading not found")

    if reading.pg.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Unauthorized")

    return serialize_reading(reading)


@router.post("/readings", response_model=ElectricityMeterReadingResponse, status_code=status.HTTP_201_CREATED)
def create_meter_reading(
    payload: ElectricityMeterReadingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Creates an electricity meter reading for a room, auto-computes consumption,
    and automatically splits the bill equally among all active roommates in that room.
    """
    pg = db.query(PG).filter(PG.id == payload.pg_id, PG.owner_id == current_user.id).first()
    if not pg:
        raise HTTPException(status_code=404, detail="Property not found or unauthorized")

    if payload.current_reading < payload.previous_reading:
        raise HTTPException(
            status_code=400,
            detail=f"Current reading ({payload.current_reading}) cannot be less than previous reading ({payload.previous_reading}).",
        )

    units_consumed = round(payload.current_reading - payload.previous_reading, 2)
    rate = float(payload.rate_per_unit or 10.0)
    total_amount = round(units_consumed * rate, 2)
    read_date = payload.reading_date or date.today()

    new_reading = ElectricityMeterReading(
        pg_id=payload.pg_id,
        room_number=payload.room_number.strip(),
        meter_number=payload.meter_number.strip() if payload.meter_number else f"MTR-{payload.room_number.strip()}",
        billing_cycle=payload.billing_cycle.strip(),
        previous_reading=payload.previous_reading,
        current_reading=payload.current_reading,
        units_consumed=units_consumed,
        rate_per_unit=rate,
        total_amount=total_amount,
        reading_date=read_date,
        status="Billed",
        notes=payload.notes,
    )
    db.add(new_reading)
    db.flush()  # obtain ID

    # Find active roommates in this room to split
    active_occupants = (
        db.query(Customer)
        .filter(
            Customer.pg_id == payload.pg_id,
            Customer.room_no == payload.room_number.strip(),
            Customer.status == "active",
        )
        .all()
    )

    if active_occupants:
        count = len(active_occupants)
        share_pct = round(100.0 / count, 2)
        share_units = round(units_consumed / count, 2)
        share_amount = round(total_amount / count, 2)

        for occupant in active_occupants:
            split_record = UtilityBillSplit(
                reading_id=new_reading.id,
                customer_id=occupant.id,
                pg_id=payload.pg_id,
                room_number=payload.room_number.strip(),
                billing_cycle=payload.billing_cycle.strip(),
                share_percentage=share_pct,
                units_share=share_units,
                amount=share_amount,
                status="Unpaid",
                notes=f"Auto-split for {occupant.name} ({count} roommates)",
            )
            db.add(split_record)
    else:
        new_reading.notes = (new_reading.notes or "") + " [Vacant Room: No active residents to split bill]"

    db.commit()
    db.refresh(new_reading)
    return serialize_reading(new_reading)


@router.put("/readings/{reading_id}", response_model=ElectricityMeterReadingResponse)
def update_meter_reading(
    reading_id: int,
    payload: ElectricityMeterReadingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Updates an existing meter reading and recalculates active splits."""
    reading = db.query(ElectricityMeterReading).filter(ElectricityMeterReading.id == reading_id).first()
    if not reading:
        raise HTTPException(status_code=404, detail="Meter reading not found")

    if reading.pg.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Unauthorized")

    if payload.meter_number is not None:
        reading.meter_number = payload.meter_number.strip()
    if payload.previous_reading is not None:
        reading.previous_reading = payload.previous_reading
    if payload.current_reading is not None:
        reading.current_reading = payload.current_reading
    if payload.rate_per_unit is not None:
        reading.rate_per_unit = payload.rate_per_unit
    if payload.reading_date is not None:
        reading.reading_date = payload.reading_date
    if payload.status is not None:
        reading.status = payload.status
    if payload.notes is not None:
        reading.notes = payload.notes

    if reading.current_reading < reading.previous_reading:
        raise HTTPException(status_code=400, detail="Current reading cannot be less than previous reading.")

    reading.units_consumed = round(reading.current_reading - reading.previous_reading, 2)
    reading.total_amount = round(reading.units_consumed * reading.rate_per_unit, 2)

    # Recalculate unpaid splits if splits exist
    splits = db.query(UtilityBillSplit).filter(UtilityBillSplit.reading_id == reading.id).all()
    if splits:
        count = len(splits)
        share_units = round(reading.units_consumed / count, 2)
        share_amount = round(reading.total_amount / count, 2)
        for s in splits:
            if s.status != "Paid":
                s.units_share = share_units
                s.amount = share_amount

    db.commit()
    db.refresh(reading)
    return serialize_reading(reading)


@router.delete("/readings/{reading_id}")
def delete_meter_reading(
    reading_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Deletes an electricity meter reading and all associated splits."""
    reading = db.query(ElectricityMeterReading).filter(ElectricityMeterReading.id == reading_id).first()
    if not reading:
        raise HTTPException(status_code=404, detail="Meter reading not found")

    if reading.pg.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Unauthorized")

    db.delete(reading)
    db.commit()
    return {"message": "Meter reading and associated splits deleted successfully", "id": reading_id}


@router.put("/splits/{split_id}/pay", response_model=UtilityBillSplitResponse)
def settle_utility_split(
    split_id: int,
    payload: UtilitySplitPaymentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Records payment for a resident's utility bill share."""
    split = db.query(UtilityBillSplit).filter(UtilityBillSplit.id == split_id).first()
    if not split:
        raise HTTPException(status_code=404, detail="Utility bill split not found")

    if split.pg.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Unauthorized")

    split.status = "Paid"
    split.paid_at = datetime.now(timezone.utc)
    split.payment_mode = payload.payment_mode or "UPI"
    split.transaction_ref = payload.transaction_ref
    if payload.notes:
        split.notes = (split.notes or "") + f" [Payment: {payload.notes}]"

    db.commit()
    db.refresh(split)
    return serialize_split(split)


@router.get("/export")
def export_utilities_csv(
    pg_id: Optional[int] = Query(None, description="Optional PG ID filter"),
    billing_cycle: Optional[str] = Query(None, description="Optional billing cycle"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Exports electricity meter readings and individual roommate splits to CSV."""
    owner_pg_ids = [p.id for p in db.query(PG).filter(PG.owner_id == current_user.id).all()]
    query = db.query(UtilityBillSplit).join(ElectricityMeterReading).filter(UtilityBillSplit.pg_id.in_(owner_pg_ids))

    if pg_id:
        query = query.filter(UtilityBillSplit.pg_id == pg_id)
    if billing_cycle:
        query = query.filter(UtilityBillSplit.billing_cycle == billing_cycle.strip())

    splits = query.order_by(UtilityBillSplit.billing_cycle.desc(), UtilityBillSplit.room_number.asc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Split ID",
        "Reading ID",
        "Property",
        "Room No",
        "Meter No",
        "Billing Cycle",
        "Resident Name",
        "Resident Phone",
        "Bed No",
        "Previous (kWh)",
        "Current (kWh)",
        "Room Total Units",
        "Resident Share Units",
        "Rate (INR/kWh)",
        "Room Bill (INR)",
        "Resident Amount (INR)",
        "Status",
        "Payment Mode",
        "Transaction Ref",
        "Paid Date",
    ])

    for s in splits:
        r = s.reading
        c = s.customer
        writer.writerow([
            s.id,
            s.reading_id,
            s.pg.name if s.pg else "",
            s.room_number,
            r.meter_number if r else "",
            s.billing_cycle,
            c.name if c else "",
            c.phone if c else "",
            c.bed_no if c else "",
            r.previous_reading if r else 0,
            r.current_reading if r else 0,
            r.units_consumed if r else 0,
            s.units_share,
            r.rate_per_unit if r else 0,
            r.total_amount if r else 0,
            s.amount,
            s.status,
            s.payment_mode or "",
            s.transaction_ref or "",
            s.paid_at.strftime("%Y-%m-%d %H:%M") if s.paid_at else "",
        ])

    csv_content = output.getvalue()
    filename = f"electricity_utility_ledger_{date.today().strftime('%Y%m%d')}.csv"
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
