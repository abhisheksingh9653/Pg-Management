"""
Admin Router for Staff Members, Housekeeping Roster & Salary Disbursements
"""

import csv
import io
from datetime import datetime, date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session
from sqlalchemy import or_, func

from app.database import get_db
from app.models.user import User
from app.models.pg import PG
from app.models.customer import Customer
from app.models.staff import StaffMember, HousekeepingRequest, StaffSalaryPayment
from app.models.expense import Expense
from app.schemas.staff import (
    StaffMemberCreate,
    StaffMemberUpdate,
    StaffMemberResponse,
    HousekeepingRequestCreate,
    HousekeepingRequestAssign,
    HousekeepingRequestStatusUpdate,
    HousekeepingRequestResponse,
    StaffSalaryPaymentCreate,
    StaffSalaryPaymentResponse,
    StaffStatsResponse,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/staff", tags=["Staff & Housekeeping"])


# ============================================================================
# HELPER SERIALIZERS
# ============================================================================

def serialize_staff(s: StaffMember) -> StaffMemberResponse:
    active_tasks = len([t for t in (s.housekeeping_tasks or []) if t.status in ("Assigned", "In Progress")])
    return StaffMemberResponse(
        id=s.id,
        pg_id=s.pg_id,
        pg_name=s.pg.name if s.pg else "All Properties",
        name=s.name,
        phone=s.phone,
        role=s.role,
        shift_timings=s.shift_timings or "Morning (08:00 - 16:00)",
        monthly_salary=float(s.monthly_salary or 0.0),
        status=s.status or "active",
        joining_date=s.joining_date or date.today(),
        id_proof_number=s.id_proof_number,
        notes=s.notes,
        active_tasks_count=active_tasks,
        created_at=s.created_at or datetime.utcnow(),
    )


def serialize_request(r: HousekeepingRequest) -> HousekeepingRequestResponse:
    return HousekeepingRequestResponse(
        id=r.id,
        pg_id=r.pg_id,
        pg_name=r.pg.name if r.pg else None,
        customer_id=r.customer_id,
        customer_name=r.customer.name if r.customer else None,
        customer_phone=r.customer.phone if r.customer else None,
        room_number=r.room_number,
        service_type=r.service_type,
        requested_date=r.requested_date or date.today(),
        time_slot=r.time_slot or "Morning (09:00 - 12:00)",
        special_instructions=r.special_instructions,
        assigned_staff_id=r.assigned_staff_id,
        assigned_staff_name=r.assigned_staff.name if r.assigned_staff else None,
        assigned_staff_role=r.assigned_staff.role if r.assigned_staff else None,
        status=r.status or "Requested",
        completed_at=r.completed_at,
        completion_notes=r.completion_notes,
        rating=r.rating,
        feedback=r.feedback,
        created_at=r.created_at or datetime.utcnow(),
    )


def serialize_salary(p: StaffSalaryPayment) -> StaffSalaryPaymentResponse:
    return StaffSalaryPaymentResponse(
        id=p.id,
        staff_id=p.staff_id,
        staff_name=p.staff.name if p.staff else "Staff Member",
        staff_role=p.staff.role if p.staff else "Employee",
        pg_id=p.pg_id,
        pg_name=p.pg.name if p.pg else (p.staff.pg.name if (p.staff and p.staff.pg) else "All Properties"),
        salary_month=p.salary_month,
        amount=float(p.amount),
        payment_date=p.payment_date or date.today(),
        payment_mode=p.payment_mode or "UPI",
        transaction_ref=p.transaction_ref,
        notes=p.notes,
        created_at=p.created_at or datetime.utcnow(),
    )


# ============================================================================
# STATS & METRICS
# ============================================================================

@router.get("/stats", response_model=StaffStatsResponse)
def get_staff_stats(
    pg_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns dashboard overview metrics for staff headcount, open cleaning tasks, and satisfaction.
    """
    staff_q = db.query(StaffMember)
    hk_q = db.query(HousekeepingRequest)
    salary_q = db.query(StaffSalaryPayment)

    if pg_id:
        staff_q = staff_q.filter(or_(StaffMember.pg_id == pg_id, StaffMember.pg_id == None))
        hk_q = hk_q.filter(HousekeepingRequest.pg_id == pg_id)
        salary_q = salary_q.filter(or_(StaffSalaryPayment.pg_id == pg_id, StaffSalaryPayment.pg_id == None))

    all_staff = staff_q.all()
    total_staff = len(all_staff)
    active_staff = len([s for s in all_staff if s.status == "active"])

    pending_hk = hk_q.filter(HousekeepingRequest.status.in_(["Requested", "Assigned", "In Progress"])).count()

    today_val = date.today()
    completed_today = hk_q.filter(
        HousekeepingRequest.status == "Completed",
        func.date(HousekeepingRequest.completed_at) == today_val,
    ).count()

    rated_tasks = hk_q.filter(HousekeepingRequest.rating != None).all()
    avg_rating = round(sum(t.rating for t in rated_tasks) / len(rated_tasks), 1) if rated_tasks else 5.0

    current_month_str = today_val.strftime("%Y-%m")
    total_wages = (
        db.query(func.coalesce(func.sum(StaffSalaryPayment.amount), 0.0))
        .filter(StaffSalaryPayment.salary_month == current_month_str)
        .scalar()
    ) or 0.0

    return StaffStatsResponse(
        total_staff=total_staff,
        active_staff=active_staff,
        pending_housekeeping_requests=pending_hk,
        completed_today=completed_today,
        average_rating=avg_rating,
        total_wages_this_month=float(total_wages),
    )


# ============================================================================
# STAFF MEMBER CRUD
# ============================================================================

@router.get("", response_model=List[StaffMemberResponse])
def list_staff(
    pg_id: Optional[int] = None,
    role: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List staff members with role, property, and keyword search filters.
    """
    q = db.query(StaffMember)

    if pg_id:
        q = q.filter(or_(StaffMember.pg_id == pg_id, StaffMember.pg_id == None))
    if role and role != "All":
        q = q.filter(StaffMember.role == role)
    if status and status != "All":
        q = q.filter(StaffMember.status == status)
    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter(or_(StaffMember.name.ilike(pattern), StaffMember.phone.ilike(pattern)))

    items = q.order_by(StaffMember.name.asc()).all()
    return [serialize_staff(s) for s in items]


@router.post("", response_model=StaffMemberResponse, status_code=status.HTTP_201_CREATED)
def create_staff(
    payload: StaffMemberCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Registers a new staff member.
    """
    if payload.pg_id:
        pg = db.query(PG).filter(PG.id == payload.pg_id).first()
        if not pg:
            raise HTTPException(status_code=404, detail="Selected PG property not found.")

    staff = StaffMember(
        pg_id=payload.pg_id,
        name=payload.name.strip(),
        phone=payload.phone.strip(),
        role=payload.role,
        shift_timings=payload.shift_timings or "Morning (08:00 - 16:00)",
        monthly_salary=payload.monthly_salary,
        status=payload.status or "active",
        joining_date=payload.joining_date or date.today(),
        id_proof_number=payload.id_proof_number.strip() if payload.id_proof_number else None,
        notes=payload.notes,
        created_at=datetime.utcnow(),
    )
    db.add(staff)
    db.commit()
    db.refresh(staff)
    return serialize_staff(staff)


@router.get("/{id:int}", response_model=StaffMemberResponse)
def get_staff_detail(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    staff = db.query(StaffMember).filter(StaffMember.id == id).first()
    if not staff:
        raise HTTPException(status_code=404, detail="Staff member not found.")
    return serialize_staff(staff)


@router.put("/{id:int}", response_model=StaffMemberResponse)
def update_staff(
    id: int,
    payload: StaffMemberUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    staff = db.query(StaffMember).filter(StaffMember.id == id).first()
    if not staff:
        raise HTTPException(status_code=404, detail="Staff member not found.")

    if payload.name is not None:
        staff.name = payload.name.strip()
    if payload.phone is not None:
        staff.phone = payload.phone.strip()
    if payload.role is not None:
        staff.role = payload.role
    if payload.shift_timings is not None:
        staff.shift_timings = payload.shift_timings
    if payload.monthly_salary is not None:
        staff.monthly_salary = payload.monthly_salary
    if payload.status is not None:
        staff.status = payload.status
    if payload.pg_id is not None:
        staff.pg_id = payload.pg_id if payload.pg_id != 0 else None
    if payload.joining_date is not None:
        staff.joining_date = payload.joining_date
    if payload.id_proof_number is not None:
        staff.id_proof_number = payload.id_proof_number.strip() if payload.id_proof_number else None
    if payload.notes is not None:
        staff.notes = payload.notes

    db.commit()
    db.refresh(staff)
    return serialize_staff(staff)


@router.delete("/{id:int}")
def delete_staff(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    staff = db.query(StaffMember).filter(StaffMember.id == id).first()
    if not staff:
        raise HTTPException(status_code=404, detail="Staff member not found.")

    # Prevent deletion if active tasks are in progress
    active_tasks = db.query(HousekeepingRequest).filter(
        HousekeepingRequest.assigned_staff_id == id,
        HousekeepingRequest.status.in_(["Assigned", "In Progress"])
    ).count()

    if active_tasks > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete staff member with {active_tasks} assigned tasks in progress. Reassign or complete tasks first."
        )

    db.delete(staff)
    db.commit()
    return {"message": "Staff member deleted successfully.", "success": True}


# ============================================================================
# HOUSEKEEPING REQUESTS
# ============================================================================

@router.get("/housekeeping/requests", response_model=List[HousekeepingRequestResponse])
def list_housekeeping_requests(
    pg_id: Optional[int] = None,
    status: Optional[str] = None,
    service_type: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List room cleaning and housekeeping service requests.
    """
    q = db.query(HousekeepingRequest)

    if pg_id:
        q = q.filter(HousekeepingRequest.pg_id == pg_id)
    if status and status != "All":
        q = q.filter(HousekeepingRequest.status == status)
    if service_type and service_type != "All":
        q = q.filter(HousekeepingRequest.service_type == service_type)
    if search:
        pat = f"%{search.strip()}%"
        q = q.join(HousekeepingRequest.customer).filter(
            or_(
                HousekeepingRequest.room_number.ilike(pat),
                Customer.name.ilike(pat),
                Customer.phone.ilike(pat),
            )
        )

    items = q.order_by(HousekeepingRequest.requested_date.desc(), HousekeepingRequest.id.desc()).all()
    return [serialize_request(r) for r in items]


@router.post("/housekeeping/requests", response_model=HousekeepingRequestResponse, status_code=status.HTTP_201_CREATED)
def admin_create_housekeeping_request(
    payload: HousekeepingRequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Admin logs a room cleaning task on behalf of a resident or property.
    """
    if not payload.pg_id or not payload.room_number:
        raise HTTPException(status_code=400, detail="Property and room number are required.")

    # Find customer if not explicitly provided
    cust_id = payload.customer_id
    if not cust_id:
        active_tenant = (
            db.query(Customer)
            .filter(Customer.pg_id == payload.pg_id, Customer.room_no == payload.room_number, Customer.status == "active")
            .first()
        )
        if active_tenant:
            cust_id = active_tenant.id
        else:
            # Fallback to any customer in this PG
            any_cust = db.query(Customer).filter(Customer.pg_id == payload.pg_id).first()
            if any_cust:
                cust_id = any_cust.id
            else:
                raise HTTPException(status_code=400, detail="No registered resident found for this room/property.")

    req = HousekeepingRequest(
        pg_id=payload.pg_id,
        customer_id=cust_id,
        room_number=payload.room_number,
        service_type=payload.service_type,
        requested_date=payload.requested_date or date.today(),
        time_slot=payload.time_slot or "Morning (09:00 - 12:00)",
        special_instructions=payload.special_instructions,
        status="Requested",
        created_at=datetime.utcnow(),
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return serialize_request(req)


@router.put("/housekeeping/requests/{id:int}/assign", response_model=HousekeepingRequestResponse)
def assign_housekeeping_task(
    id: int,
    payload: HousekeepingRequestAssign,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Assign a staff member to a housekeeping task.
    """
    req = db.query(HousekeepingRequest).filter(HousekeepingRequest.id == id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Housekeeping task not found.")

    staff = db.query(StaffMember).filter(StaffMember.id == payload.assigned_staff_id).first()
    if not staff:
        raise HTTPException(status_code=404, detail="Assigned staff member not found.")

    req.assigned_staff_id = staff.id
    req.status = payload.status or "Assigned"
    db.commit()
    db.refresh(req)
    return serialize_request(req)


@router.put("/housekeeping/requests/{id:int}/status", response_model=HousekeepingRequestResponse)
def update_housekeeping_status(
    id: int,
    payload: HousekeepingRequestStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Update cleaning status (e.g., In Progress, Completed, Cancelled).
    """
    req = db.query(HousekeepingRequest).filter(HousekeepingRequest.id == id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Housekeeping task not found.")

    req.status = payload.status
    if payload.completion_notes is not None:
        req.completion_notes = payload.completion_notes

    if payload.status == "Completed" and not req.completed_at:
        req.completed_at = datetime.utcnow()

    db.commit()
    db.refresh(req)
    return serialize_request(req)


@router.delete("/housekeeping/requests/{id:int}")
def delete_housekeeping_request(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.query(HousekeepingRequest).filter(HousekeepingRequest.id == id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Housekeeping task not found.")

    db.delete(req)
    db.commit()
    return {"message": "Housekeeping task removed successfully.", "success": True}


# ============================================================================
# SALARY DISBURSEMENT
# ============================================================================

@router.get("/salaries", response_model=List[StaffSalaryPaymentResponse])
def list_salary_payments(
    pg_id: Optional[int] = None,
    month: Optional[str] = None,
    staff_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List staff salary payments.
    """
    q = db.query(StaffSalaryPayment)

    if pg_id:
        q = q.filter(or_(StaffSalaryPayment.pg_id == pg_id, StaffSalaryPayment.pg_id == None))
    if month:
        q = q.filter(StaffSalaryPayment.salary_month == month)
    if staff_id:
        q = q.filter(StaffSalaryPayment.staff_id == staff_id)

    items = q.order_by(StaffSalaryPayment.payment_date.desc(), StaffSalaryPayment.id.desc()).all()
    return [serialize_salary(p) for p in items]


@router.post("/salaries", response_model=StaffSalaryPaymentResponse, status_code=status.HTTP_201_CREATED)
def record_salary_disbursement(
    payload: StaffSalaryPaymentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Records a monthly staff wage disbursement and optionally syncs it to the Expenses ledger.
    """
    staff = db.query(StaffMember).filter(StaffMember.id == payload.staff_id).first()
    if not staff:
        raise HTTPException(status_code=404, detail="Staff member not found.")

    pg_id = payload.pg_id or staff.pg_id
    pay_date = payload.payment_date or date.today()

    payment = StaffSalaryPayment(
        staff_id=staff.id,
        pg_id=pg_id,
        salary_month=payload.salary_month,
        amount=payload.amount,
        payment_date=pay_date,
        payment_mode=payload.payment_mode or "UPI",
        transaction_ref=payload.transaction_ref,
        notes=payload.notes,
        created_at=datetime.utcnow(),
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    # Optional sync to operational expenses
    if payload.sync_to_expenses and pg_id:
        expense = Expense(
            owner_id=current_user.id,
            pg_id=pg_id,
            category="Salaries",
            title=f"Salary Payout: {staff.name} ({staff.role}) - {payload.salary_month}",
            amount=payload.amount,
            expense_date=pay_date,
            billing_month=payload.salary_month,
            payment_mode=payload.payment_mode or "UPI",
            reference_number=payload.transaction_ref,
            notes=f"Auto-logged from Staff Salary Disbursement for staff ID #{staff.id}",
            created_at=datetime.utcnow(),
        )
        db.add(expense)
        db.commit()

    return serialize_salary(payment)


# ============================================================================
# EXPORT CSV
# ============================================================================

@router.get("/export")
def export_staff_roster_csv(
    pg_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Exports staff roster and housekeeping logs to CSV.
    """
    q = db.query(StaffMember)
    if pg_id:
        q = q.filter(or_(StaffMember.pg_id == pg_id, StaffMember.pg_id == None))
    staff_members = q.all()

    output = io.StringIO()
    writer = csv.writer(output)

    # Write Staff Roster
    writer.writerow(["=== STAFF ROSTER ==="])
    writer.writerow(["ID", "Name", "Role", "Phone", "Shift Timings", "Monthly Salary (INR)", "Status", "PG Property", "Joining Date"])
    for s in staff_members:
        writer.writerow([
            s.id,
            s.name,
            s.role,
            s.phone,
            s.shift_timings,
            s.monthly_salary,
            s.status,
            s.pg.name if s.pg else "All Properties",
            s.joining_date,
        ])

    writer.writerow([])
    writer.writerow(["=== RECENT HOUSEKEEPING REQUESTS ==="])
    writer.writerow(["Task ID", "Room", "Service Type", "Requested Date", "Time Slot", "Status", "Assigned Staff", "Rating (Stars)", "Resident Feedback"])

    hk_q = db.query(HousekeepingRequest)
    if pg_id:
        hk_q = hk_q.filter(HousekeepingRequest.pg_id == pg_id)
    requests = hk_q.order_by(HousekeepingRequest.id.desc()).limit(100).all()

    for r in requests:
        writer.writerow([
            r.id,
            r.room_number,
            r.service_type,
            r.requested_date,
            r.time_slot,
            r.status,
            r.assigned_staff.name if r.assigned_staff else "Unassigned",
            r.rating or "Unrated",
            r.feedback or "",
        ])

    csv_content = output.getvalue()
    filename = f"staff_housekeeping_report_{date.today().strftime('%Y%m%d')}.csv"

    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
