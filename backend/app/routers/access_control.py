"""
Biometric, RFID Keycard & Smart Turnstile Access Control Router
Milestone 27: REST API for physical security devices, credential management,
automated curfew enforcement, anti-tailgating telemetry, and emergency lockdown.
"""

import csv
import io
from datetime import datetime, date, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.access_control import (
    AccessDevice,
    AccessCredential,
    AccessLog,
    generate_device_code,
    generate_card_number,
)
from app.models.customer import Customer
from app.models.pg import PG
from app.models.staff import StaffMember
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.access_control import (
    AccessControlStatsResponse,
    AccessDeviceCreate,
    AccessDeviceResponse,
    AccessDeviceUpdate,
    AccessCredentialCreate,
    AccessCredentialResponse,
    AccessCredentialUpdate,
    AccessLogResponse,
    DevicePunchRequest,
    DevicePunchResponse,
    EmergencyOverrideRequest,
)

router = APIRouter(prefix="/access-control", tags=["Access Control"])


def is_in_curfew(event_time: datetime, curfew_start: str, curfew_end: str) -> bool:
    try:
        t_str = event_time.strftime("%H:%M")
        if curfew_start <= curfew_end:
            return curfew_start <= t_str <= curfew_end
        else:
            # Crosses midnight (e.g. 22:30 to 06:00)
            return t_str >= curfew_start or t_str <= curfew_end
    except Exception:
        return False


def _enrich_device(d: AccessDevice) -> AccessDeviceResponse:
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    punch_count = sum(1 for log in getattr(d, "logs", []) if log.event_time >= today_start) if hasattr(d, "logs") else 0
    return AccessDeviceResponse(
        id=d.id,
        pg_id=d.pg_id,
        device_name=d.device_name,
        device_code=d.device_code,
        device_type=d.device_type,
        location=d.location,
        ip_address=d.ip_address,
        status=d.status,
        direction_mode=d.direction_mode,
        curfew_lockout_enabled=d.curfew_lockout_enabled,
        curfew_start_time=d.curfew_start_time,
        curfew_end_time=d.curfew_end_time,
        emergency_override=d.emergency_override,
        created_at=d.created_at,
        updated_at=d.updated_at,
        pg_name=d.pg.name if d.pg else None,
        today_punches_count=punch_count,
    )


def _enrich_credential(c: AccessCredential) -> AccessCredentialResponse:
    room_no = None
    if c.customer and hasattr(c.customer, "room_number"):
        room_no = c.customer.room_number
    return AccessCredentialResponse(
        id=c.id,
        pg_id=c.pg_id,
        customer_id=c.customer_id,
        staff_id=c.staff_id,
        holder_name=c.holder_name,
        credential_type=c.credential_type,
        card_number=c.card_number,
        status=c.status,
        access_tier=c.access_tier,
        curfew_exempt=c.curfew_exempt,
        allowed_floors=c.allowed_floors,
        issued_at=c.issued_at,
        expires_at=c.expires_at,
        notes=c.notes,
        created_at=c.created_at,
        updated_at=c.updated_at,
        pg_name=c.pg.name if c.pg else None,
        room_number=room_no,
    )


def _enrich_log(l: AccessLog) -> AccessLogResponse:
    return AccessLogResponse(
        id=l.id,
        pg_id=l.pg_id,
        device_id=l.device_id,
        credential_id=l.credential_id,
        customer_id=l.customer_id,
        staff_id=l.staff_id,
        raw_card_uid=l.raw_card_uid,
        holder_name=l.holder_name,
        direction=l.direction,
        access_result=l.access_result,
        reason=l.reason,
        body_temperature=l.body_temperature,
        event_time=l.event_time,
        device_name=l.device.device_name if l.device else None,
        device_location=l.device.location if l.device else None,
        pg_name=l.pg.name if l.pg else None,
    )


# ============================================================================
# STATS RIBBON
# ============================================================================

@router.get("/stats", response_model=AccessControlStatsResponse)
def get_access_control_stats(
    pg_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dev_q = db.query(AccessDevice)
    cred_q = db.query(AccessCredential)
    log_q = db.query(AccessLog)

    if pg_id:
        dev_q = dev_q.filter(AccessDevice.pg_id == pg_id)
        cred_q = cred_q.filter(AccessCredential.pg_id == pg_id)
        log_q = log_q.filter(AccessLog.pg_id == pg_id)

    devices = dev_q.all()
    credentials = cred_q.all()

    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today_logs = log_q.filter(AccessLog.event_time >= today_start).all()

    tot_devices = len(devices)
    online_devices = sum(1 for d in devices if d.status == "Online")
    active_creds = sum(1 for c in credentials if c.status == "Active")

    today_punches = len(today_logs)
    today_entries = sum(1 for l in today_logs if l.direction == "Entry" and l.access_result == "Granted")
    today_exits = sum(1 for l in today_logs if l.direction == "Exit" and l.access_result == "Granted")
    alerts = sum(1 for l in today_logs if "Denied" in l.access_result)
    curfew_locks = sum(1 for l in today_logs if "Curfew" in l.access_result)

    return AccessControlStatsResponse(
        total_devices=tot_devices,
        online_devices=online_devices,
        active_credentials=active_creds,
        today_punches=today_punches,
        today_entries=today_entries,
        today_exits=today_exits,
        security_alerts=alerts,
        curfew_lockouts_today=curfew_locks,
    )


# ============================================================================
# ACCESS DEVICES ENDPOINTS
# ============================================================================

@router.get("/devices", response_model=List[AccessDeviceResponse])
def list_access_devices(
    pg_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    device_type: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(AccessDevice).options(joinedload(AccessDevice.pg), joinedload(AccessDevice.logs))

    if pg_id:
        query = query.filter(AccessDevice.pg_id == pg_id)
    if status and status != "All":
        query = query.filter(AccessDevice.status == status)
    if device_type and device_type != "All":
        query = query.filter(AccessDevice.device_type == device_type)
    if search:
        s_term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                AccessDevice.device_name.ilike(s_term),
                AccessDevice.device_code.ilike(s_term),
                AccessDevice.location.ilike(s_term),
            )
        )

    devices = query.order_by(AccessDevice.created_at.desc()).all()
    return [_enrich_device(d) for d in devices]


@router.post("/devices", response_model=AccessDeviceResponse, status_code=status.HTTP_201_CREATED)
def create_access_device(
    dev_in: AccessDeviceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pg_obj = db.query(PG).filter(PG.id == dev_in.pg_id).first()
    if not pg_obj:
        raise HTTPException(status_code=404, detail="PG property not found")

    code = dev_in.device_code or generate_device_code()
    # Check duplicate code
    existing = db.query(AccessDevice).filter(AccessDevice.device_code == code).first()
    if existing:
        code = generate_device_code()

    new_dev = AccessDevice(
        pg_id=dev_in.pg_id,
        device_name=dev_in.device_name.strip(),
        device_code=code,
        device_type=dev_in.device_type,
        location=dev_in.location.strip(),
        ip_address=dev_in.ip_address.strip() if dev_in.ip_address else None,
        status=dev_in.status,
        direction_mode=dev_in.direction_mode,
        curfew_lockout_enabled=dev_in.curfew_lockout_enabled,
        curfew_start_time=dev_in.curfew_start_time,
        curfew_end_time=dev_in.curfew_end_time,
        emergency_override=dev_in.emergency_override,
    )
    db.add(new_dev)
    db.commit()
    db.refresh(new_dev)

    return _enrich_device(new_dev)


@router.get("/devices/{id}", response_model=AccessDeviceResponse)
def get_access_device(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dev = db.query(AccessDevice).options(joinedload(AccessDevice.pg)).filter(AccessDevice.id == id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Access device not found")
    return _enrich_device(dev)


@router.put("/devices/{id}", response_model=AccessDeviceResponse)
def update_access_device(
    id: int,
    up_in: AccessDeviceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dev = db.query(AccessDevice).options(joinedload(AccessDevice.pg)).filter(AccessDevice.id == id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Access device not found")

    update_dict = up_in.model_dump(exclude_unset=True)
    for k, v in update_dict.items():
        if v is not None:
            setattr(dev, k, v)

    dev.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(dev)
    return _enrich_device(dev)


@router.delete("/devices/{id}", status_code=status.HTTP_200_OK)
def delete_access_device(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dev = db.query(AccessDevice).filter(AccessDevice.id == id).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Access device not found")
    db.delete(dev)
    db.commit()
    return {"status": "success", "message": f"Device #{id} removed successfully"}


# ============================================================================
# ACCESS CREDENTIALS ENDPOINTS
# ============================================================================

@router.get("/credentials", response_model=List[AccessCredentialResponse])
def list_access_credentials(
    pg_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    credential_type: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(AccessCredential).options(
        joinedload(AccessCredential.pg),
        joinedload(AccessCredential.customer),
        joinedload(AccessCredential.staff),
    )

    if pg_id:
        query = query.filter(AccessCredential.pg_id == pg_id)
    if status and status != "All":
        query = query.filter(AccessCredential.status == status)
    if credential_type and credential_type != "All":
        query = query.filter(AccessCredential.credential_type == credential_type)
    if search:
        s_term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                AccessCredential.holder_name.ilike(s_term),
                AccessCredential.card_number.ilike(s_term),
            )
        )

    creds = query.order_by(AccessCredential.created_at.desc()).all()
    return [_enrich_credential(c) for c in creds]


@router.post("/credentials", response_model=AccessCredentialResponse, status_code=status.HTTP_201_CREATED)
def create_access_credential(
    cred_in: AccessCredentialCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pg_obj = db.query(PG).filter(PG.id == cred_in.pg_id).first()
    if not pg_obj:
        raise HTTPException(status_code=404, detail="PG property not found")

    holder_name = cred_in.holder_name.strip()
    if cred_in.customer_id:
        cust = db.query(Customer).filter(Customer.id == cred_in.customer_id).first()
        if cust:
            holder_name = cust.name
    elif cred_in.staff_id:
        stf = db.query(StaffMember).filter(StaffMember.id == cred_in.staff_id).first()
        if stf:
            holder_name = stf.name

    card_num = cred_in.card_number or generate_card_number(cred_in.credential_type)
    # Check duplicate
    existing = db.query(AccessCredential).filter(AccessCredential.card_number == card_num).first()
    if existing:
        card_num = generate_card_number(cred_in.credential_type)

    new_cred = AccessCredential(
        pg_id=cred_in.pg_id,
        customer_id=cred_in.customer_id,
        staff_id=cred_in.staff_id,
        holder_name=holder_name,
        credential_type=cred_in.credential_type,
        card_number=card_num,
        status=cred_in.status,
        access_tier=cred_in.access_tier,
        curfew_exempt=cred_in.curfew_exempt,
        allowed_floors=cred_in.allowed_floors,
        expires_at=cred_in.expires_at,
        notes=cred_in.notes,
    )
    db.add(new_cred)
    db.commit()
    db.refresh(new_cred)

    return _enrich_credential(new_cred)


@router.get("/credentials/{id}", response_model=AccessCredentialResponse)
def get_access_credential(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cred = (
        db.query(AccessCredential)
        .options(
            joinedload(AccessCredential.pg),
            joinedload(AccessCredential.customer),
            joinedload(AccessCredential.staff),
        )
        .filter(AccessCredential.id == id)
        .first()
    )
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found")
    return _enrich_credential(cred)


@router.put("/credentials/{id}", response_model=AccessCredentialResponse)
def update_access_credential(
    id: int,
    up_in: AccessCredentialUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cred = (
        db.query(AccessCredential)
        .options(
            joinedload(AccessCredential.pg),
            joinedload(AccessCredential.customer),
            joinedload(AccessCredential.staff),
        )
        .filter(AccessCredential.id == id)
        .first()
    )
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found")

    update_dict = up_in.model_dump(exclude_unset=True)
    for k, v in update_dict.items():
        if v is not None:
            setattr(cred, k, v)

    cred.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(cred)
    return _enrich_credential(cred)


@router.put("/credentials/{id}/toggle-status", response_model=AccessCredentialResponse)
def toggle_credential_status(
    id: int,
    new_status: str = Query(..., description="'Active', 'Suspended', or 'Lost / Blocked'"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cred = db.query(AccessCredential).filter(AccessCredential.id == id).first()
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found")

    cred.status = new_status
    cred.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(cred)
    return _enrich_credential(cred)


@router.delete("/credentials/{id}", status_code=status.HTTP_200_OK)
def delete_access_credential(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cred = db.query(AccessCredential).filter(AccessCredential.id == id).first()
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found")
    db.delete(cred)
    db.commit()
    return {"status": "success", "message": f"Credential #{id} deleted successfully"}


# ============================================================================
# TELEMETRY & HARDWARE PUNCH CONTROLLER
# ============================================================================

@router.post("/telemetry/punch", response_model=DevicePunchResponse)
def process_device_punch(
    punch_in: DevicePunchRequest,
    db: Session = Depends(get_db),
):
    """
    Main hardware turnstile & biometric webhook entrypoint.
    Simulates / processes real RFID swipe or thumbprint tap against access policies.
    """
    now_utc = punch_in.timestamp or datetime.now(timezone.utc)

    # 1. Lookup Device
    device = db.query(AccessDevice).options(joinedload(AccessDevice.pg)).filter(AccessDevice.device_code == punch_in.device_code).first()
    if not device:
        return DevicePunchResponse(
            access_result="Denied - Unrecognized Device",
            relay_trigger=False,
            buzz_alarm=True,
            holder_name="Unknown",
            message=f"Terminal code '{punch_in.device_code}' is not registered in the system.",
            direction=punch_in.direction,
            device_name="Unregistered Reader",
        )

    # 2. Check Device Operational Status
    if device.status != "Online":
        return DevicePunchResponse(
            access_result=f"Denied - Terminal {device.status}",
            relay_trigger=False,
            buzz_alarm=True,
            holder_name="Unknown",
            message=f"Device {device.device_name} is currently {device.status}.",
            direction=punch_in.direction,
            device_name=device.device_name,
        )

    # 3. Check Emergency Overrides
    if device.emergency_override == "Lockdown":
        log_entry = AccessLog(
            pg_id=device.pg_id,
            device_id=device.id,
            raw_card_uid=punch_in.raw_card_uid,
            holder_name="Security Lockdown",
            direction=punch_in.direction,
            access_result="Denied - Device Lockdown",
            reason="Property is in emergency security lockdown mode.",
            event_time=now_utc,
        )
        db.add(log_entry)
        db.commit()
        return DevicePunchResponse(
            access_result="Denied - Device Lockdown",
            relay_trigger=False,
            buzz_alarm=True,
            holder_name="Lockdown Alert",
            message="Property is in emergency lockdown. Gates are locked.",
            direction=punch_in.direction,
            device_name=device.device_name,
            log_id=log_entry.id,
        )

    if device.emergency_override == "Fire Safety Free Exit":
        log_entry = AccessLog(
            pg_id=device.pg_id,
            device_id=device.id,
            raw_card_uid=punch_in.raw_card_uid,
            holder_name="Emergency Evacuation",
            direction=punch_in.direction,
            access_result="Granted",
            reason="Fire safety emergency override active - gates unlocked.",
            event_time=now_utc,
        )
        db.add(log_entry)
        db.commit()
        return DevicePunchResponse(
            access_result="Granted",
            relay_trigger=True,
            unlock_duration_seconds=30,
            buzz_alarm=False,
            holder_name="Emergency Free Passage",
            message="Emergency fire exit override enabled. Gate opened.",
            direction=punch_in.direction,
            device_name=device.device_name,
            log_id=log_entry.id,
        )

    # 4. Check Direction Constraints
    if device.direction_mode == "Entry Only" and punch_in.direction == "Exit":
        return DevicePunchResponse(
            access_result="Denied - Direction Mismatch",
            relay_trigger=False,
            buzz_alarm=True,
            holder_name="Direction Error",
            message=f"{device.device_name} is configured for Entry Only.",
            direction=punch_in.direction,
            device_name=device.device_name,
        )
    if device.direction_mode == "Exit Only" and punch_in.direction == "Entry":
        return DevicePunchResponse(
            access_result="Denied - Direction Mismatch",
            relay_trigger=False,
            buzz_alarm=True,
            holder_name="Direction Error",
            message=f"{device.device_name} is configured for Exit Only.",
            direction=punch_in.direction,
            device_name=device.device_name,
        )

    # 5. Lookup Credential
    credential = (
        db.query(AccessCredential)
        .options(joinedload(AccessCredential.customer), joinedload(AccessCredential.staff))
        .filter(AccessCredential.card_number == punch_in.raw_card_uid, AccessCredential.pg_id == device.pg_id)
        .first()
    )

    if not credential:
        # Unknown Card Swiped
        log_entry = AccessLog(
            pg_id=device.pg_id,
            device_id=device.id,
            raw_card_uid=punch_in.raw_card_uid,
            holder_name="Unregistered Visitor",
            direction=punch_in.direction,
            access_result="Denied - Unrecognized Credential",
            reason=f"Card UID '{punch_in.raw_card_uid}' not found in authorization directory.",
            body_temperature=punch_in.body_temperature,
            event_time=now_utc,
        )
        db.add(log_entry)
        db.commit()
        return DevicePunchResponse(
            access_result="Denied - Unrecognized Credential",
            relay_trigger=False,
            buzz_alarm=True,
            holder_name="Unregistered User",
            message="Unrecognized RFID card or biometric credential. Access denied.",
            direction=punch_in.direction,
            device_name=device.device_name,
            log_id=log_entry.id,
        )

    # 6. Check Credential Status
    if credential.status != "Active":
        log_entry = AccessLog(
            pg_id=device.pg_id,
            device_id=device.id,
            credential_id=credential.id,
            customer_id=credential.customer_id,
            staff_id=credential.staff_id,
            raw_card_uid=punch_in.raw_card_uid,
            holder_name=credential.holder_name,
            direction=punch_in.direction,
            access_result=f"Denied - {credential.status} Card",
            reason=f"Credential is in status: {credential.status}",
            body_temperature=punch_in.body_temperature,
            event_time=now_utc,
        )
        db.add(log_entry)
        db.commit()
        return DevicePunchResponse(
            access_result=f"Denied - {credential.status} Card",
            relay_trigger=False,
            buzz_alarm=True,
            holder_name=credential.holder_name,
            message=f"Access blocked. Your card is currently marked as {credential.status}.",
            direction=punch_in.direction,
            device_name=device.device_name,
            log_id=log_entry.id,
        )

    # 7. Check Expiry
    if credential.expires_at and credential.expires_at < now_utc:
        log_entry = AccessLog(
            pg_id=device.pg_id,
            device_id=device.id,
            credential_id=credential.id,
            customer_id=credential.customer_id,
            staff_id=credential.staff_id,
            raw_card_uid=punch_in.raw_card_uid,
            holder_name=credential.holder_name,
            direction=punch_in.direction,
            access_result="Denied - Expired Credential",
            reason=f"Credential expired on {credential.expires_at.isoformat()}",
            body_temperature=punch_in.body_temperature,
            event_time=now_utc,
        )
        db.add(log_entry)
        db.commit()
        return DevicePunchResponse(
            access_result="Denied - Expired Credential",
            relay_trigger=False,
            buzz_alarm=True,
            holder_name=credential.holder_name,
            message="Your access credential has expired. Please renew with property management.",
            direction=punch_in.direction,
            device_name=device.device_name,
            log_id=log_entry.id,
        )

    # 8. Curfew Lockout Enforcement
    if (
        device.curfew_lockout_enabled
        and punch_in.direction == "Entry"
        and not credential.curfew_exempt
        and credential.access_tier != "VIP All-Access"
        and credential.access_tier != "Staff Maintenance"
    ):
        if is_in_curfew(now_utc, device.curfew_start_time, device.curfew_end_time):
            log_entry = AccessLog(
                pg_id=device.pg_id,
                device_id=device.id,
                credential_id=credential.id,
                customer_id=credential.customer_id,
                staff_id=credential.staff_id,
                raw_card_uid=punch_in.raw_card_uid,
                holder_name=credential.holder_name,
                direction=punch_in.direction,
                access_result="Denied - Curfew Lockout",
                reason=f"Curfew window active ({device.curfew_start_time} - {device.curfew_end_time}). Late entry blocked.",
                body_temperature=punch_in.body_temperature,
                event_time=now_utc,
            )
            db.add(log_entry)
            db.commit()
            return DevicePunchResponse(
                access_result="Denied - Curfew Lockout",
                relay_trigger=False,
                buzz_alarm=True,
                holder_name=credential.holder_name,
                message=f"Curfew lockout active ({device.curfew_start_time} to {device.curfew_end_time}). Please obtain gate pass from warden.",
                direction=punch_in.direction,
                device_name=device.device_name,
                log_id=log_entry.id,
            )

    # 9. All Verifications Passed -> ACCESS GRANTED!
    log_entry = AccessLog(
        pg_id=device.pg_id,
        device_id=device.id,
        credential_id=credential.id,
        customer_id=credential.customer_id,
        staff_id=credential.staff_id,
        raw_card_uid=punch_in.raw_card_uid,
        holder_name=credential.holder_name,
        direction=punch_in.direction,
        access_result="Granted",
        reason="Credential valid & permissions verified.",
        body_temperature=punch_in.body_temperature,
        event_time=now_utc,
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)

    return DevicePunchResponse(
        access_result="Granted",
        relay_trigger=True,
        unlock_duration_seconds=5,
        buzz_alarm=False,
        holder_name=credential.holder_name,
        message=f"Welcome {credential.holder_name}! Passage authorized.",
        direction=punch_in.direction,
        device_name=device.device_name,
        log_id=log_entry.id,
    )


# ============================================================================
# AUDIT LOGS ENDPOINT
# ============================================================================

@router.get("/logs", response_model=List[AccessLogResponse])
def list_access_logs(
    pg_id: Optional[int] = Query(None),
    device_id: Optional[int] = Query(None),
    credential_id: Optional[int] = Query(None),
    access_result: Optional[str] = Query(None),
    direction: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(AccessLog).options(
        joinedload(AccessLog.pg),
        joinedload(AccessLog.device),
        joinedload(AccessLog.credential),
        joinedload(AccessLog.customer),
        joinedload(AccessLog.staff),
    )

    if pg_id:
        query = query.filter(AccessLog.pg_id == pg_id)
    if device_id:
        query = query.filter(AccessLog.device_id == device_id)
    if credential_id:
        query = query.filter(AccessLog.credential_id == credential_id)
    if access_result and access_result != "All":
        if access_result == "Granted":
            query = query.filter(AccessLog.access_result == "Granted")
        else:
            query = query.filter(AccessLog.access_result.like(f"%{access_result}%"))
    if direction and direction != "All":
        query = query.filter(AccessLog.direction == direction)
    if search:
        s_term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                AccessLog.holder_name.ilike(s_term),
                AccessLog.raw_card_uid.ilike(s_term),
                AccessLog.reason.ilike(s_term),
            )
        )

    logs = query.order_by(AccessLog.event_time.desc()).offset(offset).limit(limit).all()
    return [_enrich_log(l) for l in logs]


# ============================================================================
# EMERGENCY OVERRIDE CONTROLLER
# ============================================================================

@router.post("/emergency-override")
def trigger_emergency_override(
    override_in: EmergencyOverrideRequest,
    pg_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Sets emergency override ('Normal', 'Lockdown', 'Fire Safety Free Exit')
    across selected devices or entire property.
    """
    query = db.query(AccessDevice)
    if override_in.device_ids:
        query = query.filter(AccessDevice.id.in_(override_in.device_ids))
    elif pg_id:
        query = query.filter(AccessDevice.pg_id == pg_id)

    devices = query.all()
    if not devices:
        raise HTTPException(status_code=404, detail="No matching access devices found to override")

    for d in devices:
        d.emergency_override = override_in.override_mode
        d.updated_at = datetime.now(timezone.utc)

    db.commit()
    return {
        "status": "success",
        "override_mode": override_in.override_mode,
        "affected_devices_count": len(devices),
        "message": f"Updated {len(devices)} device(s) to '{override_in.override_mode}' emergency mode.",
    }


# ============================================================================
# EXPORT CSV
# ============================================================================

@router.get("/export")
def export_access_control_data(
    export_type: str = Query("logs", description="'logs', 'devices', or 'credentials'"),
    pg_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    output = io.StringIO()
    writer = csv.writer(output)
    filename = f"access_{export_type}_{date.today().isoformat()}.csv"

    if export_type == "devices":
        query = db.query(AccessDevice).options(joinedload(AccessDevice.pg))
        if pg_id:
            query = query.filter(AccessDevice.pg_id == pg_id)
        devices = query.all()

        writer.writerow(["ID", "PG Name", "Device Code", "Device Name", "Type", "Location", "IP Address", "Status", "Direction Mode", "Curfew Lockout", "Emergency Override"])
        for d in devices:
            writer.writerow([
                d.id,
                d.pg.name if d.pg else "General",
                d.device_code,
                d.device_name,
                d.device_type,
                d.location,
                d.ip_address or "-",
                d.status,
                d.direction_mode,
                "Yes" if d.curfew_lockout_enabled else "No",
                d.emergency_override,
            ])

    elif export_type == "credentials":
        query = db.query(AccessCredential).options(joinedload(AccessCredential.pg), joinedload(AccessCredential.customer))
        if pg_id:
            query = query.filter(AccessCredential.pg_id == pg_id)
        creds = query.all()

        writer.writerow(["ID", "PG Name", "Card / UID", "Type", "Holder Name", "Status", "Access Tier", "Curfew Exempt", "Allowed Floors", "Issued At", "Expires At"])
        for c in creds:
            writer.writerow([
                c.id,
                c.pg.name if c.pg else "General",
                c.card_number,
                c.credential_type,
                c.holder_name,
                c.status,
                c.access_tier,
                "Yes" if c.curfew_exempt else "No",
                c.allowed_floors or "All",
                c.issued_at.strftime("%Y-%m-%d %H:%M"),
                c.expires_at.strftime("%Y-%m-%d") if c.expires_at else "Never",
            ])

    else:  # 'logs'
        query = db.query(AccessLog).options(joinedload(AccessLog.pg), joinedload(AccessLog.device))
        if pg_id:
            query = query.filter(AccessLog.pg_id == pg_id)
        logs = query.order_by(AccessLog.event_time.desc()).limit(500).all()

        writer.writerow(["ID", "PG Name", "Timestamp", "Terminal / Gate", "Card UID", "Holder Name", "Direction", "Result", "Reason", "Temperature"])
        for l in logs:
            writer.writerow([
                l.id,
                l.pg.name if l.pg else "General",
                l.event_time.strftime("%Y-%m-%d %H:%M:%S"),
                l.device.device_name if l.device else "Unknown",
                l.raw_card_uid,
                l.holder_name,
                l.direction,
                l.access_result,
                l.reason or "-",
                f"{l.body_temperature} °C" if l.body_temperature else "-",
            ])

    output.seek(0)
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
