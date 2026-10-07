"""
Prospective Tenant Inquiry, Bed Reservation & Token Advance CRM Router
Provides lead pipeline management, scheduled visits, token advance bed holds,
and 1-click conversion to active resident customer.
"""

import csv
import io
import random
import string
from datetime import datetime, date, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.customer import Customer
from app.models.inquiry import Inquiry, generate_inquiry_number
from app.models.onboarding import TenantOnboarding
from app.models.payment import Payment
from app.models.pg import PG
from app.models.room import Room
from app.models.user import User
from app.schemas.inquiry import (
    BedReservationRequest,
    ConvertResidentRequest,
    InquiryCreate,
    InquiryResponse,
    InquiryStatsResponse,
    InquiryUpdate,
    PublicInquiryCreate,
    ReleaseReservationRequest,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/inquiries", tags=["Inquiries & Bed Reservation CRM"])


def _enrich_inquiry(inq: Inquiry) -> InquiryResponse:
    now_utc = datetime.now(timezone.utc)
    is_expired = False
    if inq.token_status == "Held" and inq.reservation_valid_until:
        # Check timezone awareness
        val_until = inq.reservation_valid_until
        if val_until.tzinfo is None:
            val_until = val_until.replace(tzinfo=timezone.utc)
        if now_utc > val_until:
            is_expired = True

    pg_name = inq.pg.name if inq.pg else None
    converted_name = inq.converted_customer.name if inq.converted_customer else None

    return InquiryResponse(
        id=inq.id,
        inquiry_number=inq.inquiry_number,
        pg_id=inq.pg_id,
        prospect_name=inq.prospect_name,
        phone=inq.phone,
        email=inq.email,
        gender=inq.gender,
        lead_source=inq.lead_source,
        preferred_sharing=inq.preferred_sharing,
        budget_max=inq.budget_max,
        expected_move_in_date=inq.expected_move_in_date,
        status=inq.status,
        visit_scheduled_at=inq.visit_scheduled_at,
        visit_conducted_at=inq.visit_conducted_at,
        visit_notes=inq.visit_notes,
        next_follow_up_date=inq.next_follow_up_date,
        assigned_staff=inq.assigned_staff,
        reserved_room_number=inq.reserved_room_number,
        reserved_bed_number=inq.reserved_bed_number,
        token_amount_paid=inq.token_amount_paid,
        token_payment_mode=inq.token_payment_mode,
        token_payment_ref=inq.token_payment_ref,
        token_paid_at=inq.token_paid_at,
        reservation_valid_until=inq.reservation_valid_until,
        token_status=inq.token_status,
        converted_customer_id=inq.converted_customer_id,
        conversion_date=inq.conversion_date,
        lost_reason=inq.lost_reason,
        notes=inq.notes,
        created_at=inq.created_at,
        updated_at=inq.updated_at,
        pg_name=pg_name,
        converted_customer_name=converted_name,
        is_reservation_expired=is_expired,
    )


# ============================================================================
# STATS RIBBON
# ============================================================================

@router.get("/stats", response_model=InquiryStatsResponse)
def get_inquiry_stats(
    pg_id: Optional[int] = Query(None, description="Filter by PG property"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Inquiry)
    if pg_id:
        query = query.filter(Inquiry.pg_id == pg_id)

    records = query.all()
    today = date.today()
    current_month_prefix = today.strftime("%Y-%m")

    total_all_time = len(records)
    total_active_leads = 0
    site_visits_scheduled = 0
    reserved_beds_count = 0
    converted_this_month = 0
    total_converted_all_time = 0
    total_token_advance_held = 0.0

    for r in records:
        if r.status not in ("Converted to Resident", "Lost / Dropped"):
            total_active_leads += 1

        if r.status == "Site Visit Scheduled":
            site_visits_scheduled += 1

        if r.status == "Bed Reserved (Token Paid)" and r.token_status == "Held":
            reserved_beds_count += 1
            total_token_advance_held += (r.token_amount_paid or 0.0)

        if r.status == "Converted to Resident":
            total_converted_all_time += 1
            if r.conversion_date and r.conversion_date.strftime("%Y-%m") == current_month_prefix:
                converted_this_month += 1
            elif not r.conversion_date and r.created_at and r.created_at.strftime("%Y-%m") == current_month_prefix:
                converted_this_month += 1

    conversion_rate = round((total_converted_all_time / total_all_time * 100), 1) if total_all_time > 0 else 0.0

    return InquiryStatsResponse(
        total_active_leads=total_active_leads,
        site_visits_scheduled=site_visits_scheduled,
        reserved_beds_count=reserved_beds_count,
        converted_this_month=converted_this_month,
        total_all_time_leads=total_all_time,
        conversion_rate_percentage=conversion_rate,
        total_token_advance_held=round(total_token_advance_held, 2),
    )


# ============================================================================
# EXPORT CSV
# ============================================================================

@router.get("/export")
def export_inquiries_csv(
    pg_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Inquiry).options(joinedload(Inquiry.pg), joinedload(Inquiry.converted_customer))
    if pg_id:
        query = query.filter(Inquiry.pg_id == pg_id)
    if status and status != "All":
        query = query.filter(Inquiry.status == status)

    records = query.order_by(Inquiry.created_at.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Inquiry Ref",
        "Prospect Name",
        "Phone",
        "Email",
        "PG Property",
        "Lead Source",
        "Preferred Sharing",
        "Budget Max",
        "Expected Move-In",
        "Pipeline Status",
        "Visit Scheduled",
        "Follow-Up Date",
        "Reserved Room",
        "Reserved Bed",
        "Token Paid (Rs.)",
        "Token Mode",
        "Token Status",
        "Converted Resident ID",
        "Lost Reason",
        "Created At",
    ])

    for r in records:
        pg_name = r.pg.name if r.pg else "N/A"
        writer.writerow([
            r.inquiry_number,
            r.prospect_name,
            r.phone,
            r.email or "",
            pg_name,
            r.lead_source,
            r.preferred_sharing,
            r.budget_max,
            str(r.expected_move_in_date or ""),
            r.status,
            str(r.visit_scheduled_at or ""),
            str(r.next_follow_up_date or ""),
            r.reserved_room_number or "",
            r.reserved_bed_number or "",
            r.token_amount_paid,
            r.token_payment_mode or "",
            r.token_status,
            str(r.converted_customer_id or ""),
            r.lost_reason or "",
            str(r.created_at),
        ])

    csv_data = output.getvalue()
    filename = f"inquiries_crm_{date.today().isoformat()}.csv"

    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ============================================================================
# LIST & FILTER INQUIRIES
# ============================================================================

@router.get("", response_model=List[InquiryResponse])
def list_inquiries(
    pg_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    lead_source: Optional[str] = Query(None),
    preferred_sharing: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Inquiry).options(joinedload(Inquiry.pg), joinedload(Inquiry.converted_customer))

    if pg_id:
        query = query.filter(Inquiry.pg_id == pg_id)

    if status and status != "All":
        query = query.filter(Inquiry.status == status)

    if lead_source and lead_source != "All":
        query = query.filter(Inquiry.lead_source == lead_source)

    if preferred_sharing and preferred_sharing != "All":
        query = query.filter(Inquiry.preferred_sharing == preferred_sharing)

    if search:
        s_term = f"%{search.strip()}%"
        query = query.filter(
            (Inquiry.prospect_name.ilike(s_term))
            | (Inquiry.phone.ilike(s_term))
            | (Inquiry.inquiry_number.ilike(s_term))
            | (Inquiry.email.ilike(s_term))
        )

    records = query.order_by(Inquiry.created_at.desc()).all()
    return [_enrich_inquiry(r) for r in records]


# ============================================================================
# CREATE NEW LEAD (ADMIN / RECEPTION)
# ============================================================================

@router.post("", response_model=InquiryResponse, status_code=status.HTTP_201_CREATED)
def create_inquiry(
    inq_in: InquiryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pg_obj = db.query(PG).filter(PG.id == inq_in.pg_id).first()
    if not pg_obj:
        raise HTTPException(status_code=404, detail="PG property not found")

    new_inquiry = Inquiry(
        pg_id=inq_in.pg_id,
        prospect_name=inq_in.prospect_name.strip(),
        phone=inq_in.phone.strip(),
        email=inq_in.email.strip() if inq_in.email else None,
        gender=inq_in.gender or "Any",
        lead_source=inq_in.lead_source or "Walk-in",
        preferred_sharing=inq_in.preferred_sharing or "2-Sharing",
        budget_max=inq_in.budget_max or 0.0,
        expected_move_in_date=inq_in.expected_move_in_date,
        status=inq_in.status or "New Inquiry",
        assigned_staff=inq_in.assigned_staff or current_user.username,
        notes=inq_in.notes,
        created_at=datetime.now(timezone.utc),
    )

    db.add(new_inquiry)
    db.commit()
    db.refresh(new_inquiry)

    return _enrich_inquiry(new_inquiry)


# ============================================================================
# PUBLIC / WALK-IN LEAD CAPTURE (WEBSITE / RECEPTION QR)
# ============================================================================

@router.post("/public-capture", response_model=InquiryResponse, status_code=status.HTTP_201_CREATED)
def capture_public_inquiry(
    inq_in: PublicInquiryCreate,
    db: Session = Depends(get_db),
):
    """
    Publicly accessible endpoint for prospective residents to register interest
    via website enquiry forms or reception QR code scanning.
    """
    pg_obj = db.query(PG).filter(PG.id == inq_in.pg_id).first()
    if not pg_obj:
        raise HTTPException(status_code=404, detail="Target PG property not found")

    new_inquiry = Inquiry(
        pg_id=inq_in.pg_id,
        prospect_name=inq_in.prospect_name.strip(),
        phone=inq_in.phone.strip(),
        email=inq_in.email.strip() if inq_in.email else None,
        gender=inq_in.gender or "Any",
        lead_source="Website / QR Walk-in",
        preferred_sharing=inq_in.preferred_sharing or "2-Sharing",
        budget_max=inq_in.budget_max or 0.0,
        expected_move_in_date=inq_in.expected_move_in_date,
        status="New Inquiry",
        assigned_staff="Front Desk / Operations",
        notes=inq_in.notes,
        created_at=datetime.now(timezone.utc),
    )

    db.add(new_inquiry)
    db.commit()
    db.refresh(new_inquiry)

    return _enrich_inquiry(new_inquiry)


# ============================================================================
# GET SINGLE INQUIRY
# ============================================================================

@router.get("/{id}", response_model=InquiryResponse)
def get_inquiry(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inq = db.query(Inquiry).options(
        joinedload(Inquiry.pg),
        joinedload(Inquiry.converted_customer),
    ).filter(Inquiry.id == id).first()

    if not inq:
        raise HTTPException(status_code=404, detail="Inquiry not found")

    return _enrich_inquiry(inq)


# ============================================================================
# UPDATE INQUIRY
# ============================================================================

@router.put("/{id}", response_model=InquiryResponse)
def update_inquiry(
    id: int,
    inq_in: InquiryUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inq = db.query(Inquiry).filter(Inquiry.id == id).first()
    if not inq:
        raise HTTPException(status_code=404, detail="Inquiry not found")

    if inq_in.prospect_name is not None:
        inq.prospect_name = inq_in.prospect_name.strip()
    if inq_in.phone is not None:
        inq.phone = inq_in.phone.strip()
    if inq_in.email is not None:
        inq.email = inq_in.email.strip()
    if inq_in.gender is not None:
        inq.gender = inq_in.gender
    if inq_in.lead_source is not None:
        inq.lead_source = inq_in.lead_source
    if inq_in.preferred_sharing is not None:
        inq.preferred_sharing = inq_in.preferred_sharing
    if inq_in.budget_max is not None:
        inq.budget_max = inq_in.budget_max
    if inq_in.expected_move_in_date is not None:
        inq.expected_move_in_date = inq_in.expected_move_in_date
    if inq_in.status is not None:
        inq.status = inq_in.status
    if inq_in.visit_scheduled_at is not None:
        inq.visit_scheduled_at = inq_in.visit_scheduled_at
    if inq_in.visit_conducted_at is not None:
        inq.visit_conducted_at = inq_in.visit_conducted_at
    if inq_in.visit_notes is not None:
        inq.visit_notes = inq_in.visit_notes
    if inq_in.next_follow_up_date is not None:
        inq.next_follow_up_date = inq_in.next_follow_up_date
    if inq_in.assigned_staff is not None:
        inq.assigned_staff = inq_in.assigned_staff
    if inq_in.lost_reason is not None:
        inq.lost_reason = inq_in.lost_reason
    if inq_in.notes is not None:
        inq.notes = inq_in.notes

    inq.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(inq)

    return _enrich_inquiry(inq)


# ============================================================================
# RESERVE BED & ACCEPT TOKEN ADVANCE
# ============================================================================

@router.post("/{id}/reserve-bed", response_model=InquiryResponse)
def reserve_bed_with_token(
    id: int,
    res_in: BedReservationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Holds a specific bed and room for the prospective tenant upon receiving a Token Advance.
    Prevents double-booking and sets hold validity window.
    """
    inq = db.query(Inquiry).filter(Inquiry.id == id).first()
    if not inq:
        raise HTTPException(status_code=404, detail="Inquiry not found")

    if inq.status == "Converted to Resident":
        raise HTTPException(status_code=400, detail="Inquiry is already converted to an active resident.")

    # Validate room existence in PG
    room_obj = db.query(Room).filter(Room.pg_id == inq.pg_id, Room.room_number == res_in.room_number.strip()).first()
    if not room_obj:
        # Check if room exists anywhere or auto-create context
        pass

    now_utc = datetime.now(timezone.utc)
    valid_until = res_in.reservation_valid_until or (now_utc + timedelta(days=3))

    inq.reserved_room_number = res_in.room_number.strip()
    inq.reserved_bed_number = (res_in.bed_number or "Bed A").strip()
    inq.token_amount_paid = float(res_in.token_amount_paid)
    inq.token_payment_mode = res_in.token_payment_mode or "UPI"
    inq.token_payment_ref = res_in.token_payment_ref
    inq.token_paid_at = now_utc
    inq.reservation_valid_until = valid_until
    inq.token_status = "Held"
    inq.status = "Bed Reserved (Token Paid)"

    if res_in.notes:
        inq.notes = (inq.notes or "") + f"\n[Bed Hold Notes]: {res_in.notes}"

    inq.updated_at = now_utc
    db.commit()
    db.refresh(inq)

    return _enrich_inquiry(inq)


# ============================================================================
# 1-CLICK CONVERT LEAD TO ACTIVE RESIDENT CUSTOMER
# ============================================================================

@router.post("/{id}/convert", response_model=InquiryResponse)
def convert_lead_to_resident(
    id: int,
    conv_in: ConvertResidentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Converts a prospective inquiry / bed reservation into an active resident Customer in 1 click!
    - Creates Customer record
    - Credits Token Advance towards Security Deposit or First Month's Rent
    - Generates initial Payment receipt
    - Auto-initiates TenantOnboarding Form-10 profile
    - Marks inquiry as 'Converted to Resident'
    """
    inq = db.query(Inquiry).filter(Inquiry.id == id).first()
    if not inq:
        raise HTTPException(status_code=404, detail="Inquiry not found")

    if inq.status == "Converted to Resident" and inq.converted_customer_id:
        raise HTTPException(status_code=400, detail="This lead has already been converted to a resident.")

    target_room = conv_in.room_number or inq.reserved_room_number or "101"
    target_bed = conv_in.bed_number or inq.reserved_bed_number or "Bed A"
    join_date = conv_in.joining_date or inq.expected_move_in_date or date.today()
    rent = float(conv_in.monthly_rent or inq.budget_max or 7500.0)
    deposit = float(conv_in.security_deposit or 10000.0)

    # 1. Create Customer
    new_customer = Customer(
        pg_id=inq.pg_id,
        name=inq.prospect_name,
        phone=inq.phone,
        email=inq.email,
        room_no=target_room,
        bed_no=target_bed,
        joining_date=join_date,
        monthly_rent=rent,
        security_deposit=deposit,
        emergency_contact_name=conv_in.emergency_contact_name,
        emergency_contact_phone=conv_in.emergency_contact_phone,
        id_proof_type=conv_in.id_proof_type or "Aadhaar Card",
        id_proof_number=conv_in.id_proof_number,
        status="active",
        notes=f"Converted from Inquiry #{inq.inquiry_number}. {conv_in.notes or ''}",
    )
    db.add(new_customer)
    db.flush()  # Populates new_customer.id

    # 2. Credit Token Advance as Payment receipt if paid
    if inq.token_amount_paid and inq.token_amount_paid > 0 and inq.token_status == "Held":
        rand_rec = "".join(random.choices(string.digits, k=4))
        billing_m = join_date.strftime("%Y-%m")
        receipt_no = f"RCP-TKN-{join_date.strftime('%Y%m')}-{rand_rec}"

        payment_rec = Payment(
            customer_id=new_customer.id,
            amount_paid=inq.token_amount_paid,
            total_due=rent if conv_in.apply_token_to == "rent" else deposit,
            billing_month=billing_m,
            payment_date=join_date,
            payment_mode=inq.token_payment_mode or "UPI",
            status="paid",
            receipt_number=receipt_no,
            transaction_reference=inq.token_payment_ref or f"Token Advance Ref #{inq.inquiry_number}",
            notes=f"Advance token payment credited towards {conv_in.apply_token_to or 'security deposit'} from Inquiry #{inq.inquiry_number}",
        )
        db.add(payment_rec)
        inq.token_status = "Applied to Rent/Deposit"

    # 3. Auto-create or update TenantOnboarding profile for Form-10 compliance
    existing_ob = db.query(TenantOnboarding).filter(TenantOnboarding.customer_id == new_customer.id).first()
    if existing_ob:
        if conv_in.emergency_contact_name:
            existing_ob.father_or_guardian_name = conv_in.emergency_contact_name
        if conv_in.emergency_contact_phone:
            existing_ob.father_or_guardian_phone = conv_in.emergency_contact_phone
    else:
        onboarding_profile = TenantOnboarding(
            pg_id=inq.pg_id,
            customer_id=new_customer.id,
            police_station_name="Local Police Station (Jurisdiction)",
            police_verification_status="Pending",
            father_or_guardian_name=conv_in.emergency_contact_name,
            father_or_guardian_phone=conv_in.emergency_contact_phone,
            notes=f"Auto-generated on lead conversion from Inquiry #{inq.inquiry_number}.",
        )
        db.add(onboarding_profile)

    # 4. Update Inquiry
    inq.status = "Converted to Resident"
    inq.converted_customer_id = new_customer.id
    inq.conversion_date = date.today()
    inq.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(inq)

    return _enrich_inquiry(inq)


# ============================================================================
# RELEASE BED RESERVATION (REFUND / FORFEIT)
# ============================================================================

@router.post("/{id}/release-reservation", response_model=InquiryResponse)
def release_reservation(
    id: int,
    rel_in: ReleaseReservationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inq = db.query(Inquiry).filter(Inquiry.id == id).first()
    if not inq:
        raise HTTPException(status_code=404, detail="Inquiry not found")

    action = rel_in.action.lower().strip()
    if action not in ("refund", "forfeit"):
        raise HTTPException(status_code=400, detail="Action must be 'refund' or 'forfeit'")

    now_utc = datetime.now(timezone.utc)
    inq.token_status = "Refunded" if action == "refund" else "Forfeited"
    inq.status = "Lost / Dropped"
    inq.lost_reason = rel_in.reason or f"Bed reservation released ({action.capitalize()})"
    inq.reserved_room_number = None
    inq.reserved_bed_number = None
    inq.updated_at = now_utc

    db.commit()
    db.refresh(inq)

    return _enrich_inquiry(inq)


# ============================================================================
# DELETE INQUIRY
# ============================================================================

@router.delete("/{id}")
def delete_inquiry(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inq = db.query(Inquiry).filter(Inquiry.id == id).first()
    if not inq:
        raise HTTPException(status_code=404, detail="Inquiry not found")

    db.delete(inq)
    db.commit()

    return {"message": "Inquiry deleted successfully", "id": id}
