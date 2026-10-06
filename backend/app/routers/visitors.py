import math
from datetime import date, datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.customer import Customer
from app.models.pg import PG
from app.models.user import User
from app.models.visitor import VisitorPass, generate_pass_code
from app.schemas.visitor import (
    GateRegisterResponse,
    VisitorGatePunchRequest,
    VisitorPassCreate,
    VisitorPassResponse,
    VisitorPassUpdate,
    VisitorStatsResponse,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/visitors", tags=["Visitor & Gate Pass Management"])


def serialize_visitor(v: VisitorPass) -> VisitorPassResponse:
    now = datetime.utcnow()
    is_overstayed = False
    if v.status == "Checked In" and v.expected_departure and v.expected_departure < now:
        is_overstayed = True

    return VisitorPassResponse(
        id=v.id,
        pg_id=v.pg_id,
        pg_name=v.pg.name if v.pg else None,
        customer_id=v.customer_id,
        customer_name=v.customer.name if v.customer else None,
        customer_phone=v.customer.phone if v.customer else None,
        customer_room=f"Room {v.customer.room_no}" if (v.customer and v.customer.room_no) else "Unassigned",
        pass_code=v.pass_code,
        visitor_name=v.visitor_name,
        visitor_phone=v.visitor_phone,
        relationship=v.relationship,
        visit_type=v.visit_type,
        id_proof_type=v.id_proof_type,
        id_proof_number=v.id_proof_number,
        expected_arrival=v.expected_arrival,
        expected_departure=v.expected_departure,
        actual_check_in=v.actual_check_in,
        actual_check_out=v.actual_check_out,
        status=v.status,
        total_nights=v.total_nights or 0,
        charge_per_night=float(v.charge_per_night or 0.0),
        total_charges=float(v.total_charges or 0.0),
        is_charge_settled=bool(v.is_charge_settled),
        purpose=v.purpose,
        admin_notes=v.admin_notes,
        approved_by=v.approved_by,
        created_at=v.created_at,
        is_overstayed=is_overstayed,
    )


@router.get("/stats", response_model=VisitorStatsResponse)
def get_visitor_stats(
    pg_id: Optional[int] = Query(None, description="Optional PG ID filter"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve live statistics for visitors, gate entries, and overnight stay charges."""
    today = date.today()
    start_of_day = datetime(today.year, today.month, today.day, 0, 0, 0)
    end_of_day = datetime(today.year, today.month, today.day, 23, 59, 59)
    start_of_month = datetime(today.year, today.month, 1, 0, 0, 0)
    now = datetime.utcnow()

    query = db.query(VisitorPass)
    if pg_id:
        query = query.filter(VisitorPass.pg_id == pg_id)

    # 1. Total visitors today (checked in today or expected today)
    total_visitors_today = (
        query.filter(
            or_(
                VisitorPass.actual_check_in.between(start_of_day, end_of_day),
                VisitorPass.expected_arrival.between(start_of_day, end_of_day),
            )
        ).count()
    )

    # 2. Currently inside PG
    currently_inside_pg = query.filter(VisitorPass.status == "Checked In").count()

    # 3. Pending overnight requests
    pending_overnight_requests = (
        query.filter(
            VisitorPass.status == "Pending",
            VisitorPass.visit_type == "Overnight Stay",
        ).count()
    )

    # 4. Overstay alerts (Checked In and expected_departure < now)
    overstay_alerts = (
        query.filter(
            VisitorPass.status == "Checked In",
            VisitorPass.expected_departure < now,
        ).count()
    )

    # 5. Total guest charges this month
    month_charges = (
        db.query(func.sum(VisitorPass.total_charges))
        .filter(
            VisitorPass.status.in_(["Approved", "Checked In", "Checked Out"]),
            VisitorPass.created_at >= start_of_month,
        )
    )
    if pg_id:
        month_charges = month_charges.filter(VisitorPass.pg_id == pg_id)
    total_guest_charges_month = month_charges.scalar() or 0.0

    return VisitorStatsResponse(
        total_visitors_today=total_visitors_today,
        currently_inside_pg=currently_inside_pg,
        pending_overnight_requests=pending_overnight_requests,
        overstay_alerts=overstay_alerts,
        total_guest_charges_month=round(float(total_guest_charges_month), 2),
    )


@router.get("", response_model=List[VisitorPassResponse])
def get_visitor_passes(
    pg_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    visit_type: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    date_filter: Optional[str] = Query(None, description="YYYY-MM-DD date filter"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List visitor passes with optional filtering and search."""
    query = db.query(VisitorPass).join(Customer).join(PG)

    if pg_id:
        query = query.filter(VisitorPass.pg_id == pg_id)
    if status and status != "All":
        query = query.filter(VisitorPass.status == status)
    if visit_type and visit_type != "All":
        query = query.filter(VisitorPass.visit_type == visit_type)

    if date_filter:
        try:
            d = datetime.strptime(date_filter, "%Y-%m-%d").date()
            s_day = datetime(d.year, d.month, d.day, 0, 0, 0)
            e_day = datetime(d.year, d.month, d.day, 23, 59, 59)
            query = query.filter(
                or_(
                    VisitorPass.expected_arrival.between(s_day, e_day),
                    VisitorPass.actual_check_in.between(s_day, e_day),
                )
            )
        except ValueError:
            pass

    if search:
        search_term = f"%{search}%"
        query = query.filter(
            or_(
                VisitorPass.visitor_name.ilike(search_term),
                VisitorPass.visitor_phone.ilike(search_term),
                VisitorPass.pass_code.ilike(search_term),
                Customer.name.ilike(search_term),
            )
        )

    records = query.order_by(VisitorPass.created_at.desc()).offset(offset).limit(limit).all()
    return [serialize_visitor(r) for r in records]


@router.get("/gate-register", response_model=GateRegisterResponse)
def get_gate_register(
    pg_id: Optional[int] = Query(None),
    date_str: Optional[str] = Query(None, description="Date in YYYY-MM-DD format (defaults to today)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve security gate log sheet for visitor check-ins and check-outs on a given date."""
    target_date = date.today()
    if date_str:
        try:
            target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            pass

    s_day = datetime(target_date.year, target_date.month, target_date.day, 0, 0, 0)
    e_day = datetime(target_date.year, target_date.month, target_date.day, 23, 59, 59)

    query = db.query(VisitorPass).filter(
        or_(
            VisitorPass.actual_check_in.between(s_day, e_day),
            VisitorPass.actual_check_out.between(s_day, e_day),
            VisitorPass.expected_arrival.between(s_day, e_day),
            VisitorPass.status == "Checked In",
        )
    )

    pg_name = None
    if pg_id:
        query = query.filter(VisitorPass.pg_id == pg_id)
        pg = db.query(PG).filter(PG.id == pg_id).first()
        if pg:
            pg_name = pg.name

    entries = query.order_by(VisitorPass.expected_arrival.asc()).all()

    return GateRegisterResponse(
        date=str(target_date),
        pg_id=pg_id,
        pg_name=pg_name or "All Properties",
        total_entries=len(entries),
        entries=[serialize_visitor(e) for e in entries],
    )


@router.get("/{visitor_id}", response_model=VisitorPassResponse)
def get_visitor_pass(
    visitor_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve a single visitor pass by ID."""
    pass_record = db.query(VisitorPass).filter(VisitorPass.id == visitor_id).first()
    if not pass_record:
        raise HTTPException(status_code=404, detail="Visitor pass not found")
    return serialize_visitor(pass_record)


@router.post("", response_model=VisitorPassResponse, status_code=status.HTTP_201_CREATED)
def create_visitor_pass(
    payload: VisitorPassCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Admin manually logs a walk-in visitor or registers a new visitor pass."""
    if not payload.customer_id:
        raise HTTPException(status_code=400, detail="Hosting resident (customer_id) is required")

    customer = db.query(Customer).filter(Customer.id == payload.customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Resident not found")

    pg_id = payload.pg_id or customer.pg_id

    # Compute total nights & charges if overnight
    total_nights = 0
    total_charges = 0.0
    if payload.visit_type == "Overnight Stay":
        days_diff = (payload.expected_departure.date() - payload.expected_arrival.date()).days
        total_nights = max(days_diff, 1)
        rate = payload.charge_per_night or 500.0
        total_charges = total_nights * rate
    else:
        rate = 0.0

    # Ensure unique pass code
    pass_code = generate_pass_code()
    while db.query(VisitorPass).filter(VisitorPass.pass_code == pass_code).first():
        pass_code = generate_pass_code()

    new_pass = VisitorPass(
        pg_id=pg_id,
        customer_id=customer.id,
        pass_code=pass_code,
        visitor_name=payload.visitor_name,
        visitor_phone=payload.visitor_phone,
        relationship=payload.relationship,
        visit_type=payload.visit_type,
        id_proof_type=payload.id_proof_type,
        id_proof_number=payload.id_proof_number,
        expected_arrival=payload.expected_arrival,
        expected_departure=payload.expected_departure,
        status="Approved",  # Admin creation is immediately approved
        total_nights=total_nights,
        charge_per_night=rate,
        total_charges=total_charges,
        purpose=payload.purpose,
        approved_by=current_user.username,
    )

    db.add(new_pass)
    db.commit()
    db.refresh(new_pass)

    return serialize_visitor(new_pass)


@router.put("/{visitor_id}", response_model=VisitorPassResponse)
def update_visitor_pass(
    visitor_id: int,
    payload: VisitorPassUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Review, approve/reject, update charges, or manually check in/out a visitor pass."""
    pass_record = db.query(VisitorPass).filter(VisitorPass.id == visitor_id).first()
    if not pass_record:
        raise HTTPException(status_code=404, detail="Visitor pass not found")

    if payload.status:
        pass_record.status = payload.status
        if payload.status == "Approved" and not pass_record.approved_by:
            pass_record.approved_by = current_user.username
        elif payload.status == "Checked In" and not pass_record.actual_check_in:
            pass_record.actual_check_in = datetime.utcnow()
        elif payload.status == "Checked Out" and not pass_record.actual_check_out:
            pass_record.actual_check_out = datetime.utcnow()

    if payload.actual_check_in:
        pass_record.actual_check_in = payload.actual_check_in
    if payload.actual_check_out:
        pass_record.actual_check_out = payload.actual_check_out
    if payload.is_charge_settled is not None:
        pass_record.is_charge_settled = payload.is_charge_settled
    if payload.admin_notes is not None:
        pass_record.admin_notes = payload.admin_notes
    if payload.charge_per_night is not None:
        pass_record.charge_per_night = payload.charge_per_night
    if payload.total_nights is not None:
        pass_record.total_nights = payload.total_nights
    if payload.total_charges is not None:
        pass_record.total_charges = payload.total_charges
    elif payload.charge_per_night is not None and pass_record.total_nights:
        pass_record.total_charges = pass_record.total_nights * payload.charge_per_night

    db.commit()
    db.refresh(pass_record)
    return serialize_visitor(pass_record)


@router.post("/punch", response_model=VisitorPassResponse)
def gate_punch_entry_exit(
    payload: VisitorGatePunchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Security Gate 1-click Punch: Check In or Check Out by Pass Code or Visitor ID."""
    query = db.query(VisitorPass)
    if payload.pass_code:
        pass_record = query.filter(VisitorPass.pass_code == payload.pass_code.strip().upper()).first()
    elif payload.visitor_id:
        pass_record = query.filter(VisitorPass.id == payload.visitor_id).first()
    else:
        raise HTTPException(status_code=400, detail="pass_code or visitor_id is required")

    if not pass_record:
        raise HTTPException(status_code=404, detail="Visitor pass code not found")

    action = payload.action.lower()
    now = datetime.utcnow()

    if action == "check_in":
        if pass_record.status == "Checked Out":
            raise HTTPException(status_code=400, detail="Visitor pass has already been checked out")
        if pass_record.status == "Rejected":
            raise HTTPException(status_code=400, detail="Cannot check in a rejected visitor pass")

        pass_record.status = "Checked In"
        pass_record.actual_check_in = now
        if not pass_record.approved_by:
            pass_record.approved_by = current_user.username
        if payload.gate_notes:
            pass_record.admin_notes = (pass_record.admin_notes or "") + f" [Gate Entry: {payload.gate_notes}]"

    elif action == "check_out":
        if pass_record.status != "Checked In":
            raise HTTPException(status_code=400, detail="Visitor must be 'Checked In' before checking out")

        pass_record.status = "Checked Out"
        pass_record.actual_check_out = now
        if payload.gate_notes:
            pass_record.admin_notes = (pass_record.admin_notes or "") + f" [Gate Exit: {payload.gate_notes}]"

    else:
        raise HTTPException(status_code=400, detail="Invalid action. Use 'check_in' or 'check_out'")

    db.commit()
    db.refresh(pass_record)
    return serialize_visitor(pass_record)


@router.delete("/{visitor_id}")
def delete_visitor_pass(
    visitor_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a visitor pass record."""
    pass_record = db.query(VisitorPass).filter(VisitorPass.id == visitor_id).first()
    if not pass_record:
        raise HTTPException(status_code=404, detail="Visitor pass not found")

    db.delete(pass_record)
    db.commit()
    return {"message": "Visitor pass deleted successfully", "id": visitor_id}
