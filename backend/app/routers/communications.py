import os
import re
import urllib.parse
from datetime import date, datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.communication import CommunicationLog
from app.models.customer import Customer
from app.models.payment import Payment
from app.models.pg import PG
from app.models.user import User
from app.schemas.communication import (
    BatchDispatchResponse,
    CommunicationLogResponse,
    CommunicationsStatsResponse,
    ReminderCandidate,
    SendBatchRemindersRequest,
    SendSingleReminderRequest,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/communications", tags=["Communications & Reminders"])


def format_whatsapp_phone(phone_str: str) -> str:
    """Cleans and standardizes phone number for WhatsApp wa.me links (defaults to India 91 prefix)."""
    digits = re.sub(r"\D", "", phone_str or "")
    if len(digits) == 10:
        return f"91{digits}"
    elif len(digits) == 12 and digits.startswith("91"):
        return digits
    return digits or "919999999999"


def build_whatsapp_url(phone: str, text: str) -> str:
    clean_phone = format_whatsapp_phone(phone)
    encoded = urllib.parse.quote(text)
    return f"https://wa.me/{clean_phone}?text={encoded}"


def to_communication_log_response(log: CommunicationLog) -> CommunicationLogResponse:
    return CommunicationLogResponse(
        id=log.id,
        user_id=log.user_id,
        pg_id=log.pg_id,
        pg_name=log.pg.name if log.pg else None,
        customer_id=log.customer_id,
        recipient_name=log.recipient_name,
        recipient_phone=log.recipient_phone,
        recipient_email=log.recipient_email,
        message_type=log.message_type,
        channel=log.channel,
        subject=log.subject,
        message_body=log.message_body,
        whatsapp_url=log.whatsapp_url,
        status=log.status,
        sent_at=log.sent_at,
        error_message=log.error_message,
        notes=log.notes,
    )


def generate_rent_reminder_text(
    name: str,
    pg_name: str,
    room_no: str,
    bed_no: Optional[str],
    monthly_rent: float,
    balance_due: float,
    billing_month: str,
    is_overdue: bool = False,
    days_overdue: int = 0,
) -> str:
    bed_str = f", {bed_no}" if bed_no else ""
    try:
        dt = datetime.strptime(billing_month, "%Y-%m")
        month_label = dt.strftime("%B %Y")
    except Exception:
        month_label = billing_month

    if is_overdue:
        return (
            f"⚠️ *URGENT: OVERDUE RENT PAYMENT NOTICE*\n\n"
            f"Dear {name},\n\n"
            f"Your monthly rent for *{month_label}* at *{pg_name}* is *{days_overdue} days OVERDUE*.\n\n"
            f"🏠 *Room & Bed:* Room {room_no}{bed_str}\n"
            f"💰 *Pending Balance:* *Rs. {balance_due:,.2f}*\n"
            f"🚨 *Status:* Critical Overdue\n\n"
            f"Please clear the outstanding amount immediately via UPI or reception to prevent disruption in services.\n"
            f"If you have already paid, kindly reply with your payment screenshot.\n\n"
            f"— *Management, {pg_name}*"
        )
    else:
        return (
            f"🔔 *RENT PAYMENT REMINDER*\n\n"
            f"Dear {name},\n\n"
            f"Greetings from *{pg_name}*!\n"
            f"This is a friendly reminder that your monthly rent for *{month_label}* is due.\n\n"
            f"🏠 *Room & Bed:* Room {room_no}{bed_str}\n"
            f"💰 *Total Rent:* Rs. {monthly_rent:,.2f}\n"
            f"💳 *Amount Due:* *Rs. {balance_due:,.2f}*\n"
            f"📅 *Due Date:* 5th of this month\n\n"
            f"Kindly complete your payment at your earliest convenience using UPI, NetBanking, or cash.\n"
            f"You can also track your receipts anytime in your Resident Self-Service Portal.\n\n"
            f"Thank you!\n"
            f"— *Management, {pg_name}*"
        )


def generate_welcome_kit_text(customer: Customer, pg: PG) -> str:
    bed_str = f", {customer.bed_no}" if customer.bed_no else ""
    joining_str = customer.joining_date.strftime("%d-%b-%Y") if customer.joining_date else "Today"
    pin_str = customer.portal_pin if customer.portal_pin else customer.phone[-4:]

    return (
        f"🎉 *WELCOME TO {pg.name}!* 🎉\n\n"
        f"Dear {customer.name},\n\n"
        f"We are thrilled to welcome you to our PG accommodation! Here are your official onboarding and room allocation details:\n\n"
        f"🏠 *Property:* {pg.name}\n"
        f"📍 *Address:* {pg.address or 'Prime Location'}, {pg.city}\n"
        f"🛏️ *Room & Bed:* Room {customer.room_no}{bed_str}\n"
        f"💰 *Monthly Rent:* Rs. {customer.monthly_rent:,.2f}\n"
        f"🔐 *Security Deposit:* Rs. {customer.security_deposit:,.2f}\n"
        f"📅 *Check-in Date:* {joining_str}\n\n"
        f"🌐 *Resident Self-Service Portal:*\n"
        f"URL: http://127.0.0.1:5500/tenant.html\n"
        f"📱 *Login Phone:* `{customer.phone}`\n"
        f"🔑 *Default PIN:* `{pin_str}`\n\n"
        f"You can view your rent dues, download receipts, and raise maintenance complaints directly in your portal.\n"
        f"Have a wonderful and comfortable stay!\n\n"
        f"— *Management, {pg.name}*\n"
        f"📞 *Contact:* {pg.contact_number or 'Front Desk'}"
    )


@router.get("/stats", response_model=CommunicationsStatsResponse)
def get_communications_stats(
    billing_month: Optional[str] = Query(None, description="Month in YYYY-MM format"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns high-level communications and reminders metrics.
    """
    target_month = billing_month.strip() if billing_month and billing_month.strip() else datetime.now().strftime("%Y-%m")
    today = date.today()

    # 1. Total dispatches
    total_dispatches = (
        db.query(CommunicationLog)
        .filter(CommunicationLog.user_id == current_user.id)
        .count()
    )

    # 2. Dispatches this month
    start_of_month = datetime(today.year, today.month, 1, tzinfo=timezone.utc)
    month_dispatches = (
        db.query(CommunicationLog)
        .filter(CommunicationLog.user_id == current_user.id, CommunicationLog.sent_at >= start_of_month)
        .count()
    )

    # 3. Rent reminders sent
    rent_reminders_count = (
        db.query(CommunicationLog)
        .filter(
            CommunicationLog.user_id == current_user.id,
            CommunicationLog.message_type.in_(["rent_reminder", "overdue_notice"]),
        )
        .count()
    )

    # 4. Pending dues & overdue candidates
    active_customers = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id, Customer.status == "active")
        .all()
    )

    pending_count = 0
    overdue_count = 0

    for c in active_customers:
        paid = (
            db.query(func.sum(Payment.amount_paid))
            .filter(Payment.customer_id == c.id, Payment.billing_month == target_month)
            .scalar()
            or 0.0
        )
        balance = c.monthly_rent - paid
        if balance > 0:
            pending_count += 1
            if today.day > 5:
                overdue_count += 1

    last_dispatch = (
        db.query(CommunicationLog.sent_at)
        .filter(CommunicationLog.user_id == current_user.id)
        .order_by(CommunicationLog.sent_at.desc())
        .first()
    )

    return CommunicationsStatsResponse(
        total_dispatches=total_dispatches,
        dispatches_this_month=month_dispatches,
        rent_reminders_sent=rent_reminders_count,
        pending_dues_candidates=pending_count,
        critical_overdue_candidates=overdue_count,
        last_dispatch_time=last_dispatch[0] if last_dispatch else None,
    )


@router.get("/due-candidates", response_model=List[ReminderCandidate])
def list_reminder_candidates(
    pg_id: Optional[int] = Query(None, description="Filter by property ID"),
    billing_month: Optional[str] = Query(None, description="Month in YYYY-MM format"),
    filter_type: Optional[str] = Query("all_dues", description="all_dues, overdue_only, due_soon"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Evaluates all active residents to identify rent due reminder candidates.
    Generates pre-formatted WhatsApp URLs and message previews.
    """
    target_month = billing_month.strip() if billing_month and billing_month.strip() else datetime.now().strftime("%Y-%m")
    today = date.today()

    query = (
        db.query(Customer, PG.name.label("pg_name"))
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id, Customer.status == "active")
    )
    if pg_id is not None:
        query = query.filter(Customer.pg_id == pg_id)

    customers_with_pg = query.all()
    candidates = []

    for cust, pg_name in customers_with_pg:
        paid_amount = (
            db.query(func.sum(Payment.amount_paid))
            .filter(Payment.customer_id == cust.id, Payment.billing_month == target_month)
            .scalar()
            or 0.0
        )
        balance = cust.monthly_rent - paid_amount
        if balance <= 0:
            continue

        # Status determination
        is_overdue = today.day > 5
        days_overdue = today.day - 5 if is_overdue else 0
        if is_overdue:
            st = "overdue"
        elif today.day == 5:
            st = "due_today"
        else:
            st = "due_soon"

        # Filter check
        if filter_type == "overdue_only" and not is_overdue:
            continue
        elif filter_type == "due_soon" and is_overdue:
            continue

        # Find last reminder sent
        last_log = (
            db.query(CommunicationLog)
            .filter(
                CommunicationLog.customer_id == cust.id,
                CommunicationLog.message_type.in_(["rent_reminder", "overdue_notice"]),
            )
            .order_by(CommunicationLog.sent_at.desc())
            .first()
        )

        msg_body = generate_rent_reminder_text(
            name=cust.name,
            pg_name=pg_name,
            room_no=cust.room_no,
            bed_no=cust.bed_no,
            monthly_rent=cust.monthly_rent,
            balance_due=balance,
            billing_month=target_month,
            is_overdue=is_overdue,
            days_overdue=days_overdue,
        )

        wa_url = build_whatsapp_url(cust.phone, msg_body)

        candidates.append(
            ReminderCandidate(
                customer_id=cust.id,
                pg_id=cust.pg_id,
                pg_name=pg_name,
                name=cust.name,
                phone=cust.phone,
                email=cust.email,
                room_no=cust.room_no,
                bed_no=cust.bed_no,
                monthly_rent=cust.monthly_rent,
                paid_amount=round(paid_amount, 2),
                balance_due=round(balance, 2),
                billing_month=target_month,
                due_date=f"05-{target_month}",
                status=st,
                days_overdue=days_overdue,
                last_reminded_at=last_log.sent_at if last_log else None,
                suggested_whatsapp_url=wa_url,
                preview_message=msg_body,
            )
        )

    return candidates


@router.post("/send", response_model=CommunicationLogResponse, status_code=status.HTTP_201_CREATED)
def send_single_communication(
    payload: SendSingleReminderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Sends or records an individual reminder/receipt/welcome kit dispatch.
    """
    cust = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(Customer.id == payload.customer_id, PG.owner_id == current_user.id)
        .first()
    )
    if not cust:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resident not found.")

    pg = cust.pg
    target_month = payload.billing_month.strip() if payload.billing_month and payload.billing_month.strip() else datetime.now().strftime("%Y-%m")
    today = date.today()

    # Calculate balance
    paid_amount = (
        db.query(func.sum(Payment.amount_paid))
        .filter(Payment.customer_id == cust.id, Payment.billing_month == target_month)
        .scalar()
        or 0.0
    )
    balance = cust.monthly_rent - paid_amount

    # Build message body
    if payload.custom_message and payload.custom_message.strip():
        body = payload.custom_message.strip()
        subj = "Message from PG Management"
    elif payload.message_type == "welcome_kit":
        body = generate_welcome_kit_text(cust, pg)
        subj = f"Welcome to {pg.name} - Onboarding & Room Allocation"
    elif payload.message_type == "overdue_notice" or (payload.message_type == "rent_reminder" and today.day > 5):
        days_overdue = max(1, today.day - 5)
        body = generate_rent_reminder_text(
            name=cust.name,
            pg_name=pg.name,
            room_no=cust.room_no,
            bed_no=cust.bed_no,
            monthly_rent=cust.monthly_rent,
            balance_due=max(0.0, balance),
            billing_month=target_month,
            is_overdue=True,
            days_overdue=days_overdue,
        )
        subj = f"Urgent: Overdue Rent Notice - {pg.name}"
    elif payload.message_type == "payment_receipt":
        body = (
            f"✅ *PAYMENT RECEIPT*\n\n"
            f"Dear {cust.name},\n\n"
            f"Thank you for your rent payment for *{target_month}* at *{pg.name}*.\n"
            f"Amount Paid: Rs. {paid_amount:,.2f}\n"
            f"Remaining Balance: Rs. {max(0.0, balance):,.2f}\n\n"
            f"— *Management, {pg.name}*"
        )
        subj = f"Payment Receipt - {pg.name}"
    else:
        body = generate_rent_reminder_text(
            name=cust.name,
            pg_name=pg.name,
            room_no=cust.room_no,
            bed_no=cust.bed_no,
            monthly_rent=cust.monthly_rent,
            balance_due=max(0.0, balance),
            billing_month=target_month,
            is_overdue=False,
        )
        subj = f"Rent Payment Reminder - {pg.name}"

    wa_url = build_whatsapp_url(cust.phone, body)

    log_entry = CommunicationLog(
        user_id=current_user.id,
        pg_id=cust.pg_id,
        customer_id=cust.id,
        recipient_name=cust.name,
        recipient_phone=cust.phone,
        recipient_email=cust.email,
        message_type=payload.message_type,
        channel=payload.channel,
        subject=subj,
        message_body=body,
        whatsapp_url=wa_url,
        status="sent",
        sent_at=datetime.now(timezone.utc),
        notes=f"Dispatched via {payload.channel}",
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)

    return to_communication_log_response(log_entry)


@router.post("/batch-reminders", response_model=BatchDispatchResponse, status_code=status.HTTP_201_CREATED)
def send_batch_reminders(
    payload: SendBatchRemindersRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Automated Batch Reminder Generator:
    Identifies all unpaid/partially-paid residents, auto-generates personalized messages,
    saves dispatch history, and returns clickable WhatsApp direct links.
    """
    target_month = payload.billing_month.strip() if payload.billing_month and payload.billing_month.strip() else datetime.now().strftime("%Y-%m")
    today = date.today()

    query = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id, Customer.status == "active")
    )
    if payload.pg_id is not None:
        query = query.filter(Customer.pg_id == payload.pg_id)

    customers = query.all()
    created_logs = []

    for cust in customers:
        paid = (
            db.query(func.sum(Payment.amount_paid))
            .filter(Payment.customer_id == cust.id, Payment.billing_month == target_month)
            .scalar()
            or 0.0
        )
        balance = cust.monthly_rent - paid
        if balance <= 0:
            continue

        is_overdue = today.day > 5
        days_overdue = today.day - 5 if is_overdue else 0

        if payload.filter_type == "overdue_only" and not is_overdue:
            continue
        elif payload.filter_type == "due_soon" and is_overdue:
            continue

        m_type = "overdue_notice" if is_overdue else "rent_reminder"
        body = generate_rent_reminder_text(
            name=cust.name,
            pg_name=cust.pg.name if cust.pg else "PG",
            room_no=cust.room_no,
            bed_no=cust.bed_no,
            monthly_rent=cust.monthly_rent,
            balance_due=balance,
            billing_month=target_month,
            is_overdue=is_overdue,
            days_overdue=days_overdue,
        )
        wa_url = build_whatsapp_url(cust.phone, body)
        subj = f"Rent Reminder - {cust.pg.name if cust.pg else 'PG'}"

        log = CommunicationLog(
            user_id=current_user.id,
            pg_id=cust.pg_id,
            customer_id=cust.id,
            recipient_name=cust.name,
            recipient_phone=cust.phone,
            recipient_email=cust.email,
            message_type=m_type,
            channel=payload.channel,
            subject=subj,
            message_body=body,
            whatsapp_url=wa_url,
            status="sent",
            sent_at=datetime.now(timezone.utc),
            notes=f"Batch dispatch for billing month {target_month}",
        )
        db.add(log)
        created_logs.append(log)

    db.commit()
    for l in created_logs:
        db.refresh(l)

    return BatchDispatchResponse(
        message=f"Batch reminder dispatch generated successfully for {len(created_logs)} residents.",
        total_candidates=len(created_logs),
        dispatched_count=len(created_logs),
        items=[to_communication_log_response(l) for l in created_logs],
    )


@router.post("/welcome-kit/{customer_id}", response_model=CommunicationLogResponse, status_code=status.HTTP_201_CREATED)
def send_welcome_kit(
    customer_id: int,
    channel: str = Query("whatsapp", description="whatsapp, email, both"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Auto-generates and records an official Tenant Welcome Onboarding Kit.
    """
    cust = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(Customer.id == customer_id, PG.owner_id == current_user.id)
        .first()
    )
    if not cust:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resident not found.")

    pg = cust.pg
    body = generate_welcome_kit_text(cust, pg)
    wa_url = build_whatsapp_url(cust.phone, body)
    subj = f"Welcome to {pg.name}! Your Onboarding & Room Allocation Details"

    log = CommunicationLog(
        user_id=current_user.id,
        pg_id=cust.pg_id,
        customer_id=cust.id,
        recipient_name=cust.name,
        recipient_phone=cust.phone,
        recipient_email=cust.email,
        message_type="welcome_kit",
        channel=channel,
        subject=subj,
        message_body=body,
        whatsapp_url=wa_url,
        status="sent",
        sent_at=datetime.now(timezone.utc),
        notes="Official Onboarding Kit Generated",
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    return to_communication_log_response(log)


@router.get("/logs", response_model=List[CommunicationLogResponse])
def list_communication_logs(
    pg_id: Optional[int] = Query(None, description="Filter by property ID"),
    message_type: Optional[str] = Query(None, description="Filter by message type"),
    channel: Optional[str] = Query(None, description="Filter by channel"),
    search: Optional[str] = Query(None, description="Search recipient name, phone, or body"),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns dispatch audit history log with full filtering.
    """
    query = db.query(CommunicationLog).filter(CommunicationLog.user_id == current_user.id)

    if pg_id is not None:
        query = query.filter(CommunicationLog.pg_id == pg_id)

    if message_type and message_type.strip():
        query = query.filter(CommunicationLog.message_type == message_type.strip())

    if channel and channel.strip():
        query = query.filter(CommunicationLog.channel == channel.strip())

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(CommunicationLog.recipient_name).like(term),
                func.lower(CommunicationLog.recipient_phone).like(term),
                func.lower(CommunicationLog.message_body).like(term),
                func.lower(CommunicationLog.subject).like(term),
            )
        )

    logs = query.order_by(CommunicationLog.sent_at.desc(), CommunicationLog.id.desc()).limit(limit).all()
    return [to_communication_log_response(l) for l in logs]


@router.delete("/logs/{log_id}", status_code=status.HTTP_200_OK)
def delete_communication_log(
    log_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Delete a communication log record.
    """
    log = (
        db.query(CommunicationLog)
        .filter(CommunicationLog.id == log_id, CommunicationLog.user_id == current_user.id)
        .first()
    )
    if not log:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Log entry not found.")

    db.delete(log)
    db.commit()
    return {"message": "Communication log deleted successfully", "id": log_id}
