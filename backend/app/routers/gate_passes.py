import csv
import io
from datetime import datetime, date, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.customer import Customer
from app.models.gate_pass import ResidentGatePass
from app.models.pg import PG
from app.models.user import User
from app.schemas.gate_pass import (
    GatePassCreate,
    GatePassPunch,
    GatePassResponse,
    GatePassStatsResponse,
    GatePassUpdate,
    GatePassVerifyRequest,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/gate-passes", tags=["Gate Passes & Curfew Desk"])


def _enrich_gate_pass(r: ResidentGatePass) -> GatePassResponse:
    now_utc = datetime.utcnow()
    is_overdue = False

    # Check curfew / overdue breach condition
    if r.status in ("Out (Active)", "Curfew Breach") and r.expected_return_datetime:
        if now_utc > r.expected_return_datetime:
            is_overdue = True

    c = r.customer
    pg_obj = r.pg

    return GatePassResponse(
        id=r.id,
        pg_id=r.pg_id,
        customer_id=r.customer_id,
        pass_code=r.pass_code,
        pass_type=r.pass_type,
        departure_datetime=r.departure_datetime,
        expected_return_datetime=r.expected_return_datetime,
        actual_exit_at=r.actual_exit_at,
        actual_return_at=r.actual_return_at,
        destination_address=r.destination_address,
        purpose=r.purpose,
        guardian_contact=r.guardian_contact,
        guardian_notified=r.guardian_notified,
        status=r.status,
        approved_by=r.approved_by,
        gate_security_notes=r.gate_security_notes,
        created_at=r.created_at,
        customer_name=c.name if c else "Resident",
        customer_phone=c.phone if c else "",
        customer_room=c.room_no if c else "N/A",
        customer_bed=c.bed_no if c else "1",
        pg_name=pg_obj.name if pg_obj else "PG Property",
        is_overdue=is_overdue,
    )


# ============================================================================
# STATS RIBBON
# ============================================================================

@router.get("/stats", response_model=GatePassStatsResponse)
def get_gate_pass_stats(
    pg_id: Optional[int] = Query(None, description="Filter by PG Property"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(ResidentGatePass)
    if pg_id:
        query = query.filter(ResidentGatePass.pg_id == pg_id)

    all_passes = query.all()
    now_utc = datetime.utcnow()
    today_start = datetime.combine(date.today(), datetime.min.time())

    total_active_outside = 0
    curfew_breaches = 0
    today_requests = 0
    pending_approval = 0
    total_returned_history = 0

    for r in all_passes:
        # Check active outside
        if r.status == "Out (Active)":
            total_active_outside += 1
            if r.expected_return_datetime and now_utc > r.expected_return_datetime:
                curfew_breaches += 1
        elif r.status == "Curfew Breach":
            total_active_outside += 1
            curfew_breaches += 1

        # Check today's requests / departures
        if (r.created_at and r.created_at >= today_start) or (r.departure_datetime and r.departure_datetime >= today_start and r.departure_datetime < today_start + timedelta(days=1)):
            today_requests += 1

        # Pending approval
        if r.status == "Pending Approval":
            pending_approval += 1

        # Returned history
        if r.status == "Returned":
            total_returned_history += 1

    return GatePassStatsResponse(
        total_active_outside=total_active_outside,
        curfew_breaches=curfew_breaches,
        today_requests=today_requests,
        pending_approval=pending_approval,
        total_returned_history=total_returned_history,
    )


# ============================================================================
# EXPORT CSV
# ============================================================================

@router.get("/export")
def export_gate_passes_csv(
    pg_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(ResidentGatePass).options(
        joinedload(ResidentGatePass.customer),
        joinedload(ResidentGatePass.pg),
    )
    if pg_id:
        query = query.filter(ResidentGatePass.pg_id == pg_id)
    if status and status != "All":
        query = query.filter(ResidentGatePass.status == status)

    records = query.order_by(ResidentGatePass.departure_datetime.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Pass Code",
        "Resident Name",
        "Phone",
        "Room",
        "PG Property",
        "Pass Type",
        "Departure Time",
        "Expected Return",
        "Actual Exit At",
        "Actual Return At",
        "Destination Address",
        "Purpose",
        "Guardian Phone",
        "Status",
        "Approved By",
    ])

    for r in records:
        c = r.customer
        pg_obj = r.pg
        writer.writerow([
            r.pass_code,
            c.name if c else "N/A",
            c.phone if c else "N/A",
            c.room_no if c else "N/A",
            pg_obj.name if pg_obj else "N/A",
            r.pass_type,
            str(r.departure_datetime),
            str(r.expected_return_datetime),
            str(r.actual_exit_at or ""),
            str(r.actual_return_at or ""),
            r.destination_address or "",
            r.purpose or "",
            r.guardian_contact or "",
            r.status,
            r.approved_by or "",
        ])

    csv_data = output.getvalue()
    filename = f"resident_gate_passes_{date.today().isoformat()}.csv"

    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ============================================================================
# LIST & FILTER
# ============================================================================

@router.get("", response_model=List[GatePassResponse])
def list_gate_passes(
    pg_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    pass_type: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(ResidentGatePass).options(
        joinedload(ResidentGatePass.customer),
        joinedload(ResidentGatePass.pg),
    )

    if pg_id:
        query = query.filter(ResidentGatePass.pg_id == pg_id)

    if status and status != "All":
        if status == "Curfew Breach":
            query = query.filter(ResidentGatePass.status.in_(["Curfew Breach", "Out (Active)"]))
        else:
            query = query.filter(ResidentGatePass.status == status)

    if pass_type and pass_type != "All":
        query = query.filter(ResidentGatePass.pass_type == pass_type)

    passes = query.order_by(ResidentGatePass.departure_datetime.desc()).all()

    # Automatically update overdue statuses to "Curfew Breach" if expired
    now_utc = datetime.utcnow()
    modified = False
    for p in passes:
        if p.status == "Out (Active)" and p.expected_return_datetime and now_utc > p.expected_return_datetime:
            p.status = "Curfew Breach"
            modified = True

    if modified:
        db.commit()

    # Search filter in python for flexibility across joined fields
    results = []
    search_lower = search.lower().strip() if search else None

    for p in passes:
        enriched = _enrich_gate_pass(p)
        if search_lower:
            match_name = search_lower in (enriched.customer_name or "").lower()
            match_room = search_lower in (enriched.customer_room or "").lower()
            match_phone = search_lower in (enriched.customer_phone or "").lower()
            match_code = search_lower in (enriched.pass_code or "").lower()
            match_purpose = search_lower in (enriched.purpose or "").lower()
            match_dest = search_lower in (enriched.destination_address or "").lower()

            if not (match_name or match_room or match_phone or match_code or match_purpose or match_dest):
                continue

        results.append(enriched)

    return results


# ============================================================================
# CREATE GATE PASS
# ============================================================================

@router.post("", response_model=GatePassResponse, status_code=status.HTTP_201_CREATED)
def create_gate_pass(
    pass_in: GatePassCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cust = db.query(Customer).filter(Customer.id == pass_in.customer_id).first()
    if not cust:
        raise HTTPException(status_code=404, detail="Resident customer not found")

    pg_obj = db.query(PG).filter(PG.id == pass_in.pg_id).first()
    if not pg_obj:
        raise HTTPException(status_code=404, detail="PG property not found")

    if pass_in.departure_datetime >= pass_in.expected_return_datetime:
        raise HTTPException(status_code=400, detail="Expected return time must be after departure time")

    guardian_phone = pass_in.guardian_contact or cust.emergency_contact_phone

    new_pass = ResidentGatePass(
        pg_id=pass_in.pg_id,
        customer_id=pass_in.customer_id,
        pass_type=pass_in.pass_type,
        departure_datetime=pass_in.departure_datetime,
        expected_return_datetime=pass_in.expected_return_datetime,
        destination_address=pass_in.destination_address,
        purpose=pass_in.purpose,
        guardian_contact=guardian_phone,
        guardian_notified=pass_in.guardian_notified,
        status="Approved",
        approved_by=pass_in.approved_by or current_user.username,
        created_at=datetime.utcnow(),
    )

    db.add(new_pass)
    db.commit()
    db.refresh(new_pass)

    return _enrich_gate_pass(new_pass)


# ============================================================================
# VERIFY CODE (SECURITY GATE QUICK LOOKUP)
# ============================================================================

@router.post("/verify-code", response_model=GatePassResponse)
def verify_gate_pass_code(
    payload: Optional[GatePassVerifyRequest] = None,
    code: Optional[str] = Query(None, description="Gate pass code like NOP-123456"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_code = None
    if payload and payload.pass_code:
        target_code = payload.pass_code
    elif code:
        target_code = code

    if not target_code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Gate pass code is required.",
        )

    clean_code = target_code.strip().upper()
    pass_obj = db.query(ResidentGatePass).options(
        joinedload(ResidentGatePass.customer),
        joinedload(ResidentGatePass.pg),
    ).filter(ResidentGatePass.pass_code == clean_code).first()

    if not pass_obj:
        raise HTTPException(status_code=404, detail=f"No gate pass found with code '{clean_code}'")

    return _enrich_gate_pass(pass_obj)


# ============================================================================
# GET SINGLE PASS
# ============================================================================

@router.get("/{id}", response_model=GatePassResponse)
def get_gate_pass_by_id(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pass_obj = db.query(ResidentGatePass).options(
        joinedload(ResidentGatePass.customer),
        joinedload(ResidentGatePass.pg),
    ).filter(ResidentGatePass.id == id).first()

    if not pass_obj:
        raise HTTPException(status_code=404, detail="Gate pass not found")

    return _enrich_gate_pass(pass_obj)


# ============================================================================
# UPDATE PASS
# ============================================================================

@router.put("/{id}", response_model=GatePassResponse)
def update_gate_pass(
    id: int,
    pass_in: GatePassUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pass_obj = db.query(ResidentGatePass).filter(ResidentGatePass.id == id).first()
    if not pass_obj:
        raise HTTPException(status_code=404, detail="Gate pass not found")

    if pass_in.pass_type is not None:
        pass_obj.pass_type = pass_in.pass_type
    if pass_in.departure_datetime is not None:
        pass_obj.departure_datetime = pass_in.departure_datetime
    if pass_in.expected_return_datetime is not None:
        pass_obj.expected_return_datetime = pass_in.expected_return_datetime
    if pass_in.destination_address is not None:
        pass_obj.destination_address = pass_in.destination_address
    if pass_in.purpose is not None:
        pass_obj.purpose = pass_in.purpose
    if pass_in.guardian_contact is not None:
        pass_obj.guardian_contact = pass_in.guardian_contact
    if pass_in.guardian_notified is not None:
        pass_obj.guardian_notified = pass_in.guardian_notified
    if pass_in.status is not None:
        pass_obj.status = pass_in.status
    if pass_in.approved_by is not None:
        pass_obj.approved_by = pass_in.approved_by
    if pass_in.gate_security_notes is not None:
        pass_obj.gate_security_notes = pass_in.gate_security_notes

    db.commit()
    db.refresh(pass_obj)

    return _enrich_gate_pass(pass_obj)


# ============================================================================
# GATE PUNCH (OUT / IN)
# ============================================================================

@router.post("/{id}/punch", response_model=GatePassResponse)
def punch_gate_pass(
    id: int,
    punch: GatePassPunch,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pass_obj = db.query(ResidentGatePass).filter(ResidentGatePass.id == id).first()
    if not pass_obj:
        raise HTTPException(status_code=404, detail="Gate pass not found")

    action = punch.action.lower().strip()
    now_utc = datetime.utcnow()

    if action == "punch_out":
        if pass_obj.status == "Out (Active)":
            raise HTTPException(status_code=400, detail="Resident has already punched out through the security gate")
        if pass_obj.status == "Returned":
            raise HTTPException(status_code=400, detail="This gate pass has already been closed and marked returned")
        if pass_obj.status in ("Rejected", "Cancelled"):
            raise HTTPException(status_code=400, detail=f"Cannot punch out on a pass with status '{pass_obj.status}'")

        pass_obj.actual_exit_at = now_utc
        pass_obj.status = "Out (Active)"
        if punch.notes:
            pass_obj.gate_security_notes = (pass_obj.gate_security_notes or "") + f"\n[Exit Notes]: {punch.notes}"

    elif action == "punch_in":
        if pass_obj.status == "Returned":
            raise HTTPException(status_code=400, detail="Resident has already been recorded as returned")
        if not pass_obj.actual_exit_at:
            # If not formally punched out, still allow punch-in to close the cycle
            pass_obj.actual_exit_at = pass_obj.departure_datetime

        pass_obj.actual_return_at = now_utc
        pass_obj.status = "Returned"
        if punch.notes:
            pass_obj.gate_security_notes = (pass_obj.gate_security_notes or "") + f"\n[Return Notes]: {punch.notes}"

    else:
        raise HTTPException(status_code=400, detail="Invalid action. Must be 'punch_out' or 'punch_in'")

    db.commit()
    db.refresh(pass_obj)

    return _enrich_gate_pass(pass_obj)


# ============================================================================
# DELETE GATE PASS
# ============================================================================

@router.delete("/{id}")
def delete_gate_pass(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pass_obj = db.query(ResidentGatePass).filter(ResidentGatePass.id == id).first()
    if not pass_obj:
        raise HTTPException(status_code=404, detail="Gate pass not found")

    db.delete(pass_obj)
    db.commit()

    return {"message": "Gate pass deleted successfully", "id": id}
