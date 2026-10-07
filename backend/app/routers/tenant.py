import hashlib
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional
from urllib.parse import quote
from pydantic import BaseModel

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.models.complaint import Complaint
from app.models.customer import Customer
from app.models.notice import Notice
from app.models.payment import Payment
from app.models.pg import PG
from app.models.settlement import Settlement
from app.models.mess import MessMenu, MealAttendance, MealLeave
from app.models.visitor import VisitorPass, generate_pass_code
from app.models.utility import ElectricityMeterReading, UtilityBillSplit
from app.models.staff import HousekeepingRequest, StaffMember
from app.models.asset import PGAsset
from app.models.parcel import PGParcel
from app.models.onboarding import TenantOnboarding
from app.models.gate_pass import ResidentGatePass
from app.models.agreement import RentalAgreement, TenantDocument, compute_digital_seal
from app.schemas.asset import AssetResponse, TenantAssetReport
from app.schemas.parcel import ParcelResponse
from app.schemas.onboarding import OnboardingResponse, OnboardingUpdate, PoliceFormResponse
from app.schemas.gate_pass import TenantGatePassCreate, GatePassResponse
from app.schemas.agreement import (
    AgreementResponse,
    AgreementSignRequest,
    PrintableAgreementResponse,
    TenantDocumentCreate,
    TenantDocumentResponse,
)
from app.routers.assets import serialize_asset
from app.routers.parcels import serialize_parcel
from app.routers.onboarding import serialize_onboarding
from app.routers.gate_passes import _enrich_gate_pass
from app.routers.agreements import _enrich_agreement
from app.schemas.utility import TenantUtilityOverviewResponse, UtilityBillSplitResponse
from app.schemas.staff import (
    HousekeepingRequestCreate,
    HousekeepingRequestReview,
    HousekeepingRequestResponse,
)
from app.routers.utilities import serialize_split
from app.routers.staff import serialize_request
from app.schemas.settlement import (
    TenantNoticeToVacateRequest,
    SettlementResponse,
    NoDuesCertificateResponse,
)
from app.schemas.mess import (
    TenantMealOptOutRequest,
    TenantMealStatusResponse,
    MealLeaveCreate,
    MealLeaveResponse,
    WeeklyMenuResponse,
    DayMenu,
    MessMenuResponse,
)
from app.routers.mess import to_menu_response, to_leave_response, DAYS_OF_WEEK, MEAL_TYPES
from app.schemas.visitor import VisitorPassCreate, VisitorPassResponse
from app.routers.visitors import serialize_visitor
from app.schemas.tenant import (
    TenantChangePinRequest,
    TenantComplaintCreate,
    TenantComplaintItem,
    TenantDuesResponse,
    TenantLoginRequest,
    TenantPaymentItem,
    TenantProfileResponse,
    TenantReceiptResponse,
    TenantTokenResponse,
)
from app.utils.deps import get_current_tenant
from app.utils.security import create_access_token

router = APIRouter(prefix="/tenant", tags=["Tenant Self-Service Portal"])


@router.post("/login", response_model=TenantTokenResponse)
def tenant_login(login_data: TenantLoginRequest, db: Session = Depends(get_db)):
    """
    Authenticate tenant via registered mobile number and PIN.
    Default PIN is the last 4 digits of their phone number.
    """
    clean_phone = "".join(filter(str.isdigit, login_data.phone.strip()))
    if not clean_phone:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid registered phone number.",
        )

    # Match last 10 digits or exact phone
    search_term = clean_phone[-10:] if len(clean_phone) >= 10 else clean_phone
    customer = (
        db.query(Customer)
        .filter(Customer.phone.endswith(search_term), Customer.status.in_(["active", "vacated"]))
        .first()
    )

    if not customer:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No registered resident found with this phone number. Please contact your PG manager.",
        )

    # Determine expected PIN
    expected_pin = customer.portal_pin
    if not expected_pin:
        # Default to last 4 digits of phone
        phone_digits = "".join(filter(str.isdigit, customer.phone))
        expected_pin = phone_digits[-4:] if len(phone_digits) >= 4 else "1234"

    # If pin is provided, verify it
    if login_data.pin is not None and login_data.pin.strip():
        if login_data.pin.strip() != expected_pin:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid PIN. (Default PIN is the last 4 digits of your phone number)",
            )

    token_payload = {
        "sub": str(customer.id),
        "role": "tenant",
        "phone": customer.phone,
        "name": customer.name,
        "pg_id": customer.pg_id,
    }
    access_token = create_access_token(data=token_payload)
    expires_in_seconds = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60

    pg = customer.pg
    return TenantTokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in_seconds,
        tenant={
            "id": customer.id,
            "name": customer.name,
            "phone": customer.phone,
            "room_no": customer.room_no,
            "bed_no": customer.bed_no,
            "pg_name": pg.name if pg else "PG Accommodation",
        },
    )


@router.get("/me", response_model=TenantProfileResponse)
def get_tenant_profile(current_tenant: Customer = Depends(get_current_tenant)):
    """
    Retrieve profile details, room allocation, and PG contact info for the logged-in resident.
    """
    pg = current_tenant.pg
    return TenantProfileResponse(
        id=current_tenant.id,
        name=current_tenant.name,
        phone=current_tenant.phone,
        email=current_tenant.email,
        room_no=current_tenant.room_no,
        bed_no=current_tenant.bed_no,
        joining_date=current_tenant.joining_date,
        monthly_rent=current_tenant.monthly_rent,
        security_deposit=current_tenant.security_deposit,
        status=current_tenant.status,
        pg_id=current_tenant.pg_id,
        pg_name=pg.name if pg else "PG Accommodation",
        pg_city=pg.city if pg else None,
        pg_address=pg.address if pg else None,
        pg_contact=pg.contact_number if pg else None,
    )


@router.get("/dues", response_model=TenantDuesResponse)
def get_tenant_dues(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Calculate and retrieve current billing month rent dues and dynamic UPI payment details.
    """
    billing_month = date.today().strftime("%Y-%m")
    paid_payments = (
        db.query(Payment)
        .filter(
            Payment.customer_id == current_tenant.id,
            Payment.billing_month == billing_month,
            Payment.status == "paid",
        )
        .all()
    )
    amount_paid = sum(p.amount_paid for p in paid_payments)
    balance_due = max(0.0, current_tenant.monthly_rent - amount_paid)

    if balance_due == 0.0:
        pay_status = "paid"
    elif amount_paid > 0.0:
        pay_status = "partial"
    else:
        pay_status = "unpaid"

    pg_name = current_tenant.pg.name if current_tenant.pg else "PG Manager"
    clean_pg_name = "".join(filter(str.isalnum, pg_name.lower()))
    upi_id = f"{clean_pg_name}.rent@upi"
    upi_uri = (
        f"upi://pay?pa={upi_id}"
        f"&pn={quote(pg_name)}"
        f"&am={balance_due}"
        f"&cu=INR"
        f"&tn={quote(f'Rent {billing_month} - {current_tenant.name}')}"
    )
    qr_data_url = f"https://api.qrserver.com/v1/create-qr-code/?size=250x250&margin=4&data={quote(upi_uri)}"

    return TenantDuesResponse(
        billing_month=billing_month,
        monthly_rent=current_tenant.monthly_rent,
        amount_paid=amount_paid,
        balance_due=balance_due,
        status=pay_status,
        upi_id=upi_id,
        upi_name=pg_name,
        upi_qr_data_url=qr_data_url,
    )


@router.get("/payments", response_model=List[TenantPaymentItem])
def list_tenant_payments(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    List all rent payment transactions and receipts for the logged-in resident.
    """
    payments = (
        db.query(Payment)
        .filter(Payment.customer_id == current_tenant.id)
        .order_by(Payment.payment_date.desc(), Payment.id.desc())
        .all()
    )
    return [
        TenantPaymentItem(
            id=p.id,
            receipt_number=p.receipt_number,
            amount_paid=p.amount_paid,
            payment_date=p.payment_date,
            payment_mode=p.payment_mode,
            payment_status=p.status,
            notes=p.notes,
        )
        for p in payments
    ]


@router.get("/payments/{payment_id}/receipt", response_model=TenantReceiptResponse)
def get_tenant_receipt(
    payment_id: int,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Retrieve full printable receipt for a specific payment made by this resident.
    """
    payment = (
        db.query(Payment)
        .filter(Payment.id == payment_id, Payment.customer_id == current_tenant.id)
        .first()
    )
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Receipt not found or unauthorized.",
        )

    pg = current_tenant.pg
    return TenantReceiptResponse(
        receipt_number=payment.receipt_number,
        payment_date=payment.payment_date,
        billing_month=payment.billing_month,
        amount_paid=payment.amount_paid,
        total_due=payment.total_due,
        balance_due=payment.balance_due,
        payment_mode=payment.payment_mode,
        transaction_reference=payment.transaction_reference,
        status=payment.status,
        notes=payment.notes,
        customer={
            "id": current_tenant.id,
            "name": current_tenant.name,
            "phone": current_tenant.phone,
            "email": current_tenant.email,
            "room_no": current_tenant.room_no,
            "bed_no": current_tenant.bed_no,
        },
        property={
            "id": pg.id if pg else 0,
            "name": pg.name if pg else "PG Accommodation",
            "city": pg.city if pg else None,
            "address": pg.address if pg else None,
            "contact_number": pg.contact_number if pg else None,
        },
    )


@router.get("/notices")
def list_tenant_notices(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Retrieve notice board circulars published for this resident's property or global announcements.
    """
    notices = (
        db.query(Notice)
        .filter((Notice.pg_id == current_tenant.pg_id) | (Notice.pg_id.is_(None)))
        .order_by(Notice.is_pinned.desc(), Notice.created_at.desc())
        .all()
    )
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "category": n.category,
            "priority": n.priority,
            "is_pinned": n.is_pinned,
            "pg_name": n.pg.name if n.pg else "All Properties",
            "created_at": n.created_at.isoformat(),
        }
        for n in notices
    ]


@router.get("/complaints", response_model=List[TenantComplaintItem])
def list_tenant_complaints(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Retrieve maintenance tickets raised by this resident or logged for their assigned room.
    """
    complaints = (
        db.query(Complaint)
        .filter(
            (Complaint.customer_id == current_tenant.id)
            | (
                (Complaint.pg_id == current_tenant.pg_id)
                & (Complaint.room_no == current_tenant.room_no)
            )
        )
        .order_by(Complaint.created_at.desc())
        .all()
    )
    return complaints


@router.post("/complaints", response_model=TenantComplaintItem, status_code=status.HTTP_201_CREATED)
def lodge_tenant_complaint(
    payload: TenantComplaintCreate,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Allows a tenant to lodge a maintenance request or report an issue in their room.
    """
    complaint = Complaint(
        pg_id=current_tenant.pg_id,
        customer_id=current_tenant.id,
        room_no=current_tenant.room_no,
        category=payload.category,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        priority=payload.priority,
        status="Open",
        created_at=datetime.utcnow(),
    )
    db.add(complaint)
    db.commit()
    db.refresh(complaint)

    return complaint


@router.put("/change-pin")
def change_tenant_pin(
    payload: TenantChangePinRequest,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Update resident's 4-digit portal access PIN.
    """
    expected_pin = current_tenant.portal_pin
    if not expected_pin:
        phone_digits = "".join(filter(str.isdigit, current_tenant.phone))
        expected_pin = phone_digits[-4:] if len(phone_digits) >= 4 else "1234"

    if payload.old_pin.strip() != expected_pin:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current PIN is incorrect.",
        )

    new_pin = payload.new_pin.strip()
    if len(new_pin) < 4:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New PIN must be at least 4 digits.",
        )

    current_tenant.portal_pin = new_pin
    db.commit()

    return {"message": "Portal PIN updated successfully."}


@router.post("/notice-to-vacate", status_code=status.HTTP_201_CREATED)
def submit_notice_to_vacate(
    payload: TenantNoticeToVacateRequest,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Allows an authenticated resident to submit an official notice to vacate,
    register planned check-out date, and provide refund UPI/Bank details.
    """
    # Check if there is already an active pending settlement
    existing = (
        db.query(Settlement)
        .filter(
            Settlement.customer_id == current_tenant.id,
            Settlement.status.in_(["pending", "under_inspection", "approved"]),
        )
        .first()
    )
    if existing:
        return {
            "message": "Notice to vacate is already on file.",
            "settlement_id": existing.id,
            "settlement_number": existing.settlement_number,
            "status": existing.status,
            "vacate_date": str(existing.vacate_date),
        }

    # Generate settlement number
    month_clean = payload.planned_vacate_date.strftime("%Y%m")
    prefix = f"CLR-{month_clean}"
    count = db.query(Settlement).filter(Settlement.settlement_number.like(f"{prefix}%")).count()
    settlement_no = f"{prefix}-{count + 1:04d}"

    deposit_held = float(current_tenant.security_deposit or 0.0)

    settlement = Settlement(
        user_id=current_tenant.pg.owner_id if current_tenant.pg else 1,
        pg_id=current_tenant.pg_id,
        customer_id=current_tenant.id,
        settlement_number=settlement_no,
        status="pending",
        notice_date=date.today(),
        vacate_date=payload.planned_vacate_date,
        keys_returned=False,
        room_inspection_passed=False,
        inspection_notes=f"Tenant Notice: {payload.reason}" if payload.reason else "Pending landlord room inspection",
        security_deposit_held=deposit_held,
        net_refund_amount=deposit_held,
        tenant_bank_account=payload.refund_upi_or_bank,
        tenant_forwarding_address=payload.forwarding_address,
    )
    db.add(settlement)
    db.commit()
    db.refresh(settlement)

    return {
        "message": "Notice to vacate submitted successfully. The manager will schedule your room inspection.",
        "settlement_id": settlement.id,
        "settlement_number": settlement.settlement_number,
        "status": settlement.status,
        "vacate_date": str(settlement.vacate_date),
    }


@router.get("/settlement")
def get_tenant_settlement_status(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Returns the resident's move-out clearance status, inspection results,
    deductions breakdown, and refund payout details.
    """
    settlement = (
        db.query(Settlement)
        .filter(Settlement.customer_id == current_tenant.id)
        .order_by(Settlement.id.desc())
        .first()
    )
    if not settlement:
        return {
            "has_settlement": False,
            "security_deposit_held": float(current_tenant.security_deposit or 0.0),
        }

    total_deductions = round(
        (settlement.unpaid_rent_deduction or 0.0)
        + (settlement.utility_charges_deduction or 0.0)
        + (settlement.damage_repair_deduction or 0.0)
        + (settlement.cleaning_charges_deduction or 0.0)
        + (settlement.other_deductions or 0.0),
        2,
    )

    return {
        "has_settlement": True,
        "settlement_id": settlement.id,
        "settlement_number": settlement.settlement_number,
        "status": settlement.status,
        "notice_date": str(settlement.notice_date) if settlement.notice_date else None,
        "vacate_date": str(settlement.vacate_date),
        "keys_returned": settlement.keys_returned,
        "room_inspection_passed": settlement.room_inspection_passed,
        "inspection_notes": settlement.inspection_notes,
        "security_deposit_held": round(settlement.security_deposit_held or 0.0, 2),
        "unpaid_rent_deduction": round(settlement.unpaid_rent_deduction or 0.0, 2),
        "damage_repair_deduction": round(settlement.damage_repair_deduction or 0.0, 2),
        "cleaning_charges_deduction": round(settlement.cleaning_charges_deduction or 0.0, 2),
        "utility_charges_deduction": round(settlement.utility_charges_deduction or 0.0, 2),
        "other_deductions": round(settlement.other_deductions or 0.0, 2),
        "total_deductions": total_deductions,
        "deduction_reasons": settlement.deduction_reasons,
        "net_refund_amount": round(settlement.net_refund_amount or 0.0, 2),
        "refund_payment_mode": settlement.refund_payment_mode,
        "refund_transaction_ref": settlement.refund_transaction_ref,
        "refund_paid_date": str(settlement.refund_paid_date) if settlement.refund_paid_date else None,
        "tenant_bank_account": settlement.tenant_bank_account,
        "cleared_by": settlement.cleared_by,
    }


@router.get("/settlement/certificate", response_model=NoDuesCertificateResponse)
def get_tenant_no_dues_certificate(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Returns the resident's authentic No-Dues Clearance Certificate with digital seal.
    """
    s = (
        db.query(Settlement)
        .filter(Settlement.customer_id == current_tenant.id)
        .order_by(Settlement.id.desc())
        .first()
    )
    if not s:
        raise HTTPException(status_code=404, detail="No settlement record found for resident.")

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

    hash_payload = f"{s.settlement_number}:{c.id if c else 0}:{s.net_refund_amount}:{s.vacate_date}"
    verification_hash = hashlib.sha256(hash_payload.encode()).hexdigest()[:16].upper()

    return NoDuesCertificateResponse(
        settlement_number=s.settlement_number,
        issue_date=s.vacate_date,
        property_name=p.name if p else "PG Residency",
        property_address=p.address if p else "-",
        property_contact=p.contact_number if p else "-",
        landlord_name=p.owner.username if (p and p.owner) else "Management",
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
        cleared_by=s.cleared_by or "Management",
        certificate_verification_hash=verification_hash,
    )


# ============================================================================
# RESIDENT MESS, MEAL ATTENDANCE & LEAVES
# ============================================================================

@router.get("/mess/menu", response_model=WeeklyMenuResponse)
def get_tenant_mess_menu(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Returns weekly mess food menu for the resident's PG property.
    """
    pg_id = current_tenant.pg_id
    pg = current_tenant.pg
    menus = db.query(MessMenu).filter(MessMenu.pg_id == pg_id).all()
    indexed_menus = {(m.day_of_week.capitalize(), m.meal_type.capitalize()): to_menu_response(m) for m in menus}

    schedule = []
    for day in DAYS_OF_WEEK:
        day_meals = {}
        for m_type in MEAL_TYPES:
            day_meals[m_type] = indexed_menus.get((day, m_type), None)
        schedule.append(DayMenu(day=day, meals=day_meals))

    return WeeklyMenuResponse(
        pg_id=pg_id,
        pg_name=pg.name if pg else "My Property",
        schedule=schedule,
    )


@router.get("/mess/status", response_model=TenantMealStatusResponse)
def get_tenant_meal_status(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Returns today's meal menu, current attendance/opt-out status for each meal,
    and active leave request if any.
    """
    today = date.today()
    day_name = today.strftime("%A")
    pg_id = current_tenant.pg_id

    # Today's menu items
    menus = db.query(MessMenu).filter(MessMenu.pg_id == pg_id, MessMenu.day_of_week == day_name).all()
    today_menu_map = {m.meal_type.capitalize(): to_menu_response(m) for m in menus}
    # Ensure all meal types exist in dict
    for m_type in MEAL_TYPES:
        if m_type not in today_menu_map:
            today_menu_map[m_type] = None

    # Today's recorded attendance for tenant
    attendances = db.query(MealAttendance).filter(
        MealAttendance.customer_id == current_tenant.id,
        MealAttendance.date == today,
    ).all()
    today_att_map = {a.meal_type.capitalize(): a.status for a in attendances}
    for m_type in MEAL_TYPES:
        if m_type not in today_att_map:
            today_att_map[m_type] = "Attended"  # Default is attending

    # Check active leave
    active_leave = (
        db.query(MealLeave)
        .filter(
            MealLeave.customer_id == current_tenant.id,
            MealLeave.start_date <= today,
            MealLeave.end_date >= today,
            MealLeave.status.in_(["Approved", "Pending"]),
        )
        .first()
    )

    # Monthly rebate credited
    month_start = date(today.year, today.month, 1)
    rebate_sum = (
        db.query(func.sum(MealLeave.total_rebate_amount))
        .filter(
            MealLeave.customer_id == current_tenant.id,
            MealLeave.status == "Approved",
            MealLeave.is_rebate_credited == True,
            MealLeave.start_date >= month_start,
        )
        .scalar()
        or 0.0
    )

    return TenantMealStatusResponse(
        today_date=today,
        today_day=day_name,
        day_of_week=day_name,
        today_menu=today_menu_map,
        today_attendance=today_att_map,
        active_leave=to_leave_response(active_leave) if active_leave else None,
        rebate_credited_this_month=round(rebate_sum, 2),
        meals_today=[{"meal_type": k, "item": v.title if v else None} for k, v in today_menu_map.items()],
    )


@router.post("/mess/opt-out")
def toggle_meal_opt_out(
    payload: TenantMealOptOutRequest,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident self-service to skip or attend a specific meal (e.g. skip tonight's dinner).
    """
    meal_type = payload.meal_type.strip().capitalize()
    status_val = payload.status.strip().capitalize()
    if status_val not in ("Attended", "Skipped"):
        status_val = "Skipped"

    existing = (
        db.query(MealAttendance)
        .filter(
            MealAttendance.customer_id == current_tenant.id,
            MealAttendance.date == payload.date,
            MealAttendance.meal_type == meal_type,
        )
        .first()
    )

    if existing:
        existing.status = status_val
        existing.marked_by = "Resident Self-Service"
        existing.notes = payload.notes
    else:
        rec = MealAttendance(
            user_id=current_tenant.pg.owner_id if current_tenant.pg else 1,
            pg_id=current_tenant.pg_id,
            customer_id=current_tenant.id,
            date=payload.date,
            meal_type=meal_type,
            status=status_val,
            marked_by="Resident Self-Service",
            notes=payload.notes,
        )
        db.add(rec)

    db.commit()
    return {
        "message": f"Successfully updated {meal_type} on {payload.date} to {status_val}.",
        "meal_type": meal_type,
        "status": status_val,
        "date": str(payload.date),
    }


@router.post("/mess/leave", response_model=MealLeaveResponse, status_code=status.HTTP_201_CREATED)
def submit_meal_leave_request(
    payload: MealLeaveCreate,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident submits planned meal leave for upcoming dates (e.g. weekend vacation or festival).
    """
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date cannot be earlier than start date.")

    total_days = (payload.end_date - payload.start_date).days + 1
    rebate_eligible = total_days >= 3
    rebate_rate = 100.0
    total_rebate = round(total_days * rebate_rate, 2) if rebate_eligible else 0.0

    leave = MealLeave(
        user_id=current_tenant.pg.owner_id if current_tenant.pg else 1,
        pg_id=current_tenant.pg_id,
        customer_id=current_tenant.id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        meals_affected=payload.meals_affected,
        total_days=total_days,
        reason=payload.reason,
        status="Pending",
        rebate_eligible=rebate_eligible,
        rebate_amount_per_day=rebate_rate,
        total_rebate_amount=total_rebate,
        admin_notes="Submitted via Resident Portal",
    )
    db.add(leave)
    db.commit()
    db.refresh(leave)
    return to_leave_response(leave)


# ============================================================================
# 8. VISITOR & GUEST PASS RESIDENT WORKFLOW
# ============================================================================

@router.get("/visitors", response_model=List[VisitorPassResponse])
def get_tenant_visitor_passes(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Retrieve all visitor passes and overnight guest requests for the current resident."""
    records = (
        db.query(VisitorPass)
        .filter(VisitorPass.customer_id == current_tenant.id)
        .order_by(VisitorPass.created_at.desc())
        .all()
    )
    return [serialize_visitor(r) for r in records]


@router.post("/visitors/request", response_model=VisitorPassResponse, status_code=status.HTTP_201_CREATED)
def request_visitor_pass(
    payload: VisitorPassCreate,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Resident submits request for day visitor entry or overnight guest stay."""
    if payload.expected_departure < payload.expected_arrival:
        raise HTTPException(status_code=400, detail="Expected departure cannot be before expected arrival.")

    total_nights = 0
    total_charges = 0.0
    if payload.visit_type == "Overnight Stay":
        days_diff = (payload.expected_departure.date() - payload.expected_arrival.date()).days
        total_nights = max(days_diff, 1)
        rate = 500.0  # Standard PG overnight guest charge: Rs. 500/night
        total_charges = total_nights * rate
        pass_status = "Pending"  # Overnight stays require admin approval
    else:
        rate = 0.0
        pass_status = "Approved"  # Day visits are auto-approved for gate entry

    pass_code = generate_pass_code()
    while db.query(VisitorPass).filter(VisitorPass.pass_code == pass_code).first():
        pass_code = generate_pass_code()

    new_pass = VisitorPass(
        pg_id=current_tenant.pg_id,
        customer_id=current_tenant.id,
        pass_code=pass_code,
        visitor_name=payload.visitor_name,
        visitor_phone=payload.visitor_phone,
        relationship=payload.relationship,
        visit_type=payload.visit_type,
        id_proof_type=payload.id_proof_type,
        id_proof_number=payload.id_proof_number,
        expected_arrival=payload.expected_arrival,
        expected_departure=payload.expected_departure,
        status=pass_status,
        total_nights=total_nights,
        charge_per_night=rate,
        total_charges=total_charges,
        purpose=payload.purpose,
        admin_notes="Requested via Resident Portal",
    )

    db.add(new_pass)
    db.commit()
    db.refresh(new_pass)
    return serialize_visitor(new_pass)


@router.delete("/visitors/{visitor_id}")
def cancel_visitor_pass_request(
    visitor_id: int,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Resident cancels a pending or approved visitor request before check-in."""
    pass_record = (
        db.query(VisitorPass)
        .filter(VisitorPass.id == visitor_id, VisitorPass.customer_id == current_tenant.id)
        .first()
    )
    if not pass_record:
        raise HTTPException(status_code=404, detail="Visitor pass not found")

    if pass_record.status == "Checked In":
        raise HTTPException(status_code=400, detail="Cannot cancel pass while visitor is checked in inside the premises")

    pass_record.status = "Cancelled"
    db.commit()
    return {"message": "Visitor pass cancelled successfully", "id": visitor_id}


# ============================================================================
# 9. RESIDENT UTILITY & ELECTRICITY METER BILLS
# ============================================================================

@router.get("/utilities", response_model=TenantUtilityOverviewResponse)
def get_tenant_utilities(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Returns the resident's room electricity meter status, current reading,
    roommate split count, and personal utility billing history.
    """
    room_no = current_tenant.room_no
    pg_id = current_tenant.pg_id

    # Active roommates in this room
    roommates_count = (
        db.query(Customer)
        .filter(Customer.pg_id == pg_id, Customer.room_no == room_no, Customer.status == "active")
        .count()
    ) or 1

    # Latest reading for room
    latest_reading = (
        db.query(ElectricityMeterReading)
        .filter(ElectricityMeterReading.pg_id == pg_id, ElectricityMeterReading.room_number == room_no)
        .order_by(ElectricityMeterReading.reading_date.desc(), ElectricityMeterReading.id.desc())
        .first()
    )

    meter_number = latest_reading.meter_number if latest_reading else f"MTR-{room_no}"
    latest_curr = float(latest_reading.current_reading) if latest_reading else 0.0
    latest_units = float(latest_reading.units_consumed) if latest_reading else 0.0
    latest_bill = float(latest_reading.total_amount) if latest_reading else 0.0

    # Tenant's personal splits
    splits = (
        db.query(UtilityBillSplit)
        .filter(UtilityBillSplit.customer_id == current_tenant.id)
        .order_by(UtilityBillSplit.billing_cycle.desc(), UtilityBillSplit.id.desc())
        .all()
    )

    unpaid_splits = [s for s in splits if s.status != "Paid"]
    unpaid_count = len(unpaid_splits)
    unpaid_amount = sum(float(s.amount or 0.0) for s in unpaid_splits)

    return TenantUtilityOverviewResponse(
        room_number=room_no,
        meter_number=meter_number,
        latest_reading=latest_curr,
        latest_units_consumed=latest_units,
        latest_total_room_bill=latest_bill,
        active_roommates_count=roommates_count,
        active_occupants_count=roommates_count,
        unpaid_splits_count=unpaid_count,
        total_unpaid_amount=round(unpaid_amount, 2),
        tenant_unpaid_balance=round(unpaid_amount, 2),
        billing_cycle=latest_reading.billing_cycle if latest_reading else date.today().strftime("%Y-%m"),
        current_reading=latest_curr,
        current_cycle_units=latest_units,
        current_cycle_total_bill=latest_bill,
        splits=[serialize_split(s) for s in splits],
    )


# ============================================================================
# RESIDENT HOUSEKEEPING & ROOM CLEANING DESK
# ============================================================================

@router.get("/housekeeping", response_model=List[HousekeepingRequestResponse])
def get_tenant_housekeeping_history(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    List past and active room cleaning requests submitted by the logged-in resident.
    """
    requests = (
        db.query(HousekeepingRequest)
        .filter(HousekeepingRequest.customer_id == current_tenant.id)
        .order_by(HousekeepingRequest.requested_date.desc(), HousekeepingRequest.id.desc())
        .all()
    )
    return [serialize_request(r) for r in requests]


@router.post("/housekeeping/request", response_model=HousekeepingRequestResponse, status_code=status.HTTP_201_CREATED)
def tenant_request_housekeeping(
    payload: HousekeepingRequestCreate,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident requests a room cleaning or linen change slot.
    """
    req_date = payload.requested_date or date.today()
    if req_date < date.today():
        raise HTTPException(status_code=400, detail="Cannot request cleaning for past dates.")

    req = HousekeepingRequest(
        pg_id=current_tenant.pg_id,
        customer_id=current_tenant.id,
        room_number=current_tenant.room_no,
        service_type=payload.service_type or "Room Cleaning",
        requested_date=req_date,
        time_slot=payload.time_slot or "Morning (09:00 - 12:00)",
        special_instructions=payload.special_instructions,
        status="Requested",
        created_at=datetime.utcnow(),
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return serialize_request(req)


@router.post("/housekeeping/{id}/review", response_model=HousekeepingRequestResponse)
def tenant_review_housekeeping(
    id: int,
    payload: HousekeepingRequestReview,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident submits a 1-5 star rating and feedback for a completed cleaning task.
    """
    req = (
        db.query(HousekeepingRequest)
        .filter(HousekeepingRequest.id == id, HousekeepingRequest.customer_id == current_tenant.id)
        .first()
    )
    if not req:
        raise HTTPException(status_code=404, detail="Housekeeping task not found.")

    if req.status != "Completed":
        raise HTTPException(status_code=400, detail="Can only review completed cleaning tasks.")

    req.rating = payload.rating
    if payload.feedback:
        req.feedback = payload.feedback.strip()

    db.commit()
    db.refresh(req)
    return serialize_request(req)


@router.delete("/housekeeping/{id}")
def tenant_cancel_housekeeping(
    id: int,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident cancels an unfulfilled cleaning request.
    """
    req = (
        db.query(HousekeepingRequest)
        .filter(HousekeepingRequest.id == id, HousekeepingRequest.customer_id == current_tenant.id)
        .first()
    )
    if not req:
        raise HTTPException(status_code=404, detail="Housekeeping task not found.")

    if req.status in ("Completed", "Cancelled"):
        raise HTTPException(status_code=400, detail="Cannot cancel a task that is already completed or cancelled.")

    req.status = "Cancelled"
    db.commit()
    return {"message": "Cleaning request cancelled successfully."}


# ============================================================================
# TENANT ROOM & PROPERTY ASSETS
# ============================================================================

@router.get("/assets", response_model=List[AssetResponse])
def get_tenant_room_assets(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Returns inventory of appliances, furniture, and fittings in the resident's assigned room and PG common areas.
    """
    room_no = current_tenant.room_no
    pg_id = current_tenant.pg_id

    assets = (
        db.query(PGAsset)
        .filter(
            PGAsset.pg_id == pg_id,
            or_(
                PGAsset.room_number == room_no,
                PGAsset.room_number == None,
            ),
        )
        .order_by(PGAsset.room_number.desc(), PGAsset.name.asc())
        .all()
    )
    return [serialize_asset(a) for a in assets]


@router.post("/assets/report")
def tenant_report_asset_defect(
    payload: TenantAssetReport,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident flags a malfunction or damage on an asset in their room.
    Automatically creates a maintenance complaint ticket and sets the asset status to 'Under Maintenance'.
    """
    asset = db.query(PGAsset).filter(PGAsset.id == payload.asset_id, PGAsset.pg_id == current_tenant.pg_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found in your property.")

    # Update asset status
    asset.status = "Under Maintenance"
    asset.condition = "Needs Repair"

    # Auto-generate maintenance complaint
    desc = payload.defect_description or payload.issue_description or "Defect reported"
    sev = payload.urgency or payload.severity or "Normal"
    cat = "Electrical" if "Electronics" in asset.category else ("Plumbing" if "Plumbing" in asset.category else "Maintenance")
    prio = "Urgent" if sev in ("Urgent", "High") else "Medium"

    ticket = Complaint(
        pg_id=current_tenant.pg_id,
        customer_id=current_tenant.id,
        room_no=current_tenant.room_no or "",
        title=f"Asset Fault: {asset.name} ({asset.asset_tag})",
        category=cat,
        priority=prio,
        description=f"Resident reported issue: {desc}. Asset Tag: {asset.asset_tag}, Room: {current_tenant.room_no}",
        status="Open",
        created_at=datetime.utcnow(),
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    return {
        "message": "Asset issue reported successfully. Maintenance ticket logged.",
        "complaint_id": ticket.id,
        "asset_status": asset.status,
    }


# ============================================================================
# RESIDENT PARCELS & DELIVERIES
# ============================================================================

@router.get("/parcels", response_model=List[ParcelResponse])
def get_tenant_parcels(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Returns parcels received for the active resident, with pickup OTP for uncollected parcels and collection history.
    """
    parcels = (
        db.query(PGParcel)
        .filter(PGParcel.customer_id == current_tenant.id)
        .order_by(
            PGParcel.status.asc(),  # "Awaiting Pickup" before "Collected"
            PGParcel.received_at.desc(),
        )
        .all()
    )
    return [serialize_parcel(p) for p in parcels]


# ============================================================================
# RESIDENT MOVE-IN ONBOARDING & POLICE VERIFICATION
# ============================================================================

@router.get("/onboarding", response_model=OnboardingResponse)
def get_tenant_onboarding(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Returns the resident's Move-In onboarding and police verification compliance record.
    If missing, automatically initializes from tenant customer profile.
    """
    record = (
        db.query(TenantOnboarding)
        .filter(TenantOnboarding.customer_id == current_tenant.id)
        .first()
    )
    if not record:
        record = TenantOnboarding(
            pg_id=current_tenant.pg_id,
            customer_id=current_tenant.id,
            police_station_name="Local Police Station (Jurisdiction)",
            police_verification_status="Pending",
            permanent_address=current_tenant.address,
            father_or_guardian_name=current_tenant.emergency_contact_name,
            father_or_guardian_phone=current_tenant.emergency_contact_phone,
            occupation_type="Corporate Employee",
            checkin_date=current_tenant.joining_date or date.today(),
            checkin_checklist="Room keys handed over, inventory inspection completed",
            id_document_verified=bool(current_tenant.id_proof_number),
        )
        db.add(record)
        db.commit()
        db.refresh(record)

    return serialize_onboarding(record)


@router.put("/onboarding", response_model=OnboardingResponse)
def update_tenant_onboarding(
    payload: OnboardingUpdate,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Allows resident to update their permanent address, guardian details, and occupation details for police verification.
    """
    record = (
        db.query(TenantOnboarding)
        .filter(TenantOnboarding.customer_id == current_tenant.id)
        .first()
    )
    if not record:
        record = TenantOnboarding(
            pg_id=current_tenant.pg_id,
            customer_id=current_tenant.id,
            police_station_name="Local Police Station (Jurisdiction)",
            police_verification_status="Pending",
            permanent_address=current_tenant.address,
            father_or_guardian_name=current_tenant.emergency_contact_name,
            father_or_guardian_phone=current_tenant.emergency_contact_phone,
            occupation_type="Corporate Employee",
            checkin_date=current_tenant.joining_date or date.today(),
            id_document_verified=bool(current_tenant.id_proof_number),
        )
        db.add(record)
        db.commit()
        db.refresh(record)

    if payload.permanent_address is not None:
        record.permanent_address = payload.permanent_address
    if payload.father_or_guardian_name is not None:
        record.father_or_guardian_name = payload.father_or_guardian_name
    if payload.father_or_guardian_phone is not None:
        record.father_or_guardian_phone = payload.father_or_guardian_phone
    if payload.occupation_type is not None:
        record.occupation_type = payload.occupation_type
    if payload.workplace_or_college is not None:
        record.workplace_or_college = payload.workplace_or_college
    if payload.work_id_or_student_id is not None:
        record.work_id_or_student_id = payload.work_id_or_student_id
    if payload.notes is not None:
        record.notes = payload.notes

    db.commit()
    db.refresh(record)
    return serialize_onboarding(record)


@router.get("/onboarding/police-form", response_model=PoliceFormResponse)
def get_tenant_police_form(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Returns resident's official Form-10 Police Verification Sheet ready for signature & submission.
    """
    record = (
        db.query(TenantOnboarding)
        .filter(TenantOnboarding.customer_id == current_tenant.id)
        .first()
    )
    if not record:
        record = TenantOnboarding(
            pg_id=current_tenant.pg_id,
            customer_id=current_tenant.id,
            police_station_name="Local Police Station (Jurisdiction)",
            police_verification_status="Pending",
            permanent_address=current_tenant.address,
            father_or_guardian_name=current_tenant.emergency_contact_name,
            father_or_guardian_phone=current_tenant.emergency_contact_phone,
            occupation_type="Corporate Employee",
            checkin_date=current_tenant.joining_date or date.today(),
            id_document_verified=bool(current_tenant.id_proof_number),
        )
        db.add(record)
        db.commit()
        db.refresh(record)

    cust = current_tenant
    pg_obj = cust.pg

    record.police_form_generated = True
    db.commit()

    raw_signature = f"{cust.id}:{cust.name}:{cust.phone}:{record.police_station_name}:{record.checkin_date}:{date.today().isoformat()}"
    compliance_hash = hashlib.sha256(raw_signature.encode()).hexdigest()[:16].upper()

    declaration_text = (
        f"I, {cust.name}, hereby declare that all particulars furnished herein regarding my identity, "
        f"permanent residence, and occupation are true, correct, and verifiable. I understand that any false "
        f"statement will make me liable for police action under the applicable Indian Penal Code / BNSS provisions. "
        f"I also confirm occupying room {cust.room_no} at {pg_obj.name if pg_obj else 'PG'} under lawful license."
    )

    return PoliceFormResponse(
        onboarding_id=record.id,
        resident_name=cust.name,
        resident_phone=cust.phone,
        resident_email=cust.email,
        room_number=cust.room_no or "N/A",
        bed_number=cust.bed_no or "Single",
        joining_date=str(cust.joining_date or record.checkin_date or date.today()),
        permanent_address=record.permanent_address or (cust.address or "Address on Record"),
        father_or_guardian_name=record.father_or_guardian_name or (cust.emergency_contact_name or "Guardian"),
        father_or_guardian_phone=record.father_or_guardian_phone or (cust.emergency_contact_phone or ""),
        occupation=record.occupation_type or "Corporate Employee",
        workplace_or_institution=record.workplace_or_college or "Workplace on Record",
        work_or_student_id=record.work_id_or_student_id or "Not Provided",
        id_proof_type=cust.id_proof_type or "Aadhaar Card",
        id_proof_number=cust.id_proof_number or "Verified",
        pg_property_name=pg_obj.name if pg_obj else "PG Property",
        pg_property_address=pg_obj.address if pg_obj else "Property Address",
        police_jurisdiction_thana=record.police_station_name or "Local Police Station",
        verification_status=record.police_verification_status,
        acknowledgment_number=record.acknowledgment_number,
        declaration_text=declaration_text,
        digital_compliance_hash=compliance_hash,
    )


# ============================================================================
# TENANT GATE PASSES & NIGHT-OUT LEAVE REQUESTS
# ============================================================================

@router.get("/gate-passes", response_model=List[GatePassResponse])
def get_tenant_gate_passes(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Returns all gate pass requests and movement history for the authenticated resident.
    """
    passes = (
        db.query(ResidentGatePass)
        .options(joinedload(ResidentGatePass.customer), joinedload(ResidentGatePass.pg))
        .filter(ResidentGatePass.customer_id == current_tenant.id)
        .order_by(ResidentGatePass.departure_datetime.desc())
        .all()
    )
    return [_enrich_gate_pass(p) for p in passes]


@router.post("/gate-passes", response_model=GatePassResponse, status_code=status.HTTP_201_CREATED)
def apply_tenant_gate_pass(
    pass_in: TenantGatePassCreate,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Submit a night-out, late curfew, or weekend leave pass request.
    Generates an authorized digital pass token immediately with QR/security pass code.
    """
    if pass_in.departure_datetime >= pass_in.expected_return_datetime:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Expected return time must be after scheduled departure time.",
        )

    guardian_phone = pass_in.guardian_contact or current_tenant.emergency_contact_phone

    new_pass = ResidentGatePass(
        pg_id=current_tenant.pg_id,
        customer_id=current_tenant.id,
        pass_type=pass_in.pass_type,
        departure_datetime=pass_in.departure_datetime,
        expected_return_datetime=pass_in.expected_return_datetime,
        destination_address=pass_in.destination_address,
        purpose=pass_in.purpose,
        guardian_contact=guardian_phone,
        guardian_notified=pass_in.guardian_notified,
        status="Approved",
        approved_by="Resident Self-Service (Auto-Verified)",
        gate_security_notes=None,
    )
    db.add(new_pass)
    db.commit()
    db.refresh(new_pass)

    return _enrich_gate_pass(new_pass)


@router.get("/gate-passes/{pass_id}/digital-pass", response_model=GatePassResponse)
def get_tenant_digital_gate_pass(
    pass_id: int,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Returns resident digital gate pass with pass code token, security clearance, and timing.
    """
    p = (
        db.query(ResidentGatePass)
        .options(joinedload(ResidentGatePass.customer), joinedload(ResidentGatePass.pg))
        .filter(ResidentGatePass.id == pass_id, ResidentGatePass.customer_id == current_tenant.id)
        .first()
    )
    if not p:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Gate pass not found.",
        )
    return _enrich_gate_pass(p)


@router.delete("/gate-passes/{pass_id}")
def cancel_tenant_gate_pass(
    pass_id: int,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Cancel a pending or upcoming gate pass before departure.
    """
    p = (
        db.query(ResidentGatePass)
        .filter(ResidentGatePass.id == pass_id, ResidentGatePass.customer_id == current_tenant.id)
        .first()
    )
    if not p:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Gate pass not found.",
        )

    if p.status in ("Out (Active)", "Returned", "Curfew Breach"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel gate pass with status '{p.status}'. Please contact gate security.",
        )

    p.status = "Cancelled"
    db.commit()
    return {"message": "Gate pass cancelled successfully.", "id": pass_id}


# ============================================================================
# RESIDENT PORTAL: RENTAL AGREEMENTS & E-SIGNATURES
# ============================================================================

@router.get("/agreements", response_model=List[AgreementResponse])
def list_tenant_agreements(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident retrieves their digital rental agreements.
    """
    agreements = (
        db.query(RentalAgreement)
        .options(joinedload(RentalAgreement.pg), joinedload(RentalAgreement.customer))
        .filter(RentalAgreement.customer_id == current_tenant.id)
        .order_by(RentalAgreement.created_at.desc())
        .all()
    )
    return [_enrich_agreement(a) for a in agreements]


@router.get("/agreements/{id}", response_model=AgreementResponse)
def get_tenant_agreement(
    id: int,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident retrieves a single rental agreement.
    """
    agr = (
        db.query(RentalAgreement)
        .options(joinedload(RentalAgreement.pg), joinedload(RentalAgreement.customer))
        .filter(RentalAgreement.id == id, RentalAgreement.customer_id == current_tenant.id)
        .first()
    )
    if not agr:
        raise HTTPException(status_code=404, detail="Rental agreement not found.")
    return _enrich_agreement(agr)


@router.post("/agreements/{id}/sign", response_model=AgreementResponse)
def sign_tenant_agreement(
    id: int,
    sign_in: AgreementSignRequest,
    req: Request,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident digitally signs their 11-month rental agreement.
    Captures digital signature timestamp, client IP, and generates cryptographic SHA-256 seal.
    """
    agr = (
        db.query(RentalAgreement)
        .options(joinedload(RentalAgreement.pg), joinedload(RentalAgreement.customer))
        .filter(RentalAgreement.id == id, RentalAgreement.customer_id == current_tenant.id)
        .first()
    )
    if not agr:
        raise HTTPException(status_code=404, detail="Rental agreement not found.")

    if agr.status == "Fully Executed":
        raise HTTPException(status_code=400, detail="Agreement has already been fully executed.")

    now_utc = datetime.now(timezone.utc)
    client_ip = req.client.host if req.client else "127.0.0.1"

    agr.resident_signed_at = now_utc
    agr.resident_signatory_name = sign_in.signatory_name.strip() or current_tenant.name
    agr.resident_signature_ip = client_ip

    if agr.manager_signed_at:
        mgr_name = agr.manager_signatory_name or "Authorized Property Manager"
        res_name = agr.resident_signatory_name
        seal = compute_digital_seal(
            agreement_number=agr.agreement_number,
            pg_id=agr.pg_id,
            customer_id=agr.customer_id,
            rent=agr.monthly_rent,
            start_date=agr.start_date,
            end_date=agr.end_date,
            manager_name=mgr_name,
            resident_name=res_name,
        )
        agr.digital_seal_hash = seal
        agr.status = "Fully Executed"

    agr.updated_at = now_utc
    db.commit()
    db.refresh(agr)
    return _enrich_agreement(agr)


@router.get("/agreements/{id}/printable", response_model=PrintableAgreementResponse)
def get_tenant_printable_agreement(
    id: int,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident retrieves formatted legal sheet for printing or digital download.
    """
    agr = (
        db.query(RentalAgreement)
        .options(joinedload(RentalAgreement.pg), joinedload(RentalAgreement.customer))
        .filter(RentalAgreement.id == id, RentalAgreement.customer_id == current_tenant.id)
        .first()
    )
    if not agr:
        raise HTTPException(status_code=404, detail="Rental agreement not found.")

    pg_name = agr.pg.name if agr.pg else "PG Accommodation"
    pg_address = agr.pg.address if agr.pg else None
    mgr_name = agr.manager_signatory_name or "Authorized Property Manager"
    res_name = agr.resident_signatory_name or current_tenant.name
    rules_list = [r.strip() for r in (agr.house_rules or "").split("\n") if r.strip()]

    clauses = [
        f"1. Premises & Tenure: The Resident is granted temporary licence to occupy Room {agr.room_number or 'N/A'} ({agr.bed_number or 'Bed A'}) for a fixed term of 11 months from {agr.start_date.strftime('%d %B %Y')} to {agr.end_date.strftime('%d %B %Y')}.",
        f"2. Rent & Security Deposit: The monthly accommodation fee of Rs.{agr.monthly_rent:,.2f} is payable on or before the 5th of each calendar month. An interest-free refundable deposit of Rs.{agr.security_deposit:,.2f} is held by the PG Management.",
        f"3. Lock-in & Notice Period: A mandatory lock-in period of {agr.lock_in_period_months} month(s) applies. Termination requires a minimum written notice of {agr.notice_period_days} days.",
        f"4. Utilities & Amenities: {agr.utility_terms or 'Standard amenities including high-speed internet, water, and power backup are provided as per property policy.'}",
        f"5. House Rules & Code of Conduct: Resident agrees to abide by all house guidelines: {agr.house_rules or 'Zero tolerance for illicit substances; maintain tranquility during designated hours.'}"
    ]

    return PrintableAgreementResponse(
        agreement_number=agr.agreement_number,
        status=agr.status,
        e_stamp_number=agr.e_stamp_number,
        e_stamp_amount=agr.e_stamp_amount,
        pg_name=pg_name,
        pg_address=pg_address,
        manager_name=mgr_name,
        resident_name=res_name,
        resident_phone=current_tenant.phone,
        resident_email=current_tenant.email,
        room_number=agr.room_number,
        bed_number=agr.bed_number or "Bed A",
        start_date=agr.start_date.strftime("%d %B %Y"),
        end_date=agr.end_date.strftime("%d %B %Y"),
        tenure_months=11,
        monthly_rent=agr.monthly_rent,
        security_deposit=agr.security_deposit,
        maintenance_charges=agr.maintenance_charges,
        lock_in_period_months=agr.lock_in_period_months,
        notice_period_days=agr.notice_period_days,
        utility_terms=agr.utility_terms,
        house_rules=rules_list,
        clauses=clauses,
        manager_signed_at=agr.manager_signed_at.strftime("%d %B %Y, %I:%M %p") if agr.manager_signed_at else None,
        manager_signatory_name=agr.manager_signatory_name,
        resident_signed_at=agr.resident_signed_at.strftime("%d %B %Y, %I:%M %p") if agr.resident_signed_at else None,
        resident_signatory_name=agr.resident_signatory_name,
        resident_signature_ip=agr.resident_signature_ip,
        digital_seal_hash=agr.digital_seal_hash,
        is_fully_executed=(agr.status == "Fully Executed"),
    )


# ============================================================================
# RESIDENT PORTAL: DOCUMENT VAULT
# ============================================================================

@router.get("/documents", response_model=List[TenantDocumentResponse])
def list_tenant_documents(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident retrieves list of their verified or pending vault documents.
    """
    docs = (
        db.query(TenantDocument)
        .filter(TenantDocument.customer_id == current_tenant.id)
        .order_by(TenantDocument.created_at.desc())
        .all()
    )
    return [
        TenantDocumentResponse(
            id=d.id,
            pg_id=d.pg_id,
            customer_id=d.customer_id,
            customer_name=current_tenant.name,
            document_type=d.document_type,
            document_title=d.document_title,
            document_number=d.document_number,
            file_url=d.file_url,
            verification_status=d.verification_status,
            verified_by=d.verified_by,
            verified_at=d.verified_at,
            rejection_reason=d.rejection_reason,
            notes=d.notes,
            created_at=d.created_at,
            updated_at=d.updated_at,
        )
        for d in docs
    ]


@router.post("/documents", response_model=TenantDocumentResponse, status_code=status.HTTP_201_CREATED)
def upload_tenant_document_resident(
    doc_in: TenantDocumentCreate,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident uploads a document to their vault.
    """
    now_utc = datetime.now(timezone.utc)
    new_doc = TenantDocument(
        pg_id=current_tenant.pg_id,
        customer_id=current_tenant.id,
        document_type=doc_in.document_type,
        document_title=doc_in.document_title,
        document_number=doc_in.document_number,
        file_url=doc_in.file_url,
        verification_status="Pending Verification",
        notes=doc_in.notes,
        created_at=now_utc,
        updated_at=now_utc,
    )
    db.add(new_doc)
    db.commit()
    db.refresh(new_doc)

    return TenantDocumentResponse(
        id=new_doc.id,
        pg_id=new_doc.pg_id,
        customer_id=new_doc.customer_id,
        customer_name=current_tenant.name,
        document_type=new_doc.document_type,
        document_title=new_doc.document_title,
        document_number=new_doc.document_number,
        file_url=new_doc.file_url,
        verification_status=new_doc.verification_status,
        verified_by=new_doc.verified_by,
        verified_at=new_doc.verified_at,
        rejection_reason=new_doc.rejection_reason,
        notes=new_doc.notes,
        created_at=new_doc.created_at,
        updated_at=new_doc.updated_at,
    )


# ============================================================================
# ACCESS CONTROL RESIDENT PORTAL ENDPOINTS
# ============================================================================

@router.get("/access-control/my-credentials")
def get_my_access_credentials(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    from app.models.access_control import AccessCredential
    from app.routers.access_control import _enrich_credential
    creds = db.query(AccessCredential).options(joinedload(AccessCredential.pg)).filter(AccessCredential.customer_id == current_tenant.id).all()
    return [_enrich_credential(c) for c in creds]


@router.get("/access-control/my-logs")
def get_my_access_logs(
    limit: int = 20,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    from app.models.access_control import AccessLog
    from app.routers.access_control import _enrich_log
    logs = (
        db.query(AccessLog)
        .options(joinedload(AccessLog.pg), joinedload(AccessLog.device))
        .filter(AccessLog.customer_id == current_tenant.id)
        .order_by(AccessLog.event_time.desc())
        .limit(limit)
        .all()
    )
    return [_enrich_log(l) for l in logs]


class ReportLostCardRequest(BaseModel):
    credential_id: int
    notes: Optional[str] = None


@router.post("/access-control/report-lost")
def report_lost_credential(
    payload: Optional[ReportLostCardRequest] = None,
    credential_id: Optional[int] = Query(None),
    notes: Optional[str] = Query(None),
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    target_id = (payload.credential_id if payload else None) or credential_id
    report_notes = (payload.notes if payload else None) or notes
    if not target_id:
        raise HTTPException(status_code=400, detail="credential_id is required")

    from app.models.access_control import AccessCredential
    cred = db.query(AccessCredential).filter(
        AccessCredential.id == target_id,
        AccessCredential.customer_id == current_tenant.id,
    ).first()
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found or not assigned to you")
    cred.status = "Lost / Blocked"
    if report_notes:
        cred.notes = f"{cred.notes or ''}\nResident Report: {report_notes}".strip()
    cred.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "status": "success",
        "credential_id": cred.id,
        "credential_status": cred.status,
        "message": f"Credential '{cred.card_number}' has been blocked immediately to safeguard property security.",
    }


# ============================================================================
# RESIDENT PORTAL: SMART LAUNDRY, LINEN & VALET CONCIERGE
# ============================================================================

from app.schemas.laundry import TenantPickupRequest, TenantLaundryFeedbackRequest


@router.get("/laundry/my-orders")
def get_my_laundry_orders(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident retrieves list of their laundry orders and status progression.
    """
    from app.models.laundry import LaundryOrder
    orders = (
        db.query(LaundryOrder)
        .filter(LaundryOrder.customer_id == current_tenant.id)
        .order_by(LaundryOrder.intake_date.desc())
        .all()
    )
    results = []
    for o in orders:
        results.append({
            "id": o.id,
            "order_number": o.order_number,
            "bag_tag_code": o.bag_tag_code,
            "service_type": o.service_type,
            "status": o.status,
            "total_pieces": o.total_pieces,
            "total_weight_kg": o.total_weight_kg,
            "shirt_count": o.shirt_count,
            "pant_count": o.pant_count,
            "innerwear_count": o.innerwear_count,
            "towel_count": o.towel_count,
            "bedsheet_count": o.bedsheet_count,
            "other_count": o.other_count,
            "express_service": o.express_service,
            "quota_free_applied_kg": o.quota_free_applied_kg,
            "billable_weight_kg": o.billable_weight_kg,
            "total_amount": o.total_amount,
            "payment_status": o.payment_status,
            "intake_date": o.intake_date.isoformat() if o.intake_date else None,
            "expected_delivery_date": o.expected_delivery_date.isoformat() if o.expected_delivery_date else None,
            "actual_delivered_at": o.actual_delivered_at.isoformat() if o.actual_delivered_at else None,
            "rating": o.rating,
            "feedback_notes": o.feedback_notes,
            "notes": o.notes,
        })
    return results


@router.post("/laundry/request-pickup", status_code=status.HTTP_201_CREATED)
def request_laundry_pickup(
    payload: TenantPickupRequest,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident schedules a laundry valet pickup from their room or concierge drop-off.
    """
    from app.models.laundry import LaundryOrder, generate_laundry_order_number, generate_bag_tag_code
    from app.routers.laundry import get_or_create_quota

    pieces = payload.estimated_pieces or 0
    weight = payload.estimated_weight_kg or 0.0

    # Quota check
    quota = get_or_create_quota(db, current_tenant.pg_id, current_tenant.id)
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

    rate = 50.0
    extra = 100.0 if payload.express_service else 0.0
    base_cost = billable_weight * rate
    total_cost = round(base_cost + extra, 2)
    payment_stat = "Included in Rent" if total_cost == 0.0 else "Pending Settlement"

    days_ahead = 1 if payload.express_service else 3
    delivery_date = date.today() + timedelta(days=days_ahead)

    notes = f"Valet Pickup Requested: Slot={payload.pickup_slot}."
    if payload.special_instructions:
        notes += f" Notes: {payload.special_instructions}"

    order = LaundryOrder(
        pg_id=current_tenant.pg_id,
        customer_id=current_tenant.id,
        order_number=generate_laundry_order_number(),
        bag_tag_code=generate_bag_tag_code(),
        service_type=payload.service_type,
        status="Intake / Received",
        total_pieces=pieces,
        total_weight_kg=weight,
        express_service=payload.express_service,
        quota_free_applied_kg=quota_free,
        billable_weight_kg=billable_weight,
        rate_per_kg=rate,
        extra_charges=extra,
        total_amount=total_cost,
        payment_status=payment_stat,
        expected_delivery_date=delivery_date,
        notes=notes,
    )
    if total_cost > 0:
        quota.extra_spent = round(quota.extra_spent + total_cost, 2)

    db.add(order)
    db.commit()
    db.refresh(order)

    return {
        "status": "success",
        "message": f"Laundry pickup requested successfully for {payload.pickup_slot}. Bag Tag #{order.bag_tag_code} generated.",
        "id": order.id,
        "order_id": order.id,
        "order_number": order.order_number,
        "bag_tag_code": order.bag_tag_code,
        "status_stage": order.status,
        "expected_delivery_date": order.expected_delivery_date.isoformat(),
        "total_amount": order.total_amount,
        "payment_status": order.payment_status,
    }


@router.get("/laundry/quota")
def get_my_laundry_quota(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident inspects their current monthly free wash quota allowance.
    """
    from app.routers.laundry import get_or_create_quota, get_current_month_key
    month_key = get_current_month_key()
    quota = get_or_create_quota(db, current_tenant.pg_id, current_tenant.id, month_key)
    return {
        "month_year": quota.month_year,
        "allocated_kg": quota.allocated_kg,
        "used_kg": quota.used_kg,
        "remaining_kg": quota.remaining_kg,
        "extra_spent": quota.extra_spent,
        "quota_exhausted": quota.remaining_kg <= 0.0,
    }


@router.get("/laundry/linen-schedule")
def get_my_linen_schedule(
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident views their scheduled and past bed linen exchange cycles.
    """
    from app.models.laundry import LinenExchange
    records = (
        db.query(LinenExchange)
        .filter(LinenExchange.customer_id == current_tenant.id)
        .order_by(LinenExchange.cycle_date.desc())
        .all()
    )
    return [
        {
            "id": l.id,
            "room_number": l.room_number,
            "bed_number": l.bed_number,
            "cycle_date": l.cycle_date.isoformat(),
            "items_issued": l.items_issued,
            "status": l.status,
            "cleanliness_rating": l.cleanliness_rating,
            "staff_handler": l.staff_handler,
            "notes": l.notes,
        }
        for l in records
    ]


@router.post("/laundry/{order_id}/feedback")
def submit_laundry_feedback(
    order_id: int,
    payload: TenantLaundryFeedbackRequest,
    current_tenant: Customer = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """
    Resident submits a 1-5 star quality rating and review for delivered laundry.
    """
    from app.models.laundry import LaundryOrder
    order = db.query(LaundryOrder).filter(
        LaundryOrder.id == order_id,
        LaundryOrder.customer_id == current_tenant.id,
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Laundry order not found")

    order.rating = payload.rating
    order.feedback_notes = payload.feedback_notes
    db.commit()

    return {
        "status": "success",
        "message": f"Thank you for rating your laundry order #{order.order_number} ({payload.rating} stars).",
        "rating": order.rating,
        "feedback_notes": order.feedback_notes,
    }










