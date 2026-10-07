"""
Vendors Directory, Maintenance Work Orders & AMC Contracts Router
Provides complete contractor directory, work order dispatch with automated
expense sync, annual maintenance contract management, and service visit logs.
"""

import csv
import io
from datetime import datetime, date, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.expense import Expense
from app.models.pg import PG
from app.models.user import User
from app.models.vendor import AMCContract, AMCServiceLog, Vendor, WorkOrder, generate_amc_number, generate_work_order_number
from app.schemas.vendor import (
    AMCContractCreate,
    AMCContractRenewRequest,
    AMCContractResponse,
    AMCContractUpdate,
    AMCServiceLogCreate,
    AMCServiceLogResponse,
    VendorCreate,
    VendorDeskStatsResponse,
    VendorResponse,
    VendorUpdate,
    WorkOrderCreate,
    WorkOrderInvoiceRequest,
    WorkOrderResponse,
    WorkOrderUpdate,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/vendors", tags=["Vendors, Work Orders & AMC Desk"])


def _calculate_next_service_date(service_date: date, frequency: str) -> date:
    freq_map = {
        "Monthly": 30,
        "Bi-Monthly": 60,
        "Quarterly": 90,
        "Half-Yearly": 180,
        "Annual": 365,
    }
    days = freq_map.get(frequency, 30)
    return service_date + timedelta(days=days)


def _enrich_vendor(v: Vendor, db: Session) -> VendorResponse:
    active_wo = db.query(WorkOrder).filter(
        WorkOrder.vendor_id == v.id,
        WorkOrder.status.in_(["Draft", "Assigned / In Progress"])
    ).count()
    active_amc = db.query(AMCContract).filter(
        AMCContract.vendor_id == v.id,
        AMCContract.status.in_(["Active", "Expiring Soon"])
    ).count()
    pg_name = v.pg.name if v.pg else None

    return VendorResponse(
        id=v.id,
        pg_id=v.pg_id,
        pg_name=pg_name,
        name=v.name,
        category=v.category,
        contact_person=v.contact_person,
        phone=v.phone,
        email=v.email,
        address=v.address,
        gstin=v.gstin,
        bank_details=v.bank_details,
        rating=v.rating,
        status=v.status,
        notes=v.notes,
        active_work_orders_count=active_wo,
        active_amc_count=active_amc,
        created_at=v.created_at,
        updated_at=v.updated_at,
    )


def _enrich_work_order(wo: WorkOrder) -> WorkOrderResponse:
    pg_name = wo.pg.name if wo.pg else None
    v_name = wo.vendor.name if wo.vendor else None
    v_phone = wo.vendor.phone if wo.vendor else None
    v_cat = wo.vendor.category if wo.vendor else None

    return WorkOrderResponse(
        id=wo.id,
        work_order_number=wo.work_order_number,
        pg_id=wo.pg_id,
        pg_name=pg_name,
        vendor_id=wo.vendor_id,
        vendor_name=v_name,
        vendor_phone=v_phone,
        vendor_category=v_cat,
        title=wo.title,
        description=wo.description,
        category=wo.category,
        priority=wo.priority,
        room_number=wo.room_number,
        related_complaint_id=wo.related_complaint_id,
        related_asset_id=wo.related_asset_id,
        estimated_cost=wo.estimated_cost,
        final_cost=wo.final_cost,
        status=wo.status,
        scheduled_date=wo.scheduled_date,
        completed_at=wo.completed_at,
        expense_id=wo.expense_id,
        invoice_number=wo.invoice_number,
        notes=wo.notes,
        created_at=wo.created_at,
        updated_at=wo.updated_at,
    )


def _enrich_amc(amc: AMCContract) -> AMCContractResponse:
    today = date.today()
    days_left = (amc.end_date - today).days if amc.end_date else None
    days_to_service = (amc.next_service_due - today).days if amc.next_service_due else None

    pg_name = amc.pg.name if amc.pg else None
    v_name = amc.vendor.name if amc.vendor else None
    v_phone = amc.vendor.phone if amc.vendor else None
    v_cat = amc.vendor.category if amc.vendor else None

    logs = [
        AMCServiceLogResponse(
            id=l.id,
            amc_id=l.amc_id,
            service_date=l.service_date,
            technician_name=l.technician_name,
            work_summary=l.work_summary,
            parts_replaced=l.parts_replaced,
            additional_charges=l.additional_charges,
            supervisor_signoff=l.supervisor_signoff,
            created_at=l.created_at,
        )
        for l in (amc.service_logs or [])
    ]
    logs.sort(key=lambda x: x.service_date, reverse=True)

    return AMCContractResponse(
        id=amc.id,
        contract_number=amc.contract_number,
        pg_id=amc.pg_id,
        pg_name=pg_name,
        vendor_id=amc.vendor_id,
        vendor_name=v_name,
        vendor_phone=v_phone,
        vendor_category=v_cat,
        title=amc.title,
        equipment_name=amc.equipment_name,
        service_scope=amc.service_scope,
        start_date=amc.start_date,
        end_date=amc.end_date,
        service_frequency=amc.service_frequency,
        annual_fee=amc.annual_fee,
        last_service_date=amc.last_service_date,
        next_service_due=amc.next_service_due,
        status=amc.status,
        renewal_parent_id=amc.renewal_parent_id,
        expense_id=amc.expense_id,
        days_until_expiry=days_left,
        days_until_next_service=days_to_service,
        service_logs=logs,
        notes=amc.notes,
        created_at=amc.created_at,
        updated_at=amc.updated_at,
    )


# ============================================================================
# STATS & DASHBOARD METRICS
# ============================================================================

@router.get("/stats", response_model=VendorDeskStatsResponse)
def get_vendor_stats(
    pg_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today = date.today()
    in_14_days = today + timedelta(days=14)

    v_q = db.query(Vendor)
    wo_q = db.query(WorkOrder)
    amc_q = db.query(AMCContract)
    exp_q = db.query(Expense).filter(Expense.category.ilike("%Maintenance%") | Expense.category.ilike("%Repair%"))

    if pg_id:
        v_q = v_q.filter(Vendor.pg_id == pg_id)
        wo_q = wo_q.filter(WorkOrder.pg_id == pg_id)
        amc_q = amc_q.filter(AMCContract.pg_id == pg_id)
        exp_q = exp_q.filter(Expense.pg_id == pg_id)

    vendors = v_q.all()
    work_orders = wo_q.all()
    amcs = amc_q.all()
    expenses = exp_q.all()

    tot_vendors = len(vendors)
    active_vendors = sum(1 for v in vendors if v.status == "Active")

    active_wo = sum(1 for w in work_orders if w.status in {"Draft", "Assigned / In Progress"})
    emerg_wo = sum(1 for w in work_orders if w.status in {"Draft", "Assigned / In Progress"} and "Emergency" in w.priority or "Critical" in w.priority)
    comp_wo = sum(1 for w in work_orders if w.status in {"Completed", "Invoiced & Paid"})

    active_amc = sum(1 for a in amcs if a.status in {"Active", "Expiring Soon"})
    amc_due_soon = sum(1 for a in amcs if a.status in {"Active", "Expiring Soon"} and a.next_service_due and a.next_service_due <= in_14_days)

    total_maint_cost = sum(e.amount for e in expenses)

    return VendorDeskStatsResponse(
        total_vendors=tot_vendors,
        active_vendors=active_vendors,
        active_work_orders=active_wo,
        emergency_work_orders=emerg_wo,
        completed_work_orders=comp_wo,
        active_amc_contracts=active_amc,
        amc_services_due_soon=amc_due_soon,
        total_maintenance_expenses=round(total_maint_cost, 2),
    )


# ============================================================================
# EXPORT CSV
# ============================================================================

@router.get("/export")
def export_vendor_data(
    export_type: str = Query("work_orders", description="'work_orders', 'amc', or 'vendors'"),
    pg_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    output = io.StringIO()
    writer = csv.writer(output)
    filename = f"{export_type}_{date.today().isoformat()}.csv"

    if export_type == "work_orders":
        query = db.query(WorkOrder).options(joinedload(WorkOrder.pg), joinedload(WorkOrder.vendor))
        if pg_id:
            query = query.filter(WorkOrder.pg_id == pg_id)
        if status and status != "All":
            query = query.filter(WorkOrder.status == status)

        writer.writerow([
            "Work Order Ref",
            "PG Property",
            "Title",
            "Category",
            "Priority",
            "Vendor Name",
            "Vendor Phone",
            "Room No",
            "Estimated Cost (INR)",
            "Final Cost (INR)",
            "Status",
            "Invoice No",
            "Scheduled Date",
            "Completed At",
            "Created At"
        ])
        for w in query.order_by(WorkOrder.created_at.desc()).all():
            writer.writerow([
                w.work_order_number,
                w.pg.name if w.pg else "N/A",
                w.title,
                w.category,
                w.priority,
                w.vendor.name if w.vendor else "Unassigned",
                w.vendor.phone if w.vendor else "N/A",
                w.room_number or "General",
                w.estimated_cost,
                w.final_cost,
                w.status,
                w.invoice_number or "N/A",
                str(w.scheduled_date or "N/A"),
                str(w.completed_at or "N/A"),
                str(w.created_at)
            ])

    elif export_type == "amc":
        query = db.query(AMCContract).options(joinedload(AMCContract.pg), joinedload(AMCContract.vendor))
        if pg_id:
            query = query.filter(AMCContract.pg_id == pg_id)
        if status and status != "All":
            query = query.filter(AMCContract.status == status)

        writer.writerow([
            "Contract Ref",
            "PG Property",
            "Title",
            "Equipment Name",
            "Vendor Name",
            "Vendor Phone",
            "Frequency",
            "Annual Fee (INR)",
            "Start Date",
            "End Date",
            "Last Service Date",
            "Next Service Due",
            "Status",
            "Created At"
        ])
        for a in query.order_by(AMCContract.created_at.desc()).all():
            writer.writerow([
                a.contract_number,
                a.pg.name if a.pg else "N/A",
                a.title,
                a.equipment_name,
                a.vendor.name if a.vendor else "N/A",
                a.vendor.phone if a.vendor else "N/A",
                a.service_frequency,
                a.annual_fee,
                str(a.start_date),
                str(a.end_date),
                str(a.last_service_date or "N/A"),
                str(a.next_service_due or "N/A"),
                a.status,
                str(a.created_at)
            ])

    else:  # vendors
        query = db.query(Vendor).options(joinedload(Vendor.pg))
        if pg_id:
            query = query.filter(Vendor.pg_id == pg_id)
        if status and status != "All":
            query = query.filter(Vendor.status == status)

        writer.writerow([
            "Vendor ID",
            "PG Property",
            "Vendor Name",
            "Category",
            "Contact Person",
            "Phone",
            "Email",
            "GSTIN",
            "Rating",
            "Status",
            "Created At"
        ])
        for v in query.order_by(Vendor.created_at.desc()).all():
            writer.writerow([
                v.id,
                v.pg.name if v.pg else "N/A",
                v.name,
                v.category,
                v.contact_person or "N/A",
                v.phone,
                v.email or "N/A",
                v.gstin or "N/A",
                v.rating,
                v.status,
                str(v.created_at)
            ])

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ============================================================================
# VENDOR DIRECTORY CRUD ENDPOINTS
# ============================================================================

@router.get("", response_model=List[VendorResponse])
def list_vendors(
    pg_id: Optional[int] = Query(None),
    category: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Vendor).options(joinedload(Vendor.pg))

    if pg_id:
        query = query.filter(Vendor.pg_id == pg_id)
    if category and category != "All":
        query = query.filter(Vendor.category == category)
    if status and status != "All":
        query = query.filter(Vendor.status == status)
    if search:
        s_term = f"%{search.strip()}%"
        query = query.filter(
            (Vendor.name.ilike(s_term))
            | (Vendor.phone.ilike(s_term))
            | (Vendor.contact_person.ilike(s_term))
            | (Vendor.gstin.ilike(s_term))
        )

    vendors = query.order_by(Vendor.created_at.desc()).all()
    return [_enrich_vendor(v, db) for v in vendors]


@router.post("", response_model=VendorResponse, status_code=status.HTTP_201_CREATED)
def create_vendor(
    v_in: VendorCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pg_obj = db.query(PG).filter(PG.id == v_in.pg_id).first()
    if not pg_obj:
        raise HTTPException(status_code=404, detail="PG property not found")

    now_utc = datetime.now(timezone.utc)
    new_v = Vendor(
        pg_id=v_in.pg_id,
        name=v_in.name.strip(),
        category=v_in.category.strip(),
        contact_person=v_in.contact_person.strip() if v_in.contact_person else None,
        phone=v_in.phone.strip(),
        email=v_in.email.strip() if v_in.email else None,
        address=v_in.address,
        gstin=v_in.gstin.strip() if v_in.gstin else None,
        bank_details=v_in.bank_details,
        rating=v_in.rating,
        status=v_in.status,
        notes=v_in.notes,
        created_at=now_utc,
        updated_at=now_utc,
    )

    db.add(new_v)
    db.commit()
    db.refresh(new_v)

    return _enrich_vendor(new_v, db)


@router.get("/{id}", response_model=VendorResponse)
def get_vendor(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    v = db.query(Vendor).options(joinedload(Vendor.pg)).filter(Vendor.id == id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Vendor not found")
    return _enrich_vendor(v, db)


@router.put("/{id}", response_model=VendorResponse)
def update_vendor(
    id: int,
    up_in: VendorUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    v = db.query(Vendor).options(joinedload(Vendor.pg)).filter(Vendor.id == id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Vendor not found")

    update_data = up_in.model_dump(exclude_unset=True)
    for key, val in update_data.items():
        if val is not None:
            setattr(v, key, val)

    v.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(v)
    return _enrich_vendor(v, db)


@router.delete("/{id}", status_code=status.HTTP_200_OK)
def delete_vendor(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    v = db.query(Vendor).filter(Vendor.id == id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Vendor not found")

    db.delete(v)
    db.commit()
    return {"message": f"Vendor '{v.name}' deleted successfully"}


# ============================================================================
# WORK ORDERS ENDPOINTS
# ============================================================================

@router.get("/work-orders/list", response_model=List[WorkOrderResponse])
def list_work_orders(
    pg_id: Optional[int] = Query(None),
    vendor_id: Optional[int] = Query(None),
    category: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(WorkOrder).options(joinedload(WorkOrder.pg), joinedload(WorkOrder.vendor))

    if pg_id:
        query = query.filter(WorkOrder.pg_id == pg_id)
    if vendor_id:
        query = query.filter(WorkOrder.vendor_id == vendor_id)
    if category and category != "All":
        query = query.filter(WorkOrder.category == category)
    if priority and priority != "All":
        query = query.filter(WorkOrder.priority == priority)
    if status and status != "All":
        query = query.filter(WorkOrder.status == status)

    if search:
        s_term = f"%{search.strip()}%"
        query = query.filter(
            (WorkOrder.work_order_number.ilike(s_term))
            | (WorkOrder.title.ilike(s_term))
            | (WorkOrder.room_number.ilike(s_term))
            | (WorkOrder.invoice_number.ilike(s_term))
        )

    orders = query.order_by(WorkOrder.created_at.desc()).all()
    return [_enrich_work_order(w) for w in orders]


@router.post("/work-orders", response_model=WorkOrderResponse, status_code=status.HTTP_201_CREATED)
def create_work_order(
    wo_in: WorkOrderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pg_obj = db.query(PG).filter(PG.id == wo_in.pg_id).first()
    if not pg_obj:
        raise HTTPException(status_code=404, detail="PG property not found")

    if wo_in.vendor_id:
        vendor_obj = db.query(Vendor).filter(Vendor.id == wo_in.vendor_id).first()
        if not vendor_obj:
            raise HTTPException(status_code=404, detail="Vendor not found")

    initial_status = "Assigned / In Progress" if wo_in.vendor_id else "Draft"
    now_utc = datetime.now(timezone.utc)

    new_wo = WorkOrder(
        work_order_number=generate_work_order_number(),
        pg_id=wo_in.pg_id,
        vendor_id=wo_in.vendor_id,
        title=wo_in.title.strip(),
        description=wo_in.description,
        category=wo_in.category.strip(),
        priority=wo_in.priority,
        room_number=wo_in.room_number.strip() if wo_in.room_number else None,
        related_complaint_id=wo_in.related_complaint_id,
        related_asset_id=wo_in.related_asset_id,
        estimated_cost=wo_in.estimated_cost,
        final_cost=wo_in.final_cost,
        status=initial_status,
        scheduled_date=wo_in.scheduled_date,
        notes=wo_in.notes,
        created_at=now_utc,
        updated_at=now_utc,
    )

    db.add(new_wo)
    db.commit()
    db.refresh(new_wo)

    return _enrich_work_order(new_wo)


@router.get("/work-orders/{id}", response_model=WorkOrderResponse)
def get_work_order(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wo = db.query(WorkOrder).options(joinedload(WorkOrder.pg), joinedload(WorkOrder.vendor)).filter(WorkOrder.id == id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    return _enrich_work_order(wo)


@router.put("/work-orders/{id}", response_model=WorkOrderResponse)
def update_work_order(
    id: int,
    up_in: WorkOrderUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wo = db.query(WorkOrder).options(joinedload(WorkOrder.pg), joinedload(WorkOrder.vendor)).filter(WorkOrder.id == id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    update_dict = up_in.model_dump(exclude_unset=True)
    for key, val in update_dict.items():
        if val is not None:
            setattr(wo, key, val)

    if up_in.status == "Completed" and not wo.completed_at:
        wo.completed_at = datetime.now(timezone.utc)

    wo.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(wo)
    return _enrich_work_order(wo)


@router.post("/work-orders/{id}/invoice-and-pay", response_model=WorkOrderResponse)
def invoice_and_pay_work_order(
    id: int,
    pay_in: WorkOrderInvoiceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wo = db.query(WorkOrder).options(joinedload(WorkOrder.pg), joinedload(WorkOrder.vendor)).filter(WorkOrder.id == id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    now_utc = datetime.now(timezone.utc)
    wo.final_cost = pay_in.final_cost
    wo.invoice_number = pay_in.invoice_number or f"INV-{wo.work_order_number}"
    wo.status = "Invoiced & Paid"
    if not wo.completed_at:
        wo.completed_at = now_utc

    # Auto-sync into financial Expense Ledger
    if pay_in.auto_create_expense and pay_in.final_cost > 0:
        vendor_tag = f" - {wo.vendor.name}" if wo.vendor else ""
        room_tag = f" (Room {wo.room_number})" if wo.room_number else ""
        desc = f"Work Order {wo.work_order_number}: {wo.title}{vendor_tag}{room_tag}. Invoice: {wo.invoice_number}"

        owner_id = wo.pg.owner_id if wo.pg else current_user.id
        new_exp = Expense(
            owner_id=owner_id,
            pg_id=wo.pg_id,
            title=f"Work Order {wo.work_order_number}: {wo.title}",
            category="Maintenance & Repairs",
            amount=pay_in.final_cost,
            expense_date=date.today(),
            billing_month=date.today().strftime("%Y-%m"),
            payment_mode=pay_in.payment_mode,
            reference_number=wo.invoice_number,
            notes=desc,
            created_at=now_utc,
        )
        db.add(new_exp)
        db.flush()
        wo.expense_id = new_exp.id

    wo.updated_at = now_utc
    db.commit()
    db.refresh(wo)

    return _enrich_work_order(wo)


@router.delete("/work-orders/{id}", status_code=status.HTTP_200_OK)
def delete_work_order(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    db.delete(wo)
    db.commit()
    return {"message": f"Work order {wo.work_order_number} deleted successfully"}


# ============================================================================
# AMC CONTRACTS & SERVICE LOGS ENDPOINTS
# ============================================================================

@router.get("/amc/list", response_model=List[AMCContractResponse])
def list_amc_contracts(
    pg_id: Optional[int] = Query(None),
    vendor_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(AMCContract).options(
        joinedload(AMCContract.pg),
        joinedload(AMCContract.vendor),
        joinedload(AMCContract.service_logs)
    )

    if pg_id:
        query = query.filter(AMCContract.pg_id == pg_id)
    if vendor_id:
        query = query.filter(AMCContract.vendor_id == vendor_id)
    if status and status != "All":
        query = query.filter(AMCContract.status == status)

    if search:
        s_term = f"%{search.strip()}%"
        query = query.filter(
            (AMCContract.contract_number.ilike(s_term))
            | (AMCContract.title.ilike(s_term))
            | (AMCContract.equipment_name.ilike(s_term))
        )

    contracts = query.order_by(AMCContract.created_at.desc()).all()
    return [_enrich_amc(c) for c in contracts]


@router.post("/amc", response_model=AMCContractResponse, status_code=status.HTTP_201_CREATED)
def create_amc_contract(
    amc_in: AMCContractCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pg_obj = db.query(PG).filter(PG.id == amc_in.pg_id).first()
    if not pg_obj:
        raise HTTPException(status_code=404, detail="PG property not found")

    vendor_obj = db.query(Vendor).filter(Vendor.id == amc_in.vendor_id).first()
    if not vendor_obj:
        raise HTTPException(status_code=404, detail="Vendor not found")

    now_utc = datetime.now(timezone.utc)
    next_due = amc_in.next_service_due or _calculate_next_service_date(amc_in.start_date, amc_in.service_frequency)

    new_amc = AMCContract(
        contract_number=generate_amc_number(),
        pg_id=amc_in.pg_id,
        vendor_id=amc_in.vendor_id,
        title=amc_in.title.strip(),
        equipment_name=amc_in.equipment_name.strip(),
        service_scope=amc_in.service_scope,
        start_date=amc_in.start_date,
        end_date=amc_in.end_date,
        service_frequency=amc_in.service_frequency,
        annual_fee=amc_in.annual_fee,
        last_service_date=None,
        next_service_due=next_due,
        status="Active",
        notes=amc_in.notes,
        created_at=now_utc,
        updated_at=now_utc,
    )

    if amc_in.record_initial_expense and amc_in.annual_fee > 0:
        owner_id = pg_obj.owner_id if pg_obj else current_user.id
        new_exp = Expense(
            owner_id=owner_id,
            pg_id=amc_in.pg_id,
            title=f"Annual AMC: {amc_in.title} ({amc_in.equipment_name})",
            category="Maintenance & Repairs",
            amount=amc_in.annual_fee,
            expense_date=date.today(),
            billing_month=date.today().strftime("%Y-%m"),
            payment_mode="Bank Transfer",
            reference_number=f"AMC-FEE-{new_amc.contract_number}",
            notes=f"Vendor: {vendor_obj.name}. Scope: {amc_in.service_scope or 'Annual maintenance contract'}",
            created_at=now_utc,
        )
        db.add(new_exp)
        db.flush()
        new_amc.expense_id = new_exp.id

    db.add(new_amc)
    db.commit()
    db.refresh(new_amc)

    return _enrich_amc(new_amc)


@router.get("/amc/{id}", response_model=AMCContractResponse)
def get_amc_contract(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    amc = db.query(AMCContract).options(
        joinedload(AMCContract.pg),
        joinedload(AMCContract.vendor),
        joinedload(AMCContract.service_logs)
    ).filter(AMCContract.id == id).first()
    if not amc:
        raise HTTPException(status_code=404, detail="AMC contract not found")
    return _enrich_amc(amc)


@router.put("/amc/{id}", response_model=AMCContractResponse)
def update_amc_contract(
    id: int,
    up_in: AMCContractUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    amc = db.query(AMCContract).options(
        joinedload(AMCContract.pg),
        joinedload(AMCContract.vendor),
        joinedload(AMCContract.service_logs)
    ).filter(AMCContract.id == id).first()
    if not amc:
        raise HTTPException(status_code=404, detail="AMC contract not found")

    update_dict = up_in.model_dump(exclude_unset=True)
    for key, val in update_dict.items():
        if val is not None:
            setattr(amc, key, val)

    amc.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(amc)
    return _enrich_amc(amc)


@router.post("/amc/{id}/service-logs", response_model=AMCServiceLogResponse, status_code=status.HTTP_201_CREATED)
def record_amc_service_log(
    id: int,
    log_in: AMCServiceLogCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    amc = db.query(AMCContract).filter(AMCContract.id == id).first()
    if not amc:
        raise HTTPException(status_code=404, detail="AMC contract not found")

    now_utc = datetime.now(timezone.utc)
    new_log = AMCServiceLog(
        amc_id=id,
        service_date=log_in.service_date,
        technician_name=log_in.technician_name.strip() if log_in.technician_name else None,
        work_summary=log_in.work_summary.strip(),
        parts_replaced=log_in.parts_replaced.strip() if log_in.parts_replaced else None,
        additional_charges=log_in.additional_charges,
        supervisor_signoff=log_in.supervisor_signoff.strip() if log_in.supervisor_signoff else current_user.username,
        created_at=now_utc,
    )

    amc.last_service_date = log_in.service_date
    if log_in.update_next_service_due_days:
        amc.next_service_due = log_in.service_date + timedelta(days=log_in.update_next_service_due_days)
    else:
        amc.next_service_due = _calculate_next_service_date(log_in.service_date, amc.service_frequency)

    amc.updated_at = now_utc

    db.add(new_log)
    db.commit()
    db.refresh(new_log)

    return AMCServiceLogResponse(
        id=new_log.id,
        amc_id=new_log.amc_id,
        service_date=new_log.service_date,
        technician_name=new_log.technician_name,
        work_summary=new_log.work_summary,
        parts_replaced=new_log.parts_replaced,
        additional_charges=new_log.additional_charges,
        supervisor_signoff=new_log.supervisor_signoff,
        created_at=new_log.created_at,
    )


@router.post("/amc/{id}/renew", response_model=AMCContractResponse, status_code=status.HTTP_201_CREATED)
def renew_amc_contract(
    id: int,
    renew_in: AMCContractRenewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    old_amc = db.query(AMCContract).filter(AMCContract.id == id).first()
    if not old_amc:
        raise HTTPException(status_code=404, detail="Original AMC contract not found")

    now_utc = datetime.now(timezone.utc)
    new_start = renew_in.new_start_date or (old_amc.end_date + timedelta(days=1))
    new_end = renew_in.new_end_date or (new_start + timedelta(days=365))
    new_fee = renew_in.annual_fee if renew_in.annual_fee is not None else old_amc.annual_fee
    freq = renew_in.service_frequency or old_amc.service_frequency

    new_amc = AMCContract(
        contract_number=generate_amc_number(),
        pg_id=old_amc.pg_id,
        vendor_id=old_amc.vendor_id,
        title=old_amc.title,
        equipment_name=old_amc.equipment_name,
        service_scope=old_amc.service_scope,
        start_date=new_start,
        end_date=new_end,
        service_frequency=freq,
        annual_fee=new_fee,
        last_service_date=None,
        next_service_due=_calculate_next_service_date(new_start, freq),
        status="Active",
        renewal_parent_id=old_amc.id,
        notes=renew_in.notes or f"Renewed extension of Contract #{old_amc.contract_number}",
        created_at=now_utc,
        updated_at=now_utc,
    )

    old_amc.status = "Renewed"
    old_amc.updated_at = now_utc

    db.add(new_amc)
    db.commit()
    db.refresh(new_amc)

    return _enrich_amc(new_amc)


@router.delete("/amc/{id}", status_code=status.HTTP_200_OK)
def delete_amc_contract(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    amc = db.query(AMCContract).filter(AMCContract.id == id).first()
    if not amc:
        raise HTTPException(status_code=404, detail="AMC contract not found")

    db.delete(amc)
    db.commit()
    return {"message": f"AMC Contract '{amc.contract_number}' deleted successfully"}
