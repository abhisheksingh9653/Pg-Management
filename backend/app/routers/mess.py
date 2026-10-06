from datetime import date, datetime, timedelta
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.customer import Customer
from app.models.mess import MealAttendance, MealLeave, MessMenu
from app.models.pg import PG
from app.models.user import User
from app.schemas.mess import (
    DailyHeadcountResponse,
    DayMenu,
    HeadcountBreakdown,
    KitchenPrepSheetResponse,
    MealAttendanceBatchRequest,
    MealAttendanceRecord,
    MealLeaveCreate,
    MealLeaveResponse,
    MealLeaveUpdate,
    MessMenuCreate,
    MessMenuResponse,
    MessMenuUpdate,
    MessStatsResponse,
    WeeklyMenuResponse,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/mess", tags=["Mess & Meal Attendance Management"])

DAYS_OF_WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MEAL_TYPES = ["Breakfast", "Lunch", "Snacks", "Dinner"]


def to_menu_response(m: MessMenu) -> MessMenuResponse:
    return MessMenuResponse(
        id=m.id,
        pg_id=m.pg_id,
        pg_name=m.pg.name if m.pg else None,
        day_of_week=m.day_of_week,
        meal_type=m.meal_type,
        title=m.title,
        items_description=m.items_description,
        dietary_type=m.dietary_type,
        is_special=m.is_special,
        timings=m.timings,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


def to_leave_response(l: MealLeave) -> MealLeaveResponse:
    c = l.customer
    return MealLeaveResponse(
        id=l.id,
        pg_id=l.pg_id,
        pg_name=l.pg.name if l.pg else None,
        customer_id=l.customer_id,
        customer_name=c.name if c else "Resident",
        customer_phone=c.phone if c else "-",
        room_no=c.room_no if c else None,
        bed_no=c.bed_no if c else None,
        start_date=l.start_date,
        end_date=l.end_date,
        total_days=l.total_days,
        meals_affected=l.meals_affected,
        reason=l.reason,
        status=l.status,
        rebate_eligible=l.rebate_eligible,
        rebate_amount_per_day=l.rebate_amount_per_day or 100.0,
        total_rebate_amount=l.total_rebate_amount or 0.0,
        is_rebate_credited=l.is_rebate_credited,
        admin_notes=l.admin_notes,
        created_at=l.created_at,
    )


# ============================================================================
# 1. MESS OVERVIEW & METRICS
# ============================================================================

@router.get("/stats", response_model=MessStatsResponse)
def get_mess_stats(
    pg_id: Optional[int] = Query(None, description="Optional filter by PG property"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns real-time headcount stats, leaves, and mess rebate metrics for kitchen operations.
    """
    today = date.today()
    pg_query = db.query(PG.id).filter(PG.owner_id == current_user.id)
    if pg_id:
        pg_query = pg_query.filter(PG.id == pg_id)
    pg_ids = [r[0] for r in pg_query.all()]

    if not pg_ids:
        return MessStatsResponse(
            today_date=today,
            total_active_residents=0,
            today_breakfast_headcount=0,
            today_lunch_headcount=0,
            today_dinner_headcount=0,
            residents_on_leave_today=0,
            pending_leave_applications=0,
            approved_rebates_this_month=0.0,
            total_meals_saved_this_month=0,
        )

    # Active residents in selected properties
    total_active = (
        db.query(Customer)
        .filter(Customer.pg_id.in_(pg_ids), Customer.status == "active")
        .count()
    )

    # Residents currently on approved meal leave today
    on_leave_today_ids = {
        row[0]
        for row in db.query(MealLeave.customer_id)
        .filter(
            MealLeave.pg_id.in_(pg_ids),
            MealLeave.status == "Approved",
            MealLeave.start_date <= today,
            MealLeave.end_date >= today,
        )
        .all()
    }
    residents_on_leave_count = len(on_leave_today_ids)

    # Calculate headcount for each meal today
    def get_meal_headcount(meal_name: str) -> int:
        skipped_or_leave = (
            db.query(MealAttendance)
            .filter(
                MealAttendance.pg_id.in_(pg_ids),
                MealAttendance.date == today,
                MealAttendance.meal_type == meal_name,
                MealAttendance.status.in_(["Skipped", "Leave"]),
            )
            .count()
        )
        # Baseline is active residents minus those who skipped or are on leave
        count = max(0, total_active - max(skipped_or_leave, len(on_leave_today_ids)))
        return count

    # Pending leave requests
    pending_leaves = (
        db.query(MealLeave)
        .filter(MealLeave.pg_id.in_(pg_ids), MealLeave.status == "Pending")
        .count()
    )

    # Monthly approved rebates
    month_start = date(today.year, today.month, 1)
    approved_rebates = (
        db.query(func.sum(MealLeave.total_rebate_amount))
        .filter(
            MealLeave.pg_id.in_(pg_ids),
            MealLeave.status == "Approved",
            MealLeave.start_date >= month_start,
        )
        .scalar()
        or 0.0
    )

    # Meals saved this month (skipped or on leave attendance records)
    meals_saved = (
        db.query(MealAttendance)
        .filter(
            MealAttendance.pg_id.in_(pg_ids),
            MealAttendance.date >= month_start,
            MealAttendance.status.in_(["Skipped", "Leave"]),
        )
        .count()
    )

    b_count = get_meal_headcount("Breakfast")
    l_count = get_meal_headcount("Lunch")
    d_count = get_meal_headcount("Dinner")
    return MessStatsResponse(
        today_date=today,
        total_active_residents=total_active,
        today_breakfast_headcount=b_count,
        breakfast_headcount=b_count,
        today_lunch_headcount=l_count,
        lunch_headcount=l_count,
        today_dinner_headcount=d_count,
        dinner_headcount=d_count,
        residents_on_leave_today=residents_on_leave_count,
        active_leaves_today=residents_on_leave_count,
        pending_leave_applications=pending_leaves,
        pending_leave_requests=pending_leaves,
        approved_rebates_this_month=round(approved_rebates, 2),
        total_rebate_estimated=round(approved_rebates, 2),
        total_meals_saved_this_month=meals_saved,
    )


# ============================================================================
# 2. MESS MENU MANAGEMENT
# ============================================================================

@router.get("/menu", response_model=WeeklyMenuResponse)
def get_weekly_menu(
    pg_id: Optional[int] = Query(None, description="PG property ID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns full 7-day weekly mess schedule organized by day of week and meal type.
    """
    if pg_id is None:
        first_pg = db.query(PG).filter(PG.owner_id == current_user.id).first()
        if not first_pg:
            raise HTTPException(status_code=404, detail="No PG properties found.")
        target_pg = first_pg
    else:
        target_pg = db.query(PG).filter(PG.id == pg_id, PG.owner_id == current_user.id).first()
        if not target_pg:
            raise HTTPException(status_code=404, detail="PG property not found or unauthorized.")

    menus = (
        db.query(MessMenu)
        .filter(MessMenu.pg_id == target_pg.id)
        .all()
    )

    # Index menus by (day, meal_type)
    indexed_menus = {(m.day_of_week.capitalize(), m.meal_type.capitalize()): to_menu_response(m) for m in menus}

    schedule = []
    for day in DAYS_OF_WEEK:
        day_meals = {}
        for m_type in MEAL_TYPES:
            day_meals[m_type] = indexed_menus.get((day, m_type), None)
        schedule.append(DayMenu(day=day, meals=day_meals))

    return WeeklyMenuResponse(
        pg_id=target_pg.id,
        pg_name=target_pg.name,
        schedule=schedule,
        days=schedule,
        total_items=len(menus),
    )


@router.post("/menu", response_model=MessMenuResponse, status_code=status.HTTP_201_CREATED)
def create_or_update_menu_item(
    payload: MessMenuCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Creates or updates a menu item for a specific PG property, day of week, and meal type.
    """
    pg = db.query(PG).filter(PG.id == payload.pg_id, PG.owner_id == current_user.id).first()
    if not pg:
        raise HTTPException(status_code=404, detail="PG property not found or unauthorized.")

    day_clean = payload.day_of_week.strip().capitalize()
    meal_clean = payload.meal_type.strip().capitalize()

    existing = (
        db.query(MessMenu)
        .filter(
            MessMenu.pg_id == pg.id,
            MessMenu.day_of_week == day_clean,
            MessMenu.meal_type == meal_clean,
        )
        .first()
    )

    if existing:
        existing.title = payload.title.strip()
        existing.items_description = payload.items_description.strip() if payload.items_description else None
        existing.dietary_type = payload.dietary_type
        existing.is_special = payload.is_special
        existing.timings = payload.timings
        existing.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(existing)
        return to_menu_response(existing)

    new_item = MessMenu(
        user_id=current_user.id,
        pg_id=pg.id,
        day_of_week=day_clean,
        meal_type=meal_clean,
        title=payload.title.strip(),
        items_description=payload.items_description.strip() if payload.items_description else None,
        dietary_type=payload.dietary_type,
        is_special=payload.is_special,
        timings=payload.timings,
    )
    db.add(new_item)
    db.commit()
    db.refresh(new_item)
    return to_menu_response(new_item)


@router.delete("/menu/{menu_id}")
def delete_menu_item(
    menu_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deletes a menu item entry."""
    item = (
        db.query(MessMenu)
        .filter(MessMenu.id == menu_id, MessMenu.user_id == current_user.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Menu entry not found.")

    db.delete(item)
    db.commit()
    return {"message": "Menu item deleted successfully."}


# ============================================================================
# 3. DAILY HEADCOUNT & ATTENDANCE ROSTER
# ============================================================================

@router.get("/headcount", response_model=DailyHeadcountResponse)
def get_daily_headcount(
    target_date: Optional[date] = Query(None, description="Date for headcount (defaults to today)"),
    pg_id: Optional[int] = Query(None, description="PG property ID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns kitchen headcount breakdown across all meal slots for a given date,
    including individual resident status list (Attending, Skipped, On Leave).
    """
    check_date = target_date or date.today()
    day_name = check_date.strftime("%A")

    if pg_id is None:
        target_pg = db.query(PG).filter(PG.owner_id == current_user.id).first()
        if not target_pg:
            raise HTTPException(status_code=404, detail="No properties found.")
    else:
        target_pg = db.query(PG).filter(PG.id == pg_id, PG.owner_id == current_user.id).first()
        if not target_pg:
            raise HTTPException(status_code=404, detail="Property not found or unauthorized.")

    active_customers = (
        db.query(Customer)
        .filter(Customer.pg_id == target_pg.id, Customer.status == "active")
        .order_by(Customer.room_no.asc(), Customer.bed_no.asc())
        .all()
    )
    total_active = len(active_customers)

    # Approved leaves active on check_date
    approved_leaves = (
        db.query(MealLeave)
        .filter(
            MealLeave.pg_id == target_pg.id,
            MealLeave.status == "Approved",
            MealLeave.start_date <= check_date,
            MealLeave.end_date >= check_date,
        )
        .all()
    )
    leave_customer_ids = {l.customer_id for l in approved_leaves}

    # Recorded attendances on check_date
    attendances = (
        db.query(MealAttendance)
        .filter(MealAttendance.pg_id == target_pg.id, MealAttendance.date == check_date)
        .all()
    )
    # Map (customer_id, meal_type) -> status
    att_map = {(a.customer_id, a.meal_type): a.status for a in attendances}

    # Fetch scheduled menus for this day of week
    menus = (
        db.query(MessMenu)
        .filter(MessMenu.pg_id == target_pg.id, MessMenu.day_of_week == day_name)
        .all()
    )
    menu_titles = {m.meal_type: m.title for m in menus}

    headcount_map: Dict[str, HeadcountBreakdown] = {}
    for m_type in MEAL_TYPES:
        skipped = 0
        on_leave = 0
        attending = 0

        for c in active_customers:
            if c.id in leave_customer_ids:
                on_leave += 1
            else:
                user_status = att_map.get((c.id, m_type), "Attended")
                if user_status == "Skipped":
                    skipped += 1
                elif user_status == "Leave":
                    on_leave += 1
                else:
                    attending += 1

        headcount_map[m_type] = HeadcountBreakdown(
            meal_type=m_type,
            menu_title=menu_titles.get(m_type, "Standard Daily Menu"),
            expected_diners=attending,
            attending_count=attending,
            skipped_count=skipped,
            on_leave_count=on_leave,
            total_active_residents=total_active,
        )

    # Generate resident roster for current / next relevant meal (e.g. Lunch or Dinner)
    default_meal = "Dinner" if datetime.now().hour >= 14 else "Lunch"
    roster: List[MealAttendanceRecord] = []
    for c in active_customers:
        is_leave = c.id in leave_customer_ids
        if is_leave:
            c_status = "Leave"
            c_marked = "System (Approved Leave)"
        else:
            c_status = att_map.get((c.id, default_meal), "Attended")
            c_marked = "Caretaker / Self"

        b_status = "Leave" if is_leave else att_map.get((c.id, "Breakfast"), "Attended")
        l_status = "Leave" if is_leave else att_map.get((c.id, "Lunch"), "Attended")
        d_status = "Leave" if is_leave else att_map.get((c.id, "Dinner"), "Attended")

        roster.append(
            MealAttendanceRecord(
                customer_id=c.id,
                customer_name=c.name,
                phone=c.phone,
                room_no=c.room_no,
                bed_no=c.bed_no,
                pg_id=target_pg.id,
                pg_name=target_pg.name,
                meal_type=default_meal,
                status=c_status,
                marked_by=c_marked,
                is_on_leave=is_leave,
                meals={
                    "Breakfast": b_status,
                    "Lunch": l_status,
                    "Dinner": d_status,
                },
            )
        )

    return DailyHeadcountResponse(
        date=check_date,
        pg_id=target_pg.id,
        pg_name=target_pg.name,
        total_active_residents=total_active,
        headcount=headcount_map,
        attending_residents=roster,
        residents=roster,
    )


@router.post("/attendance/mark")
def mark_meal_attendance_batch(
    payload: MealAttendanceBatchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Caretaker / manager batch punch or toggle for resident meal attendance.
    """
    pg = db.query(PG).filter(PG.id == payload.pg_id, PG.owner_id == current_user.id).first()
    if not pg:
        raise HTTPException(status_code=404, detail="PG property not found or unauthorized.")

    marked_count = 0
    items = payload.attendance_list or payload.attendances or []
    for item in items:
        cust_id = item.get("customer_id")
        new_status = item.get("status", "Attended")

        if not cust_id:
            continue

        existing = (
            db.query(MealAttendance)
            .filter(
                MealAttendance.pg_id == pg.id,
                MealAttendance.customer_id == cust_id,
                MealAttendance.date == payload.date,
                MealAttendance.meal_type == payload.meal_type,
            )
            .first()
        )

        if existing:
            existing.status = new_status
            existing.marked_by = current_user.username
        else:
            rec = MealAttendance(
                user_id=current_user.id,
                pg_id=pg.id,
                customer_id=cust_id,
                date=payload.date,
                meal_type=payload.meal_type,
                status=new_status,
                marked_by=current_user.username,
            )
            db.add(rec)
        marked_count += 1

    db.commit()
    return {
        "message": f"Successfully updated attendance for {marked_count} residents.",
        "count": marked_count,
        "updated_count": marked_count,
    }


# ============================================================================
# 4. RESIDENT MEAL LEAVE & REBATE DESK
# ============================================================================

@router.get("/leaves", response_model=List[MealLeaveResponse])
def list_meal_leaves(
    pg_id: Optional[int] = Query(None, description="Filter by PG property"),
    status: Optional[str] = Query(None, description="Filter by status (Pending, Approved, Rejected)"),
    search: Optional[str] = Query(None, description="Search keyword"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lists meal leave applications submitted by residents with rebate status.
    """
    query = (
        db.query(MealLeave)
        .join(Customer, MealLeave.customer_id == Customer.id)
        .join(PG, MealLeave.pg_id == PG.id)
        .filter(MealLeave.user_id == current_user.id)
    )

    if pg_id is not None:
        query = query.filter(MealLeave.pg_id == pg_id)

    if status and status.strip():
        query = query.filter(func.lower(MealLeave.status) == status.strip().lower())

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(Customer.name).like(term),
                func.lower(Customer.phone).like(term),
                func.lower(Customer.room_no).like(term),
                func.lower(MealLeave.reason).like(term),
            )
        )

    leaves = query.order_by(MealLeave.id.desc()).offset(offset).limit(limit).all()
    return [to_leave_response(l) for l in leaves]


@router.post("/leaves", response_model=MealLeaveResponse, status_code=status.HTTP_201_CREATED)
def create_meal_leave_admin(
    payload: MealLeaveCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Creates a meal leave record directly on behalf of a resident.
    """
    if not payload.customer_id:
        raise HTTPException(status_code=400, detail="customer_id is required.")

    customer = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(Customer.id == payload.customer_id, PG.owner_id == current_user.id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=404, detail="Resident not found or unauthorized.")

    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date cannot be earlier than start date.")

    total_days = (payload.end_date - payload.start_date).days + 1
    rebate_eligible = total_days >= 3  # Standard hostel policy: >= 3 days gets mess rebate
    rebate_rate = 100.0  # ₹100/day
    total_rebate = round(total_days * rebate_rate, 2) if rebate_eligible else 0.0

    leave = MealLeave(
        user_id=current_user.id,
        pg_id=customer.pg_id,
        customer_id=customer.id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        meals_affected=payload.meals_affected,
        total_days=total_days,
        reason=payload.reason,
        status="Approved",
        rebate_eligible=rebate_eligible,
        rebate_amount_per_day=rebate_rate,
        total_rebate_amount=total_rebate,
        admin_notes="Directly recorded by Management",
    )
    db.add(leave)
    db.commit()
    db.refresh(leave)
    return to_leave_response(leave)


@router.put("/leaves/{leave_id}", response_model=MealLeaveResponse)
def update_meal_leave(
    leave_id: int,
    payload: MealLeaveUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Approves or rejects a resident meal leave and calculates/adjusts mess rebate credit.
    """
    leave = (
        db.query(MealLeave)
        .filter(MealLeave.id == leave_id, MealLeave.user_id == current_user.id)
        .first()
    )
    if not leave:
        raise HTTPException(status_code=404, detail="Meal leave application not found.")

    if payload.status is not None:
        leave.status = payload.status.capitalize()

    if payload.rebate_eligible is not None:
        leave.rebate_eligible = payload.rebate_eligible

    if payload.rebate_amount_per_day is not None:
        leave.rebate_amount_per_day = payload.rebate_amount_per_day

    if payload.is_rebate_credited is not None:
        leave.is_rebate_credited = payload.is_rebate_credited

    if payload.admin_notes is not None:
        leave.admin_notes = payload.admin_notes

    # Recompute total rebate if approved and eligible
    if leave.status == "Approved" and leave.rebate_eligible:
        rate = leave.rebate_amount_per_day or 100.0
        leave.total_rebate_amount = round(leave.total_days * rate, 2)
    elif leave.status in ("Rejected", "Cancelled"):
        leave.total_rebate_amount = 0.0
        leave.rebate_eligible = False

    db.commit()
    db.refresh(leave)
    return to_leave_response(leave)


# ============================================================================
# 5. PRINTABLE KITCHEN PREPARATION SHEET
# ============================================================================

@router.get("/kitchen-sheet", response_model=KitchenPrepSheetResponse)
def get_kitchen_preparation_sheet(
    target_date: Optional[date] = Query(None, description="Date for kitchen preparation"),
    pg_id: Optional[int] = Query(None, description="PG property ID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Generates a clean kitchen preparation sheet for cooks and caretakers
    with meal headcounts, menus, and dietary totals.
    """
    headcount_data = get_daily_headcount(target_date, pg_id, current_user, db)
    target_pg = db.query(PG).filter(PG.id == headcount_data.pg_id).first()

    meal_list = list(headcount_data.headcount.values())
    veg_count = headcount_data.total_active_residents  # Default baseline

    return KitchenPrepSheetResponse(
        date=headcount_data.date,
        day=headcount_data.date.strftime("%A"),
        property_name=target_pg.name if target_pg else "PG Residency",
        property_address=target_pg.address if target_pg else "-",
        total_capacity=headcount_data.total_active_residents,
        meals=meal_list,
        dietary_summary={"Veg": veg_count, "Non-Veg": 0, "Egg": 0},
        notes="Please prepare food according to confirmed diner headcount to minimize wastage.",
    )
