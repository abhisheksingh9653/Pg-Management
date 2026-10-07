"""
Smart Laundry, Linen Exchange & Valet Concierge Router
Milestone 28: Digital laundry batch tracking, fabric piece breakdowns,
monthly wash quota allowances, bed linen hygiene cycles, and over-quota billing.
"""

import io
import csv
from datetime import datetime, date, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc, func

from app.database import get_db
from app.models.user import User
from app.models.pg import PG
from app.models.customer import Customer
from app.models.payment import Payment
from app.models.laundry import (
    LaundryOrder,
    LinenExchange,
    LaundryQuota,
    generate_laundry_order_number,
    generate_bag_tag_code,
)
from app.schemas.laundry import (
    LaundryOrderCreate,
    LaundryOrderUpdate,
    LaundryStatusUpdate,
    LaundryOrderOut,
    LinenExchangeCreate,
    LinenExchangeUpdate,
    LinenExchangeOut,
    LaundryQuotaOut,
    LaundryStatsOut,
    BillToLedgerRequest,
)
from app.routers.auth import get_current_user

router = APIRouter(prefix="/laundry", tags=["Laundry & Linen Concierge"])


def get_current_month_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def get_or_create_quota(db: Session, pg_id: int, customer_id: int, month_key: Optional[str] = None) -> LaundryQuota:
    if not month_key:
        month_key = get_current_month_key()
    quota = db.query(LaundryQuota).filter_by(
        pg_id=pg_id,
        customer_id=customer_id,
        month_year=month_key
    ).first()
    if not quota:
        quota = LaundryQuota(
            pg_id=pg_id,
            customer_id=customer_id,
            month_year=month_key,
            allocated_kg=15.0,
            used_kg=0.0,
            remaining_kg=15.0,
            extra_spent=0.0,
        )
        db.add(quota)
        db.commit()
        db.refresh(quota)
    return quota


# -----------------------------------------------------------------------------
# 1. Stats KPI Ribbon
# -----------------------------------------------------------------------------
@router.get("/stats", response_model=LaundryStatsOut)
def get_laundry_stats(
    pg_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(LaundryOrder)
    linen_query = db.query(LinenExchange)

    if pg_id:
        query = query.filter(LaundryOrder.pg_id == pg_id)
        linen_query = linen_query.filter(LinenExchange.pg_id == pg_id)

    all_orders = query.all()
    active_orders = [o for o in all_orders if o.status not in ("Delivered / Returned", "Cancelled")]
    in_wash = [o for o in all_orders if o.status == "In Washing Machine"]
    ready_pickup = [o for o in all_orders if o.status == "Ready for Pickup"]

    today_date = date.today()
    delivered_today = [
        o for o in all_orders
        if o.status == "Delivered / Returned"
        and (
            (o.actual_delivered_at and o.actual_delivered_at.date() == today_date)
            or (o.updated_at and o.updated_at.date() == today_date)
        )
    ]

    due_linen = linen_query.filter(LinenExchange.status.in_(["Due", "Overdue"])).count()
    total_billed = sum(o.total_amount for o in all_orders if o.total_amount > 0)

    return LaundryStatsOut(
        active_orders=len(active_orders),
        in_wash_cycle=len(in_wash),
        ready_for_pickup=len(ready_pickup),
        delivered_today=len(delivered_today),
        linen_exchanges_due=due_linen,
        total_billed_amount=round(total_billed, 2),
    )


# -----------------------------------------------------------------------------
# 2. Laundry Orders CRUD & Workflow
# -----------------------------------------------------------------------------
@router.get("/orders", response_model=List[LaundryOrderOut])
def list_laundry_orders(
    pg_id: Optional[int] = None,
    customer_id: Optional[int] = None,
    status: Optional[str] = None,
    service_type: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(LaundryOrder).join(Customer, LaundryOrder.customer_id == Customer.id).join(PG, LaundryOrder.pg_id == PG.id)

    if pg_id:
        query = query.filter(LaundryOrder.pg_id == pg_id)
    if customer_id:
        query = query.filter(LaundryOrder.customer_id == customer_id)
    if status and status != "All":
        query = query.filter(LaundryOrder.status == status)
    if service_type and service_type != "All":
        query = query.filter(LaundryOrder.service_type == service_type)
    if search:
        search_filter = f"%{search}%"
        query = query.filter(
            or_(
                LaundryOrder.order_number.ilike(search_filter),
                LaundryOrder.bag_tag_code.ilike(search_filter),
                Customer.name.ilike(search_filter),
                Customer.room_no.ilike(search_filter),
            )
        )

    orders = query.order_by(desc(LaundryOrder.intake_date)).all()
    results = []
    for o in orders:
        data = LaundryOrderOut.model_validate(o)
        data.customer_name = o.customer.name if o.customer else "Unknown"
        data.customer_room = o.customer.room_no if o.customer else "-"
        data.pg_name = o.pg.name if o.pg else "-"
        results.append(data)
    return results


@router.post("/orders", response_model=LaundryOrderOut, status_code=status.HTTP_201_CREATED)
def create_laundry_order(
    payload: LaundryOrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    customer = db.query(Customer).filter_by(id=payload.customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    pg = db.query(PG).filter_by(id=payload.pg_id).first()
    if not pg:
        raise HTTPException(status_code=404, detail="PG property not found")

    # Auto piece count if not supplied
    pieces = payload.total_pieces
    if not pieces or pieces == 0:
        pieces = (
            payload.shirt_count
            + payload.pant_count
            + payload.innerwear_count
            + payload.towel_count
            + payload.bedsheet_count
            + payload.other_count
        )

    weight = payload.total_weight_kg

    # Quota evaluation
    quota = get_or_create_quota(db, payload.pg_id, payload.customer_id)
    if weight <= quota.remaining_kg:
        quota_free = weight
        billable_weight = 0.0
        quota.used_kg = round(quota.used_kg + weight, 2)
        quota.remaining_kg = round(max(0.0, quota.allocated_kg - quota.used_kg), 2)
    else:
        quota_free = max(0.0, quota.remaining_kg)
        billable_weight = round(weight - quota_free, 2)
        quota.used_kg = round(quota.used_kg + weight, 2)
        quota.remaining_kg = 0.0

    rate = payload.rate_per_kg or 50.0
    extra = payload.extra_charges or 0.0
    if payload.express_service and extra == 0.0:
        extra = 100.0  # Default express service premium

    base_cost = billable_weight * rate
    total_cost = round(base_cost + extra, 2)

    payment_stat = "Included in Rent" if total_cost == 0.0 else "Pending Settlement"

    delivery_date = payload.expected_delivery_date
    if not delivery_date:
        days_ahead = 1 if payload.express_service else 3
        delivery_date = date.today() + timedelta(days=days_ahead)

    bag_tag = payload.bag_tag_code or generate_bag_tag_code()

    order = LaundryOrder(
        pg_id=payload.pg_id,
        customer_id=payload.customer_id,
        order_number=generate_laundry_order_number(),
        bag_tag_code=bag_tag,
        service_type=payload.service_type,
        status="Intake / Received",
        total_pieces=pieces,
        total_weight_kg=weight,
        shirt_count=payload.shirt_count,
        pant_count=payload.pant_count,
        innerwear_count=payload.innerwear_count,
        towel_count=payload.towel_count,
        bedsheet_count=payload.bedsheet_count,
        other_count=payload.other_count,
        express_service=payload.express_service,
        quota_free_applied_kg=quota_free,
        billable_weight_kg=billable_weight,
        rate_per_kg=rate,
        extra_charges=extra,
        total_amount=total_cost,
        payment_status=payment_stat,
        expected_delivery_date=delivery_date,
        notes=payload.notes,
    )

    if total_cost > 0:
        quota.extra_spent = round(quota.extra_spent + total_cost, 2)

    db.add(order)
    db.commit()
    db.refresh(order)

    out = LaundryOrderOut.model_validate(order)
    out.customer_name = customer.name
    out.customer_room = customer.room_no
    out.pg_name = pg.name
    return out


@router.get("/orders/{order_id}", response_model=LaundryOrderOut)
def get_laundry_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = db.query(LaundryOrder).filter_by(id=order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Laundry order not found")

    out = LaundryOrderOut.model_validate(order)
    out.customer_name = order.customer.name if order.customer else "Unknown"
    out.customer_room = order.customer.room_no if order.customer else "-"
    out.pg_name = order.pg.name if order.pg else "-"
    return out


@router.put("/orders/{order_id}", response_model=LaundryOrderOut)
def update_laundry_order(
    order_id: int,
    payload: LaundryOrderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = db.query(LaundryOrder).filter_by(id=order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Laundry order not found")

    update_dict = payload.model_dump(exclude_unset=True)
    for field, val in update_dict.items():
        setattr(order, field, val)

    # Recalculate pieces if updated
    if any(k in update_dict for k in ("shirt_count", "pant_count", "innerwear_count", "towel_count", "bedsheet_count", "other_count")):
        order.total_pieces = (
            order.shirt_count
            + order.pant_count
            + order.innerwear_count
            + order.towel_count
            + order.bedsheet_count
            + order.other_count
        )

    if order.status == "Delivered / Returned" and not order.actual_delivered_at:
        order.actual_delivered_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(order)

    out = LaundryOrderOut.model_validate(order)
    out.customer_name = order.customer.name if order.customer else "Unknown"
    out.customer_room = order.customer.room_no if order.customer else "-"
    out.pg_name = order.pg.name if order.pg else "-"
    return out


@router.post("/orders/{order_id}/status", response_model=LaundryOrderOut)
def transition_laundry_status(
    order_id: int,
    payload: LaundryStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = db.query(LaundryOrder).filter_by(id=order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Laundry order not found")

    order.status = payload.status
    if payload.notes:
        existing = order.notes or ""
        order.notes = f"{existing}\n[{payload.status}]: {payload.notes}".strip()

    if payload.status == "Delivered / Returned":
        order.actual_delivered_at = payload.actual_delivered_at or datetime.now(timezone.utc)

    db.commit()
    db.refresh(order)

    out = LaundryOrderOut.model_validate(order)
    out.customer_name = order.customer.name if order.customer else "Unknown"
    out.customer_room = order.customer.room_no if order.customer else "-"
    out.pg_name = order.pg.name if order.pg else "-"
    return out


@router.post("/orders/{order_id}/bill-to-ledger")
def bill_order_to_ledger(
    order_id: int,
    payload: BillToLedgerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = db.query(LaundryOrder).filter_by(id=order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Laundry order not found")

    if order.total_amount <= 0:
        return {"status": "info", "message": "Order amount is ₹0.00. No financial ledger entry needed."}

    if order.payment_status == "Paid / Ledger Billed":
        return {"status": "info", "message": "Order is already settled and billed to ledger."}

    month_key = date.today().strftime("%Y-%m")
    receipt_num = f"REC-LND-{date.today().strftime('%y%m')}-{order.id}"
    payment = Payment(
        customer_id=order.customer_id,
        amount_paid=order.total_amount,
        total_due=order.total_amount,
        billing_month=month_key,
        payment_date=date.today(),
        payment_mode=payload.payment_mode or "UPI",
        status="paid",
        receipt_number=receipt_num,
        notes=f"Laundry Surcharge: Order #{order.order_number} ({order.service_type}, Tag: {order.bag_tag_code}). {payload.notes or ''}".strip(),
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    order.payment_status = "Paid / Ledger Billed"
    order.linked_payment_id = payment.id
    db.commit()

    return {
        "status": "success",
        "message": f"Successfully billed ₹{order.total_amount} to Financial Ledger.",
        "payment_id": payment.id,
        "ledger_entry_id": payment.id,
        "payment_status": order.payment_status,
    }


@router.delete("/orders/{order_id}")
def delete_laundry_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = db.query(LaundryOrder).filter_by(id=order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Laundry order not found")

    db.delete(order)
    db.commit()
    return {"status": "success", "message": f"Laundry order #{order_id} deleted successfully"}


# -----------------------------------------------------------------------------
# 3. Linen Exchange Roster
# -----------------------------------------------------------------------------
@router.get("/linen", response_model=List[LinenExchangeOut])
def list_linen_exchanges(
    pg_id: Optional[int] = None,
    customer_id: Optional[int] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(LinenExchange).join(Customer, LinenExchange.customer_id == Customer.id).join(PG, LinenExchange.pg_id == PG.id)

    if pg_id:
        query = query.filter(LinenExchange.pg_id == pg_id)
    if customer_id:
        query = query.filter(LinenExchange.customer_id == customer_id)
    if status and status != "All":
        query = query.filter(LinenExchange.status == status)
    if search:
        search_filter = f"%{search}%"
        query = query.filter(
            or_(
                Customer.name.ilike(search_filter),
                Customer.room_no.ilike(search_filter),
                LinenExchange.room_number.ilike(search_filter),
                LinenExchange.items_issued.ilike(search_filter),
            )
        )

    items = query.order_by(desc(LinenExchange.cycle_date)).all()
    results = []
    for item in items:
        data = LinenExchangeOut.model_validate(item)
        data.customer_name = item.customer.name if item.customer else "Unknown"
        data.customer_room = item.customer.room_no if item.customer else "-"
        data.pg_name = item.pg.name if item.pg else "-"
        results.append(data)
    return results


@router.post("/linen", response_model=LinenExchangeOut, status_code=status.HTTP_201_CREATED)
def create_linen_exchange(
    payload: LinenExchangeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    customer = db.query(Customer).filter_by(id=payload.customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    pg = db.query(PG).filter_by(id=payload.pg_id).first()
    if not pg:
        raise HTTPException(status_code=404, detail="PG property not found")

    room = payload.room_number or customer.room_no or "-"
    bed = payload.bed_number or customer.bed_no or "-"

    linen = LinenExchange(
        pg_id=payload.pg_id,
        customer_id=payload.customer_id,
        room_number=room,
        bed_number=bed,
        cycle_date=payload.cycle_date or date.today(),
        items_issued=payload.items_issued,
        status=payload.status,
        staff_handler=payload.staff_handler or "Staff Concierge",
        notes=payload.notes,
    )
    db.add(linen)
    db.commit()
    db.refresh(linen)

    out = LinenExchangeOut.model_validate(linen)
    out.customer_name = customer.name
    out.customer_room = customer.room_no
    out.pg_name = pg.name
    return out


@router.put("/linen/{linen_id}/status", response_model=LinenExchangeOut)
def update_linen_status(
    linen_id: int,
    payload: LinenExchangeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    linen = db.query(LinenExchange).filter_by(id=linen_id).first()
    if not linen:
        raise HTTPException(status_code=404, detail="Linen exchange record not found")

    update_dict = payload.model_dump(exclude_unset=True)
    for field, val in update_dict.items():
        setattr(linen, field, val)

    db.commit()
    db.refresh(linen)

    out = LinenExchangeOut.model_validate(linen)
    out.customer_name = linen.customer.name if linen.customer else "Unknown"
    out.customer_room = linen.customer.room_no if linen.customer else "-"
    out.pg_name = linen.pg.name if linen.pg else "-"
    return out


@router.delete("/linen/{linen_id}")
def delete_linen_exchange(
    linen_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    linen = db.query(LinenExchange).filter_by(id=linen_id).first()
    if not linen:
        raise HTTPException(status_code=404, detail="Linen exchange record not found")

    db.delete(linen)
    db.commit()
    return {"status": "success", "message": f"Linen exchange record #{linen_id} deleted successfully"}


# -----------------------------------------------------------------------------
# 4. Quotas & Allowances
# -----------------------------------------------------------------------------
@router.get("/quotas", response_model=List[LaundryQuotaOut])
def list_laundry_quotas(
    pg_id: Optional[int] = None,
    month_year: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not month_year:
        month_year = get_current_month_key()

    query = db.query(LaundryQuota).join(Customer, LaundryQuota.customer_id == Customer.id).filter(LaundryQuota.month_year == month_year)
    if pg_id:
        query = query.filter(LaundryQuota.pg_id == pg_id)

    quotas = query.all()
    results = []
    for q in quotas:
        out = LaundryQuotaOut.model_validate(q)
        out.customer_name = q.customer.name if q.customer else "Unknown"
        out.customer_room = q.customer.room_no if q.customer else "-"
        results.append(out)
    return results


# -----------------------------------------------------------------------------
# 5. CSV Export Engine
# -----------------------------------------------------------------------------
@router.get("/export")
def export_laundry_csv(
    export_type: str = Query("orders", pattern="^(orders|linen)$"),
    pg_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    output = io.StringIO()
    writer = csv.writer(output)

    if export_type == "orders":
        writer.writerow([
            "Order ID",
            "Order Number",
            "Bag Tag Code",
            "PG Name",
            "Resident Name",
            "Room",
            "Service Type",
            "Status",
            "Pieces",
            "Weight (kg)",
            "Quota Free (kg)",
            "Billable Weight (kg)",
            "Total Amount (INR)",
            "Payment Status",
            "Intake Date",
            "Delivered At",
        ])
        query = db.query(LaundryOrder).join(Customer).join(PG)
        if pg_id:
            query = query.filter(LaundryOrder.pg_id == pg_id)
        for o in query.order_by(desc(LaundryOrder.intake_date)).all():
            writer.writerow([
                o.id,
                o.order_number,
                o.bag_tag_code,
                o.pg.name if o.pg else "-",
                o.customer.name if o.customer else "-",
                o.customer.room_no if o.customer else "-",
                o.service_type,
                o.status,
                o.total_pieces,
                o.total_weight_kg,
                o.quota_free_applied_kg,
                o.billable_weight_kg,
                o.total_amount,
                o.payment_status,
                o.intake_date.strftime("%Y-%m-%d %H:%M") if o.intake_date else "-",
                o.actual_delivered_at.strftime("%Y-%m-%d %H:%M") if o.actual_delivered_at else "-",
            ])
        filename = f"laundry_orders_{date.today().isoformat()}.csv"
    else:
        writer.writerow([
            "ID",
            "PG Name",
            "Resident Name",
            "Room",
            "Bed",
            "Cycle Date",
            "Items Issued",
            "Status",
            "Cleanliness Rating",
            "Staff Handler",
            "Notes",
        ])
        query = db.query(LinenExchange).join(Customer).join(PG)
        if pg_id:
            query = query.filter(LinenExchange.pg_id == pg_id)
        for l in query.order_by(desc(LinenExchange.cycle_date)).all():
            writer.writerow([
                l.id,
                l.pg.name if l.pg else "-",
                l.customer.name if l.customer else "-",
                l.room_number,
                l.bed_number,
                l.cycle_date.strftime("%Y-%m-%d") if l.cycle_date else "-",
                l.items_issued,
                l.status,
                l.cleanliness_rating or "-",
                l.staff_handler or "-",
                l.notes or "",
            ])
        filename = f"linen_exchanges_{date.today().isoformat()}.csv"

    output.seek(0)
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
