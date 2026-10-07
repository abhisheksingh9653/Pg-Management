"""
Rental Agreement, E-Signatures, Stamp Duty & Document Vault Router
Provides legally binding 11-month agreement generation, dual-party e-signatures,
SHA-256 seal verification, 1-click renewals, and tenant document vault.
"""

import csv
import io
from datetime import datetime, date, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.agreement import RentalAgreement, TenantDocument, compute_digital_seal, generate_agreement_number
from app.models.customer import Customer
from app.models.pg import PG
from app.models.user import User
from app.schemas.agreement import (
    AgreementCreate,
    AgreementRenewRequest,
    AgreementResponse,
    AgreementSignRequest,
    AgreementStatsResponse,
    AgreementUpdate,
    PrintableAgreementResponse,
    TenantDocumentCreate,
    TenantDocumentResponse,
    TenantDocumentVerifyRequest,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/agreements", tags=["Rental Agreements & Document Vault"])
docs_router = APIRouter(prefix="/documents", tags=["Tenant Document Vault"])


def _calculate_eleven_months(start_d: date) -> date:
    """Calculates standard 11-month tenure (start_date + 11 months minus 1 day)."""
    # 11 months in days is approximately 334 days
    month = start_d.month + 11
    year = start_d.year + (month - 1) // 12
    month = (month - 1) % 12 + 1
    day = min(start_d.day, 28)
    try:
        calculated = date(year, month, day) - timedelta(days=1)
        return calculated
    except Exception:
        return start_d + timedelta(days=334)


def _enrich_agreement(agr: RentalAgreement) -> AgreementResponse:
    today = date.today()
    days_left = (agr.end_date - today).days if agr.end_date else None
    is_executed = (agr.status == "Fully Executed")

    pg_name = agr.pg.name if agr.pg else None
    c_name = agr.customer.name if agr.customer else None
    c_phone = agr.customer.phone if agr.customer else None
    c_email = agr.customer.email if agr.customer else None

    return AgreementResponse(
        id=agr.id,
        agreement_number=agr.agreement_number,
        pg_id=agr.pg_id,
        pg_name=pg_name,
        customer_id=agr.customer_id,
        customer_name=c_name,
        customer_phone=c_phone,
        customer_email=c_email,
        room_number=agr.room_number,
        bed_number=agr.bed_number,
        start_date=agr.start_date,
        end_date=agr.end_date,
        tenure_months=11,
        lock_in_period_months=agr.lock_in_period_months,
        notice_period_days=agr.notice_period_days,
        monthly_rent=agr.monthly_rent,
        security_deposit=agr.security_deposit,
        maintenance_charges=agr.maintenance_charges,
        utility_terms=agr.utility_terms,
        house_rules=agr.house_rules,
        status=agr.status,
        e_stamp_number=agr.e_stamp_number,
        e_stamp_amount=agr.e_stamp_amount,
        manager_signed_at=agr.manager_signed_at,
        manager_signatory_name=agr.manager_signatory_name,
        resident_signed_at=agr.resident_signed_at,
        resident_signatory_name=agr.resident_signatory_name,
        resident_signature_ip=agr.resident_signature_ip,
        digital_seal_hash=agr.digital_seal_hash,
        is_fully_executed=is_executed,
        days_until_expiry=days_left,
        renewal_parent_id=agr.renewal_parent_id,
        notes=agr.notes,
        created_at=agr.created_at,
        updated_at=agr.updated_at,
    )


# ============================================================================
# STATS & DASHBOARD METRICS
# ============================================================================

@router.get("/stats", response_model=AgreementStatsResponse)
def get_agreement_stats(
    pg_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today = date.today()
    in_30_days = today + timedelta(days=30)

    agr_q = db.query(RentalAgreement)
    doc_q = db.query(TenantDocument)

    if pg_id:
        agr_q = agr_q.filter(RentalAgreement.pg_id == pg_id)
        doc_q = doc_q.filter(TenantDocument.pg_id == pg_id)

    agreements = agr_q.all()
    vault_count = doc_q.count()

    total = len(agreements)
    active_count = 0
    pending_sig = 0
    fully_exec = 0
    expiring_soon = 0

    for a in agreements:
        if a.status in {"Draft", "Pending Resident Signature", "Fully Executed"}:
            active_count += 1
        if a.status == "Pending Resident Signature":
            pending_sig += 1
        if a.status == "Fully Executed":
            fully_exec += 1
            if a.end_date and today <= a.end_date <= in_30_days:
                expiring_soon += 1

    return AgreementStatsResponse(
        total_agreements=total,
        active_agreements=active_count,
        pending_resident_signature=pending_sig,
        fully_executed=fully_exec,
        expiring_in_30_days=expiring_soon,
        vault_documents_count=vault_count,
        total_documents_in_vault=vault_count,
    )


# ============================================================================
# EXPORT AGREEMENTS CSV
# ============================================================================

@router.get("/export")
def export_agreements_csv(
    pg_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(RentalAgreement).options(joinedload(RentalAgreement.pg), joinedload(RentalAgreement.customer))
    if pg_id:
        query = query.filter(RentalAgreement.pg_id == pg_id)
    if status and status != "All":
        query = query.filter(RentalAgreement.status == status)

    records = query.order_by(RentalAgreement.created_at.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Agreement Ref",
        "PG Property",
        "Resident Name",
        "Mobile Phone",
        "Room No",
        "Bed",
        "Start Date",
        "End Date",
        "Monthly Rent (INR)",
        "Security Deposit (INR)",
        "Lock-in Months",
        "Notice Days",
        "Status",
        "E-Stamp Number",
        "Manager Signed At",
        "Resident Signed At",
        "SHA-256 Digital Seal",
        "Created At",
    ])

    for r in records:
        pg_name = r.pg.name if r.pg else "N/A"
        c_name = r.customer.name if r.customer else "N/A"
        c_phone = r.customer.phone if r.customer else "N/A"

        writer.writerow([
            r.agreement_number,
            pg_name,
            c_name,
            c_phone,
            r.room_number,
            r.bed_number or "Bed A",
            str(r.start_date),
            str(r.end_date),
            r.monthly_rent,
            r.security_deposit,
            r.lock_in_period_months,
            r.notice_period_days,
            r.status,
            r.e_stamp_number or "N/A",
            str(r.manager_signed_at or ""),
            str(r.resident_signed_at or ""),
            r.digital_seal_hash or "Pending Execution",
            str(r.created_at),
        ])

    csv_data = output.getvalue()
    filename = f"rental_agreements_{date.today().isoformat()}.csv"

    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ============================================================================
# LIST & FILTER AGREEMENTS
# ============================================================================

@router.get("", response_model=List[AgreementResponse])
def list_agreements(
    pg_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    customer_id: Optional[int] = Query(None),
    expiring_days: Optional[int] = Query(None),
    search: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(RentalAgreement).options(joinedload(RentalAgreement.pg), joinedload(RentalAgreement.customer))

    if pg_id:
        query = query.filter(RentalAgreement.pg_id == pg_id)

    if customer_id:
        query = query.filter(RentalAgreement.customer_id == customer_id)

    if status and status != "All":
        query = query.filter(RentalAgreement.status == status)

    if expiring_days:
        today = date.today()
        target_date = today + timedelta(days=expiring_days)
        query = query.filter(
            RentalAgreement.status == "Fully Executed",
            RentalAgreement.end_date >= today,
            RentalAgreement.end_date <= target_date,
        )

    if search:
        s_term = f"%{search.strip()}%"
        query = query.join(RentalAgreement.customer).filter(
            (RentalAgreement.agreement_number.ilike(s_term))
            | (RentalAgreement.room_number.ilike(s_term))
            | (RentalAgreement.e_stamp_number.ilike(s_term))
            | (Customer.name.ilike(s_term))
            | (Customer.phone.ilike(s_term))
        )

    records = query.order_by(RentalAgreement.created_at.desc()).all()
    return [_enrich_agreement(r) for r in records]


# ============================================================================
# CREATE NEW RENTAL AGREEMENT
# ============================================================================

@router.post("", response_model=AgreementResponse, status_code=status.HTTP_201_CREATED)
def create_agreement(
    agr_in: AgreementCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pg_obj = db.query(PG).filter(PG.id == agr_in.pg_id).first()
    if not pg_obj:
        raise HTTPException(status_code=404, detail="PG property not found")

    cust_obj = db.query(Customer).filter(Customer.id == agr_in.customer_id).first()
    if not cust_obj:
        raise HTTPException(status_code=404, detail="Customer not found")

    end_d = agr_in.end_date or _calculate_eleven_months(agr_in.start_date)

    now_utc = datetime.now(timezone.utc)
    new_agr = RentalAgreement(
        agreement_number=generate_agreement_number(),
        pg_id=agr_in.pg_id,
        customer_id=agr_in.customer_id,
        room_number=agr_in.room_number.strip(),
        bed_number=(agr_in.bed_number or "Bed A").strip(),
        start_date=agr_in.start_date,
        end_date=end_d,
        lock_in_period_months=agr_in.lock_in_period_months,
        notice_period_days=agr_in.notice_period_days,
        monthly_rent=agr_in.monthly_rent,
        security_deposit=agr_in.security_deposit,
        maintenance_charges=agr_in.maintenance_charges,
        utility_terms=agr_in.utility_terms or "Electricity charged as per private submeter reading at Rs. 10 per kWh unit. Water and high-speed Wi-Fi included in base monthly rent.",
        house_rules=agr_in.house_rules or (
            "1. Gate closes at 11:00 PM; night-out passes required for overnight absence.\n"
            "2. Non-resident visitors permitted in common areas only between 09:00 AM and 08:00 PM.\n"
            "3. Strictly no smoking, alcohol, narcotics, or hazardous items inside premises.\n"
            "4. Maintain quiet hours between 11:00 PM and 06:00 AM."
        ),
        status="Pending Resident Signature",
        e_stamp_number=agr_in.e_stamp_number,
        e_stamp_amount=agr_in.e_stamp_amount,
        manager_signed_at=now_utc,
        manager_signatory_name=current_user.username,
        notes=agr_in.notes,
        created_at=now_utc,
        updated_at=now_utc,
    )

    db.add(new_agr)
    db.commit()
    db.refresh(new_agr)

    return _enrich_agreement(new_agr)


# ============================================================================
# GET SINGLE AGREEMENT
# ============================================================================

@router.get("/{id}", response_model=AgreementResponse)
def get_agreement(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    agr = db.query(RentalAgreement).options(joinedload(RentalAgreement.pg), joinedload(RentalAgreement.customer)).filter(RentalAgreement.id == id).first()
    if not agr:
        raise HTTPException(status_code=404, detail="Rental agreement not found")
    return _enrich_agreement(agr)


# ============================================================================
# UPDATE AGREEMENT
# ============================================================================

@router.put("/{id}", response_model=AgreementResponse)
def update_agreement(
    id: int,
    up_in: AgreementUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    agr = db.query(RentalAgreement).options(joinedload(RentalAgreement.pg), joinedload(RentalAgreement.customer)).filter(RentalAgreement.id == id).first()
    if not agr:
        raise HTTPException(status_code=404, detail="Rental agreement not found")

    if agr.status == "Fully Executed":
        raise HTTPException(status_code=400, detail="Cannot alter terms of a Fully Executed agreement.")

    update_dict = up_in.model_dump(exclude_unset=True)
    for k, v in update_dict.items():
        if v is not None:
            setattr(agr, k, v)

    agr.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(agr)
    return _enrich_agreement(agr)


# ============================================================================
# E-SIGN AGREEMENT (MANAGER OR RESIDENT)
# ============================================================================

@router.post("/{id}/sign", response_model=AgreementResponse)
def sign_agreement(
    id: int,
    sign_in: AgreementSignRequest,
    req: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    agr = db.query(RentalAgreement).options(joinedload(RentalAgreement.pg), joinedload(RentalAgreement.customer)).filter(RentalAgreement.id == id).first()
    if not agr:
        raise HTTPException(status_code=404, detail="Rental agreement not found")

    now_utc = datetime.now(timezone.utc)

    if sign_in.signatory_type == "manager":
        agr.manager_signed_at = now_utc
        agr.manager_signatory_name = sign_in.signatory_name.strip()
    elif sign_in.signatory_type == "resident":
        client_ip = req.client.host if req.client else "127.0.0.1"
        agr.resident_signed_at = now_utc
        agr.resident_signatory_name = sign_in.signatory_name.strip()
        agr.resident_signature_ip = client_ip

    # If both manager and resident have signed, execute agreement and generate digital seal
    if agr.manager_signed_at and agr.resident_signed_at:
        mgr_name = agr.manager_signatory_name or "Manager"
        res_name = agr.resident_signatory_name or agr.customer.name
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


# ============================================================================
# 1-CLICK AGREEMENT RENEWAL
# ============================================================================

@router.post("/{id}/renew", response_model=AgreementResponse, status_code=status.HTTP_201_CREATED)
def renew_agreement(
    id: int,
    renew_in: AgreementRenewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    old_agr = db.query(RentalAgreement).filter(RentalAgreement.id == id).first()
    if not old_agr:
        raise HTTPException(status_code=404, detail="Original rental agreement not found")

    new_start = renew_in.new_start_date or (old_agr.end_date + timedelta(days=1))
    new_end = renew_in.new_end_date or _calculate_eleven_months(new_start)
    new_rent = renew_in.monthly_rent if renew_in.monthly_rent is not None else (renew_in.new_monthly_rent if renew_in.new_monthly_rent is not None else old_agr.monthly_rent)
    new_deposit = renew_in.security_deposit if renew_in.security_deposit is not None else (renew_in.new_security_deposit if renew_in.new_security_deposit is not None else old_agr.security_deposit)
    new_stamp_amt = renew_in.e_stamp_amount if renew_in.e_stamp_amount is not None else old_agr.e_stamp_amount

    now_utc = datetime.now(timezone.utc)

    # Create new renewal agreement
    new_agr = RentalAgreement(
        agreement_number=generate_agreement_number(),
        pg_id=old_agr.pg_id,
        customer_id=old_agr.customer_id,
        room_number=old_agr.room_number,
        bed_number=old_agr.bed_number,
        start_date=new_start,
        end_date=new_end,
        lock_in_period_months=renew_in.lock_in_period_months or old_agr.lock_in_period_months,
        notice_period_days=renew_in.notice_period_days or old_agr.notice_period_days,
        monthly_rent=new_rent,
        security_deposit=new_deposit,
        maintenance_charges=old_agr.maintenance_charges,
        utility_terms=old_agr.utility_terms,
        house_rules=old_agr.house_rules,
        status="Pending Resident Signature",
        e_stamp_number=renew_in.e_stamp_number or old_agr.e_stamp_number,
        e_stamp_amount=new_stamp_amt,
        manager_signed_at=now_utc,
        manager_signatory_name=current_user.username,
        renewal_parent_id=old_agr.id,
        notes=renew_in.notes or f"Renewed tenure extending Agreement #{old_agr.agreement_number}",
        created_at=now_utc,
        updated_at=now_utc,
    )

    old_agr.status = "Renewed"
    old_agr.updated_at = now_utc

    db.add(new_agr)
    db.commit()
    db.refresh(new_agr)

    return _enrich_agreement(new_agr)


# ============================================================================
# PRINTABLE LEGAL AGREEMENT PREVIEW
# ============================================================================

@router.get("/{id}/printable", response_model=PrintableAgreementResponse)
def get_printable_agreement(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    agr = db.query(RentalAgreement).options(joinedload(RentalAgreement.pg), joinedload(RentalAgreement.customer)).filter(RentalAgreement.id == id).first()
    if not agr:
        raise HTTPException(status_code=404, detail="Rental agreement not found")

    pg_name = agr.pg.name if agr.pg else "PG Accommodation"
    pg_address = agr.pg.address if agr.pg else None
    mgr_name = agr.manager_signatory_name or "Authorized Property Manager"
    res_name = agr.resident_signatory_name or (agr.customer.name if agr.customer else "Resident")
    res_phone = agr.customer.phone if agr.customer else "N/A"
    res_email = agr.customer.email if agr.customer else None

    # House rules split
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
        resident_phone=res_phone,
        resident_email=res_email,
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
# DELETE AGREEMENT
# ============================================================================

@router.delete("/{id}", status_code=status.HTTP_200_OK)
def delete_agreement(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    agr = db.query(RentalAgreement).filter(RentalAgreement.id == id).first()
    if not agr:
        raise HTTPException(status_code=404, detail="Rental agreement not found")

    db.delete(agr)
    db.commit()
    return {"message": f"Rental agreement {agr.agreement_number} deleted successfully"}


# ============================================================================
# DOCUMENT VAULT ENDPOINTS (/api/documents)
# ============================================================================

@docs_router.get("", response_model=List[TenantDocumentResponse])
def list_tenant_documents(
    pg_id: Optional[int] = Query(None),
    customer_id: Optional[int] = Query(None),
    document_type: Optional[str] = Query(None),
    verification_status: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(TenantDocument).options(joinedload(TenantDocument.customer))

    if pg_id:
        query = query.filter(TenantDocument.pg_id == pg_id)

    if customer_id:
        query = query.filter(TenantDocument.customer_id == customer_id)

    if document_type and document_type != "All":
        query = query.filter(TenantDocument.document_type == document_type)

    if verification_status and verification_status != "All":
        query = query.filter(TenantDocument.verification_status == verification_status)

    docs = query.order_by(TenantDocument.created_at.desc()).all()
    results = []
    for d in docs:
        c_name = d.customer.name if d.customer else None
        results.append(TenantDocumentResponse(
            id=d.id,
            pg_id=d.pg_id,
            customer_id=d.customer_id,
            customer_name=c_name,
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
        ))
    return results


@docs_router.post("", response_model=TenantDocumentResponse, status_code=status.HTTP_201_CREATED)
def upload_tenant_document(
    doc_in: TenantDocumentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not doc_in.customer_id:
        raise HTTPException(status_code=400, detail="customer_id is required.")

    cust_obj = db.query(Customer).filter(Customer.id == doc_in.customer_id).first()
    if not cust_obj:
        raise HTTPException(status_code=404, detail="Customer not found")

    pg_id = doc_in.pg_id or cust_obj.pg_id
    now_utc = datetime.now(timezone.utc)

    new_doc = TenantDocument(
        pg_id=pg_id,
        customer_id=doc_in.customer_id,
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
        customer_name=cust_obj.name,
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


@docs_router.put("/{id}/verify", response_model=TenantDocumentResponse)
def verify_tenant_document(
    id: int,
    ver_in: TenantDocumentVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(TenantDocument).options(joinedload(TenantDocument.customer)).filter(TenantDocument.id == id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Tenant document not found")

    now_utc = datetime.now(timezone.utc)
    doc.verification_status = ver_in.verification_status
    doc.verified_by = ver_in.verified_by or current_user.username
    doc.verified_at = now_utc

    if ver_in.rejection_reason:
        doc.rejection_reason = ver_in.rejection_reason
    if ver_in.notes:
        doc.notes = ver_in.notes

    doc.updated_at = now_utc
    db.commit()
    db.refresh(doc)

    c_name = doc.customer.name if doc.customer else None
    return TenantDocumentResponse(
        id=doc.id,
        pg_id=doc.pg_id,
        customer_id=doc.customer_id,
        customer_name=c_name,
        document_type=doc.document_type,
        document_title=doc.document_title,
        document_number=doc.document_number,
        file_url=doc.file_url,
        verification_status=doc.verification_status,
        verified_by=doc.verified_by,
        verified_at=doc.verified_at,
        rejection_reason=doc.rejection_reason,
        notes=doc.notes,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@docs_router.delete("/{id}", status_code=status.HTTP_200_OK)
def delete_tenant_document(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(TenantDocument).filter(TenantDocument.id == id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Tenant document not found")

    db.delete(doc)
    db.commit()
    return {"message": "Document deleted from vault successfully"}
