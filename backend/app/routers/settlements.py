import hashlib
from datetime import date, datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.customer import Customer
from app.models.payment import Payment
from app.models.pg import PG
from app.models.settlement import Settlement
from app.models.user import User
from app.schemas.settlement import (
    NoDuesCertificateResponse,
    SettlementCandidateResponse,
    SettlementCreate,
    SettlementResponse,
    SettlementsStatsResponse,
    SettlementUpdate,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/settlements", tags=["Move-Out Clearance & Deposit Settlements"])


def generate_settlement_number(vacate_date: date, db: Session) -> str:
    """Generates unique serial reference: CLR-YYYYMM-XXXX."""
    month_clean = vacate_date.strftime("%Y%m")
    prefix = f"CLR-{month_clean}"
    count = db.query(Settlement).filter(Settlement.settlement_number.like(f"{prefix}%")).count()
    next_idx = count + 1
    while True:
        candidate = f"{prefix}-{next_idx:04d}"
        exists = db.query(Settlement).filter(Settlement.settlement_number == candidate).first()
        if not exists:
            return candidate
        next_idx += 1


def calculate_customer_pending_dues(customer: Customer, db: Session) -> float:
    """Calculates unpaid rent balance for customer."""
    current_month = datetime.now().strftime("%Y-%m")
    paid_current = (
        db.query(func.sum(Payment.amount_paid))
        .filter(Payment.customer_id == customer.id, Payment.billing_month == current_month)
        .scalar()
        or 0.0
    )
    balance = (customer.monthly_rent or 0.0) - paid_current
    return max(0.0, round(balance, 2))


def to_settlement_response(s: Settlement) -> SettlementResponse:
    total_deductions = round(
        (s.unpaid_rent_deduction or 0.0)
        + (s.utility_charges_deduction or 0.0)
        + (s.damage_repair_deduction or 0.0)
        + (s.cleaning_charges_deduction or 0.0)
        + (s.other_deductions or 0.0),
        2,
    )
    c = s.customer
    p = s.pg

    return SettlementResponse(
        id=s.id,
        user_id=s.user_id,
        pg_id=s.pg_id,
        pg_name=p.name if p else None,
        customer_id=s.customer_id,
        customer_name=c.name if c else "Unknown Resident",
        customer_phone=c.phone if c else "-",
        customer_email=c.email if c else None,
        room_no=c.room_no if c else None,
        bed_no=c.bed_no if c else None,
        joining_date=c.joining_date if c else None,
        settlement_number=s.settlement_number,
        status=s.status,
        notice_date=s.notice_date,
        vacate_date=s.vacate_date,
        keys_returned=s.keys_returned,
        room_inspection_passed=s.room_inspection_passed,
        inspection_notes=s.inspection_notes,
        inventory_checklist=s.inventory_checklist,
        security_deposit_held=round(s.security_deposit_held or 0.0, 2),
        unpaid_rent_deduction=round(s.unpaid_rent_deduction or 0.0, 2),
        utility_charges_deduction=round(s.utility_charges_deduction or 0.0, 2),
        damage_repair_deduction=round(s.damage_repair_deduction or 0.0, 2),
        cleaning_charges_deduction=round(s.cleaning_charges_deduction or 0.0, 2),
        other_deductions=round(s.other_deductions or 0.0, 2),
        total_deductions=total_deductions,
        deduction_reasons=s.deduction_reasons,
        net_refund_amount=round(s.net_refund_amount or 0.0, 2),
        refund_payment_mode=s.refund_payment_mode,
        refund_transaction_ref=s.refund_transaction_ref,
        refund_paid_date=s.refund_paid_date,
        tenant_bank_account=s.tenant_bank_account,
        tenant_forwarding_address=s.tenant_forwarding_address,
        cleared_by=s.cleared_by,
        created_at=s.created_at,
        updated_at=s.updated_at,
    )


@router.get("/stats", response_model=SettlementsStatsResponse)
def get_settlements_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns analytics and KPI metrics for move-out clearance and deposit refunds."""
    settlements = db.query(Settlement).filter(Settlement.user_id == current_user.id).all()

    total = len(settlements)
    pending = sum(1 for s in settlements if s.status in ("pending", "under_inspection"))
    approved = sum(1 for s in settlements if s.status == "approved")
    refunded = sum(1 for s in settlements if s.status == "refunded")
    forfeited = sum(1 for s in settlements if s.status == "forfeited")

    # Aggregate financial metrics
    total_refunded = sum(s.net_refund_amount for s in settlements if s.status == "refunded")
    total_deductions = sum(
        (s.unpaid_rent_deduction or 0.0)
        + (s.utility_charges_deduction or 0.0)
        + (s.damage_repair_deduction or 0.0)
        + (s.cleaning_charges_deduction or 0.0)
        + (s.other_deductions or 0.0)
        for s in settlements
        if s.status in ("approved", "refunded", "forfeited")
    )

    # Active customer deposits in system
    active_deposits = (
        db.query(func.sum(Customer.security_deposit))
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id, Customer.status == "active")
        .scalar()
        or 0.0
    )

    return SettlementsStatsResponse(
        total_settlements=total,
        pending_inspections=pending,
        approved_clearances=approved,
        completed_refunds=refunded,
        forfeited_settlements=forfeited,
        total_deposits_held_in_system=round(active_deposits, 2),
        total_refunded_amount=round(total_refunded, 2),
        total_deductions_retained=round(total_deductions, 2),
    )


@router.get("/candidate/{customer_id}", response_model=SettlementCandidateResponse)
def get_settlement_candidate(
    customer_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Evaluates a resident for move-out clearance. Pre-populates security deposit,
    computes outstanding rent dues, and suggests estimated refund calculation.
    """
    customer = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(Customer.id == customer_id, PG.owner_id == current_user.id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=404, detail="Resident not found or unauthorized.")

    pending_dues = calculate_customer_pending_dues(customer, db)
    deposit = float(customer.security_deposit or 0.0)
    suggested_refund = max(0.0, round(deposit - pending_dues, 2))

    # Check if existing settlement exists
    existing = (
        db.query(Settlement)
        .filter(Settlement.customer_id == customer_id, Settlement.user_id == current_user.id)
        .order_by(Settlement.id.desc())
        .first()
    )

    return SettlementCandidateResponse(
        customer_id=customer.id,
        customer_name=customer.name,
        customer_phone=customer.phone,
        customer_email=customer.email,
        pg_id=customer.pg_id,
        pg_name=customer.pg.name if customer.pg else None,
        room_no=customer.room_no,
        bed_no=customer.bed_no,
        joining_date=customer.joining_date,
        leaving_date=customer.leaving_date,
        customer_status=customer.status,
        monthly_rent=round(customer.monthly_rent or 0.0, 2),
        security_deposit_held=round(deposit, 2),
        calculated_pending_dues=pending_dues,
        suggested_net_refund=suggested_refund,
        has_existing_settlement=existing is not None,
        existing_settlement_id=existing.id if existing else None,
        existing_settlement_status=existing.status if existing else None,
    )


@router.get("", response_model=List[SettlementResponse])
def list_settlements(
    pg_id: Optional[int] = Query(None, description="Filter by PG property"),
    status: Optional[str] = Query(None, description="Filter by status (pending, approved, refunded, etc.)"),
    search: Optional[str] = Query(None, description="Search keyword across resident name, phone, room, or clearance ID"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lists all move-out settlement and deposit clearance records with filtering and search."""
    query = (
        db.query(Settlement)
        .join(Customer, Settlement.customer_id == Customer.id)
        .filter(Settlement.user_id == current_user.id)
    )

    if pg_id is not None:
        query = query.filter(Settlement.pg_id == pg_id)

    if status and status.strip():
        query = query.filter(Settlement.status == status.strip().lower())

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(Settlement.settlement_number).like(term),
                func.lower(Customer.name).like(term),
                func.lower(Customer.phone).like(term),
                func.lower(Customer.room_no).like(term),
                func.lower(Settlement.refund_transaction_ref).like(term),
            )
        )

    settlements = query.order_by(Settlement.id.desc()).offset(offset).limit(limit).all()
    return [to_settlement_response(s) for s in settlements]


@router.post("", response_model=SettlementResponse, status_code=status.HTTP_201_CREATED)
def create_settlement(
    payload: SettlementCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Creates a new move-out clearance and security deposit refund record.
    Calculates net refund, generates CLR-YYYYMM-XXXX reference, and optionally marks resident as vacated.
    """
    customer = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(Customer.id == payload.customer_id, PG.owner_id == current_user.id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=404, detail="Resident not found or unauthorized.")

    # Determine security deposit held
    deposit_held = (
        float(payload.security_deposit_held)
        if payload.security_deposit_held is not None
        else float(customer.security_deposit or 0.0)
    )

    # Compute deductions
    total_deductions = round(
        payload.unpaid_rent_deduction
        + payload.utility_charges_deduction
        + payload.damage_repair_deduction
        + payload.cleaning_charges_deduction
        + payload.other_deductions,
        2,
    )
    net_refund = max(0.0, round(deposit_held - total_deductions, 2))

    # Generate unique serial
    settlement_no = generate_settlement_number(payload.vacate_date, db)

    settlement = Settlement(
        user_id=current_user.id,
        pg_id=customer.pg_id,
        customer_id=customer.id,
        settlement_number=settlement_no,
        status=payload.status.lower(),
        notice_date=payload.notice_date,
        vacate_date=payload.vacate_date,
        keys_returned=payload.keys_returned,
        room_inspection_passed=payload.room_inspection_passed,
        inspection_notes=payload.inspection_notes,
        inventory_checklist=payload.inventory_checklist,
        security_deposit_held=deposit_held,
        unpaid_rent_deduction=payload.unpaid_rent_deduction,
        utility_charges_deduction=payload.utility_charges_deduction,
        damage_repair_deduction=payload.damage_repair_deduction,
        cleaning_charges_deduction=payload.cleaning_charges_deduction,
        other_deductions=payload.other_deductions,
        deduction_reasons=payload.deduction_reasons,
        net_refund_amount=net_refund,
        refund_payment_mode=payload.refund_payment_mode,
        refund_transaction_ref=payload.refund_transaction_ref,
        refund_paid_date=payload.refund_paid_date,
        tenant_bank_account=payload.tenant_bank_account,
        tenant_forwarding_address=payload.tenant_forwarding_address,
        cleared_by=payload.cleared_by or current_user.username,
    )

    db.add(settlement)

    # If requested or if status is approved/refunded, update customer status to vacated
    if payload.auto_vacate_customer and payload.status.lower() in ("approved", "refunded", "forfeited", "pending"):
        customer.status = "vacated"
        customer.leaving_date = payload.vacate_date

    db.commit()
    db.refresh(settlement)

    return to_settlement_response(settlement)


@router.get("/{settlement_id}", response_model=SettlementResponse)
def get_settlement(
    settlement_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieves a single settlement record by ID."""
    s = (
        db.query(Settlement)
        .filter(Settlement.id == settlement_id, Settlement.user_id == current_user.id)
        .first()
    )
    if not s:
        raise HTTPException(status_code=404, detail="Settlement record not found.")
    return to_settlement_response(s)


@router.put("/{settlement_id}", response_model=SettlementResponse)
def update_settlement(
    settlement_id: int,
    payload: SettlementUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Updates inspection results, deductions, payout information, and status of a settlement."""
    s = (
        db.query(Settlement)
        .filter(Settlement.id == settlement_id, Settlement.user_id == current_user.id)
        .first()
    )
    if not s:
        raise HTTPException(status_code=404, detail="Settlement record not found.")

    if payload.vacate_date is not None:
        s.vacate_date = payload.vacate_date
    if payload.notice_date is not None:
        s.notice_date = payload.notice_date
    if payload.keys_returned is not None:
        s.keys_returned = payload.keys_returned
    if payload.room_inspection_passed is not None:
        s.room_inspection_passed = payload.room_inspection_passed
    if payload.inspection_notes is not None:
        s.inspection_notes = payload.inspection_notes
    if payload.inventory_checklist is not None:
        s.inventory_checklist = payload.inventory_checklist

    # Deductions updates
    if payload.unpaid_rent_deduction is not None:
        s.unpaid_rent_deduction = payload.unpaid_rent_deduction
    if payload.utility_charges_deduction is not None:
        s.utility_charges_deduction = payload.utility_charges_deduction
    if payload.damage_repair_deduction is not None:
        s.damage_repair_deduction = payload.damage_repair_deduction
    if payload.cleaning_charges_deduction is not None:
        s.cleaning_charges_deduction = payload.cleaning_charges_deduction
    if payload.other_deductions is not None:
        s.other_deductions = payload.other_deductions
    if payload.deduction_reasons is not None:
        s.deduction_reasons = payload.deduction_reasons

    # Recalculate net refund
    total_deductions = round(
        (s.unpaid_rent_deduction or 0.0)
        + (s.utility_charges_deduction or 0.0)
        + (s.damage_repair_deduction or 0.0)
        + (s.cleaning_charges_deduction or 0.0)
        + (s.other_deductions or 0.0),
        2,
    )
    s.net_refund_amount = max(0.0, round((s.security_deposit_held or 0.0) - total_deductions, 2))

    # Payout details updates
    if payload.status is not None:
        s.status = payload.status.lower()
    if payload.refund_payment_mode is not None:
        s.refund_payment_mode = payload.refund_payment_mode
    if payload.refund_transaction_ref is not None:
        s.refund_transaction_ref = payload.refund_transaction_ref
    if payload.refund_paid_date is not None:
        s.refund_paid_date = payload.refund_paid_date
    if payload.tenant_bank_account is not None:
        s.tenant_bank_account = payload.tenant_bank_account
    if payload.tenant_forwarding_address is not None:
        s.tenant_forwarding_address = payload.tenant_forwarding_address
    if payload.cleared_by is not None:
        s.cleared_by = payload.cleared_by

    # When marked refunded or approved, ensure resident status is vacated
    if s.status in ("approved", "refunded") and s.customer:
        s.customer.status = "vacated"
        s.customer.leaving_date = s.vacate_date

    db.commit()
    db.refresh(s)

    return to_settlement_response(s)


@router.get("/{settlement_id}/certificate", response_model=NoDuesCertificateResponse)
def get_no_dues_certificate(
    settlement_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Generates a formal, printable No-Dues Clearance Certificate & Deposit Refund Settlement Statement
    with landlord branding, resident details, room inventory audit, and digital verification seal.
    """
    s = (
        db.query(Settlement)
        .filter(Settlement.id == settlement_id, Settlement.user_id == current_user.id)
        .first()
    )
    if not s:
        raise HTTPException(status_code=404, detail="Settlement record not found.")

    c = s.customer
    p = s.pg

    join_str = c.joining_date.strftime("%d %b %Y") if (c and c.joining_date) else "N/A"
    vacate_str = s.vacate_date.strftime("%d %b %Y")
    stay_duration = f"{join_str} to {vacate_str}"

    total_deductions = round(
        (s.unpaid_rent_deduction or 0.0)
        + (s.utility_charges_deduction or 0.0)
        + (s.damage_repair_deduction or 0.0)
        + (s.cleaning_charges_deduction or 0.0)
        + (s.other_deductions or 0.0),
        2,
    )

    # Cryptographic SHA256 verification hash
    hash_payload = f"{s.settlement_number}:{c.id if c else 0}:{s.net_refund_amount}:{s.vacate_date}"
    verification_hash = hashlib.sha256(hash_payload.encode()).hexdigest()[:16].upper()

    return NoDuesCertificateResponse(
        settlement_number=s.settlement_number,
        issue_date=s.vacate_date,
        property_name=p.name if p else "PG Residency",
        property_address=p.address if p else "-",
        property_contact=p.contact_number if p else "-",
        landlord_name=current_user.username,
        resident_name=c.name if c else "Resident",
        resident_phone=c.phone if c else "-",
        resident_email=c.email if c else None,
        room_no=c.room_no if c else None,
        bed_no=c.bed_no if c else None,
        stay_duration=stay_duration,
        joining_date=c.joining_date if c else None,
        vacate_date=s.vacate_date,
        keys_returned=s.keys_returned,
        room_inspection_passed=s.room_inspection_passed,
        inspection_remarks=s.inspection_notes or "Room and fixtures verified in acceptable order.",
        security_deposit=round(s.security_deposit_held or 0.0, 2),
        unpaid_rent_deduction=round(s.unpaid_rent_deduction or 0.0, 2),
        damages_deduction=round(s.damage_repair_deduction or 0.0, 2),
        cleaning_deduction=round(s.cleaning_charges_deduction or 0.0, 2),
        utility_deduction=round(s.utility_charges_deduction or 0.0, 2),
        other_deduction=round(s.other_deductions or 0.0, 2),
        total_deductions=total_deductions,
        net_refund_amount=round(s.net_refund_amount or 0.0, 2),
        refund_status=s.status.upper(),
        payout_mode=s.refund_payment_mode or "Pending Processing",
        transaction_ref=s.refund_transaction_ref or "N/A",
        payout_date=s.refund_paid_date,
        cleared_by=s.cleared_by or current_user.username,
        certificate_verification_hash=verification_hash,
    )


@router.delete("/{settlement_id}")
def delete_settlement(
    settlement_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deletes a settlement record."""
    s = (
        db.query(Settlement)
        .filter(Settlement.id == settlement_id, Settlement.user_id == current_user.id)
        .first()
    )
    if not s:
        raise HTTPException(status_code=404, detail="Settlement record not found.")

    db.delete(s)
    db.commit()
    return {"message": f"Settlement {s.settlement_number} deleted successfully."}
