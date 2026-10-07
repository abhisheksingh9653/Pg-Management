"""
Router for Resident Move-In Onboarding & Police Verification Desk
Handles official Form-10 police station submissions, tenant identification verification,
room check-in checklists, and local thana jurisdiction registers.
"""

import csv
import io
import hashlib
from datetime import datetime, date, timedelta, timezone
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session
from sqlalchemy import or_, func

from app.database import get_db
from app.models.user import User
from app.models.pg import PG
from app.models.customer import Customer
from app.models.onboarding import TenantOnboarding
from app.schemas.onboarding import (
    OnboardingCreate,
    OnboardingUpdate,
    OnboardingStatusUpdate,
    OnboardingResponse,
    OnboardingStatsResponse,
    PoliceFormResponse,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/onboarding", tags=["Tenant Move-In Onboarding & Police Verification"])


# ============================================================================
# HELPER SERIALIZER
# ============================================================================

def serialize_onboarding(record: TenantOnboarding) -> OnboardingResponse:
    cust = record.customer
    pg_obj = record.pg

    today_val = date.today()
    joining_date = cust.joining_date if cust and cust.joining_date else (record.checkin_date or today_val)
    days_since_joining = (today_val - joining_date).days if joining_date else 0
    if days_since_joining < 0:
        days_since_joining = 0

    is_overdue = bool(record.police_verification_status == "Pending" and days_since_joining > 7)

    return OnboardingResponse(
        id=record.id,
        pg_id=record.pg_id,
        pg_name=pg_obj.name if pg_obj else "Unknown Property",
        pg_address=pg_obj.address if pg_obj else "Property Address",
        customer_id=record.customer_id,
        customer_name=cust.name if cust else "Unknown Resident",
        customer_phone=cust.phone if cust else None,
        customer_email=cust.email if cust else None,
        customer_room=cust.room_no if cust else None,
        customer_bed=cust.bed_no if cust else None,
        joining_date=joining_date,
        id_proof_type=cust.id_proof_type if cust else "Aadhaar Card",
        id_proof_number=cust.id_proof_number if cust else None,
        police_station_name=record.police_station_name or "Local Police Station (Jurisdiction)",
        police_verification_status=record.police_verification_status or "Pending",
        submission_date=record.submission_date,
        verification_date=record.verification_date,
        acknowledgment_number=record.acknowledgment_number,
        permanent_address=record.permanent_address or (cust.address if cust else None),
        father_or_guardian_name=record.father_or_guardian_name or (cust.emergency_contact_name if cust else None),
        father_or_guardian_phone=record.father_or_guardian_phone or (cust.emergency_contact_phone if cust else None),
        occupation_type=record.occupation_type or "Corporate Employee",
        workplace_or_college=record.workplace_or_college,
        work_id_or_student_id=record.work_id_or_student_id,
        id_document_verified=record.id_document_verified,
        police_form_generated=record.police_form_generated,
        checkin_checklist=record.checkin_checklist,
        checkin_date=record.checkin_date or joining_date,
        checkin_by=record.checkin_by or "Operations Staff",
        notes=record.notes,
        is_overdue=is_overdue,
        days_since_joining=days_since_joining,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


# ============================================================================
# STATS & METRICS
# ============================================================================

@router.get("/stats", response_model=OnboardingStatsResponse)
def get_onboarding_stats(
    pg_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns high-level statistics for resident onboarding and police verification compliance.
    """
    # Query active customers
    cust_q = db.query(Customer).filter(Customer.status.in_(["active", "Active"]))
    if pg_id:
        cust_q = cust_q.filter(Customer.pg_id == pg_id)
    active_customers = cust_q.all()
    total_active = len(active_customers)

    # Query existing onboarding records
    onboard_q = db.query(TenantOnboarding)
    if pg_id:
        onboard_q = onboard_q.filter(TenantOnboarding.pg_id == pg_id)
    records = onboard_q.all()

    verified_count = len([r for r in records if r.police_verification_status == "Verified / Stamped"])
    submitted_count = len([r for r in records if r.police_verification_status == "Submitted to Police"])

    # Overdue check (> 7 days since checkin/joining without police submission)
    today_val = date.today()
    overdue_count = 0
    record_map = {r.customer_id: r for r in records}

    for c in active_customers:
        rec = record_map.get(c.id)
        status_val = rec.police_verification_status if rec else "Pending"
        if status_val == "Pending":
            j_date = c.joining_date or (rec.checkin_date if rec else today_val)
            days = (today_val - j_date).days if j_date else 0
            if days > 7:
                overdue_count += 1

    pending_count = total_active - (verified_count + submitted_count)
    if pending_count < 0:
        pending_count = 0

    compliance_pct = round((verified_count / total_active * 100), 1) if total_active > 0 else 0.0

    return OnboardingStatsResponse(
        total_active_residents=total_active,
        verified_count=verified_count,
        submitted_count=submitted_count,
        pending_verification=pending_count,
        overdue_submissions=overdue_count,
        compliance_percentage=compliance_pct,
    )


# ============================================================================
# EXPORT REGISTER (STATIC PATH BEFORE ID)
# ============================================================================

@router.get("/export")
def export_police_verification_csv(
    pg_id: Optional[int] = None,
    status: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Exports downloadable CSV Police Verification & Move-In Register for local thana/police station.
    """
    q = db.query(TenantOnboarding).join(Customer)
    if pg_id:
        q = q.filter(TenantOnboarding.pg_id == pg_id)
    if status and status != "All":
        q = q.filter(TenantOnboarding.police_verification_status == status)

    records = q.all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "S.No",
        "Resident Name",
        "Mobile Number",
        "Room No",
        "Bed No",
        "PG Property",
        "Permanent Address",
        "Father / Guardian Name",
        "Guardian Phone",
        "ID Proof Type",
        "ID Proof Number",
        "Occupation",
        "Workplace / College",
        "Police Station Jurisdiction",
        "Verification Status",
        "Ack Reference Number",
        "Submission Date",
        "Verification Date",
        "Move-In Check-In Date",
    ])

    for i, r in enumerate(records, start=1):
        c = r.customer
        pg_obj = r.pg
        writer.writerow([
            i,
            c.name if c else "N/A",
            c.phone if c else "N/A",
            c.room_no if c else "N/A",
            c.bed_no if c else "-",
            pg_obj.name if pg_obj else "N/A",
            r.permanent_address or (c.address if c else ""),
            r.father_or_guardian_name or (c.emergency_contact_name if c else ""),
            r.father_or_guardian_phone or (c.emergency_contact_phone if c else ""),
            c.id_proof_type if c else "Aadhaar Card",
            c.id_proof_number if c else "",
            r.occupation_type or "",
            r.workplace_or_college or "",
            r.police_station_name or "",
            r.police_verification_status,
            r.acknowledgment_number or "N/A",
            str(r.submission_date) if r.submission_date else "",
            str(r.verification_date) if r.verification_date else "",
            str(r.checkin_date or (c.joining_date if c else "")),
        ])

    csv_data = output.getvalue()
    filename = f"police_verification_register_{date.today().isoformat()}.csv"

    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ============================================================================
# LIST & AUTO-SYNC
# ============================================================================

@router.get("", response_model=List[OnboardingResponse])
def list_onboarding_records(
    pg_id: Optional[int] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lists tenant onboarding records. Automatically synchronizes active residents
    into the verification table if not already present.
    """
    # Auto-sync active residents into onboarding table if missing
    active_cust_q = db.query(Customer).filter(Customer.status.in_(["active", "Active"]))
    if pg_id:
        active_cust_q = active_cust_q.filter(Customer.pg_id == pg_id)
    active_customers = active_cust_q.all()

    existing_onboard_cust_ids = set(
        cid for (cid,) in db.query(TenantOnboarding.customer_id).all()
    )

    created_any = False
    for cust in active_customers:
        if cust.id not in existing_onboard_cust_ids:
            new_rec = TenantOnboarding(
                pg_id=cust.pg_id,
                customer_id=cust.id,
                police_station_name="Local Police Station (Jurisdiction)",
                police_verification_status="Pending",
                permanent_address=cust.address,
                father_or_guardian_name=cust.emergency_contact_name,
                father_or_guardian_phone=cust.emergency_contact_phone,
                occupation_type="Corporate Employee",
                checkin_date=cust.joining_date,
                checkin_checklist="Room keys handed over, inventory inspection completed",
                id_document_verified=bool(cust.id_proof_number),
            )
            db.add(new_rec)
            created_any = True

    if created_any:
        db.commit()

    # Query records
    q = db.query(TenantOnboarding).join(Customer)
    if pg_id:
        q = q.filter(TenantOnboarding.pg_id == pg_id)
    if status and status != "All":
        q = q.filter(TenantOnboarding.police_verification_status == status)

    if search:
        s_term = f"%{search}%".lower()
        q = q.filter(
            or_(
                func.lower(Customer.name).like(s_term),
                func.lower(Customer.phone).like(s_term),
                func.lower(Customer.room_no).like(s_term),
                func.lower(TenantOnboarding.police_station_name).like(s_term),
                func.lower(TenantOnboarding.acknowledgment_number).like(s_term),
                func.lower(TenantOnboarding.permanent_address).like(s_term),
            )
        )

    # Order by status priority (Pending first, then Submitted, then Verified)
    q = q.order_by(
        TenantOnboarding.police_verification_status.desc(),
        Customer.joining_date.desc(),
    )

    records = q.offset(offset).limit(limit).all()
    return [serialize_onboarding(r) for r in records]


# ============================================================================
# CREATE / INITIALIZE
# ============================================================================

@router.post("", response_model=OnboardingResponse, status_code=status.HTTP_201_CREATED)
def create_or_init_onboarding(
    payload: OnboardingCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Initializes or updates an onboarding record for a resident.
    """
    cust = db.query(Customer).filter(Customer.id == payload.customer_id).first()
    if not cust:
        raise HTTPException(status_code=404, detail="Resident customer not found")

    existing = db.query(TenantOnboarding).filter(TenantOnboarding.customer_id == payload.customer_id).first()
    if existing:
        # Update existing
        for field, val in payload.model_dump(exclude_unset=True).items():
            setattr(existing, field, val)
        db.commit()
        db.refresh(existing)
        return serialize_onboarding(existing)

    record = TenantOnboarding(
        pg_id=payload.pg_id,
        customer_id=payload.customer_id,
        police_station_name=payload.police_station_name,
        police_verification_status="Pending",
        permanent_address=payload.permanent_address or cust.address,
        father_or_guardian_name=payload.father_or_guardian_name or cust.emergency_contact_name,
        father_or_guardian_phone=payload.father_or_guardian_phone or cust.emergency_contact_phone,
        occupation_type=payload.occupation_type,
        workplace_or_college=payload.workplace_or_college,
        work_id_or_student_id=payload.work_id_or_student_id,
        checkin_checklist=payload.checkin_checklist,
        checkin_date=payload.checkin_date or cust.joining_date or date.today(),
        checkin_by=payload.checkin_by,
        notes=payload.notes,
        id_document_verified=bool(cust.id_proof_number),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return serialize_onboarding(record)


# ============================================================================
# DETAIL, UPDATE, STATUS TRANSITION & DELETE
# ============================================================================

@router.get("/{id}", response_model=OnboardingResponse)
def get_onboarding_detail(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = db.query(TenantOnboarding).filter(TenantOnboarding.id == id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Onboarding record not found")
    return serialize_onboarding(record)


@router.put("/{id}", response_model=OnboardingResponse)
def update_onboarding_record(
    id: int,
    payload: OnboardingUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = db.query(TenantOnboarding).filter(TenantOnboarding.id == id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Onboarding record not found")

    data = payload.model_dump(exclude_unset=True)
    for field, val in data.items():
        setattr(record, field, val)

    db.commit()
    db.refresh(record)
    return serialize_onboarding(record)


@router.put("/{id}/status", response_model=OnboardingResponse)
def update_police_verification_status(
    id: int,
    payload: OnboardingStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Updates police verification status: e.g. Submitted to Police, Verified / Stamped.
    """
    record = db.query(TenantOnboarding).filter(TenantOnboarding.id == id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Onboarding record not found")

    record.police_verification_status = payload.police_verification_status
    if payload.acknowledgment_number:
        record.acknowledgment_number = payload.acknowledgment_number

    if payload.police_verification_status == "Submitted to Police":
        record.submission_date = payload.submission_date or date.today()
    elif payload.police_verification_status == "Verified / Stamped":
        record.verification_date = payload.verification_date or date.today()
        if not record.submission_date:
            record.submission_date = date.today()

    if payload.notes:
        record.notes = payload.notes

    db.commit()
    db.refresh(record)
    return serialize_onboarding(record)


@router.get("/{id}/police-form", response_model=PoliceFormResponse)
def get_printable_police_form(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Generates structured Form-10 Police Verification Sheet data with SHA-256 legal compliance seal.
    """
    record = db.query(TenantOnboarding).filter(TenantOnboarding.id == id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Onboarding record not found")

    cust = record.customer
    pg_obj = record.pg

    record.police_form_generated = True
    db.commit()

    raw_signature = f"{cust.id}:{cust.name}:{cust.phone}:{record.police_station_name}:{record.checkin_date}:{date.today().isoformat()}"
    compliance_hash = hashlib.sha256(raw_signature.encode()).hexdigest()[:16].upper()

    declaration_text = (
        f"I, {cust.name}, hereby declare that all particulars furnished herein regarding my identity, "
        f"permanent residence, and occupation are true, correct, and verifiable. I understand that any false "
        f"statement will make me liable for police action under the applicable Indian Penal Code / BNSS provisions. "
        f"I also confirm occupying room {cust.room_no} at {pg_obj.name} under lawful license."
    )

    return PoliceFormResponse(
        onboarding_id=record.id,
        resident_name=cust.name if cust else "Resident",
        resident_phone=cust.phone if cust else "",
        resident_email=cust.email if cust else None,
        room_number=cust.room_no if cust else "N/A",
        bed_number=cust.bed_no if cust else "Single",
        joining_date=str(cust.joining_date or record.checkin_date or date.today()),
        permanent_address=record.permanent_address or (cust.address if cust else "Address on Record"),
        father_or_guardian_name=record.father_or_guardian_name or (cust.emergency_contact_name if cust else "Guardian"),
        father_or_guardian_phone=record.father_or_guardian_phone or (cust.emergency_contact_phone if cust else ""),
        occupation=record.occupation_type or "Corporate Employee",
        workplace_or_institution=record.workplace_or_college or "Workplace on Record",
        work_or_student_id=record.work_id_or_student_id or "Not Provided",
        id_proof_type=cust.id_proof_type if cust else "Aadhaar Card",
        id_proof_number=cust.id_proof_number if cust else "Verified",
        pg_property_name=pg_obj.name if pg_obj else "PG Property",
        pg_property_address=pg_obj.address if pg_obj else "Property Address",
        police_jurisdiction_thana=record.police_station_name or "Local Police Station",
        verification_status=record.police_verification_status,
        acknowledgment_number=record.acknowledgment_number,
        declaration_text=declaration_text,
        digital_compliance_hash=compliance_hash,
    )


@router.delete("/{id}")
def delete_onboarding_record(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = db.query(TenantOnboarding).filter(TenantOnboarding.id == id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Onboarding record not found")

    db.delete(record)
    db.commit()
    return {"message": "Onboarding record deleted successfully", "id": id}
