"""
Biometric, RFID Keycard & Smart Turnstile Access Control Model
Milestone 27: Complete physical security, turnstiles, biometric readers,
RFID credential management, curfew lockouts, and event telemetry for PG properties.
"""

import random
import string
from datetime import datetime, date, timezone
from sqlalchemy import Column, Integer, String, Text, Float, Boolean, Date, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


def generate_device_code(prefix: str = "DEV") -> str:
    now = datetime.now(timezone.utc)
    rand_chars = "".join(random.choices(string.digits, k=4))
    return f"{prefix}-{now.strftime('%y%m')}-{rand_chars}"


def generate_card_number(cred_type: str = "RFID") -> str:
    now = datetime.now(timezone.utc)
    rand_chars = "".join(random.choices(string.digits, k=5))
    prefix = "BIO" if "Bio" in cred_type else ("FACE" if "Face" in cred_type else "RFID")
    return f"{prefix}-{now.strftime('%y%m')}-{rand_chars}"


class AccessDevice(Base):
    __tablename__ = "access_devices"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)

    device_name = Column(String(100), nullable=False, index=True)
    device_code = Column(String(50), unique=True, nullable=False, index=True)
    # Types: 'Turnstile', 'RFID Door Lock', 'Biometric Fingerprint', 'Face Recognition Terminal', 'Boom Barrier'
    device_type = Column(String(50), nullable=False, default="Turnstile", index=True)
    location = Column(String(100), nullable=False)
    ip_address = Column(String(50), nullable=True)

    # Status: 'Online', 'Offline', 'Maintenance'
    status = Column(String(30), nullable=False, default="Online", index=True)

    # Direction: 'Bi-directional', 'Entry Only', 'Exit Only'
    direction_mode = Column(String(30), nullable=False, default="Bi-directional")

    # Curfew Management
    curfew_lockout_enabled = Column(Boolean, nullable=False, default=True)
    curfew_start_time = Column(String(10), nullable=False, default="22:30")
    curfew_end_time = Column(String(10), nullable=False, default="06:00")

    # Emergency state: 'Normal', 'Lockdown', 'Fire Safety Free Exit'
    emergency_override = Column(String(30), nullable=False, default="Normal")

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    pg = relationship("PG", backref="access_devices")
    logs = relationship("AccessLog", back_populates="device", cascade="all, delete-orphan")


class AccessCredential(Base):
    __tablename__ = "access_credentials"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=True, index=True)
    staff_id = Column(Integer, ForeignKey("staff_members.id", ondelete="CASCADE"), nullable=True, index=True)

    holder_name = Column(String(100), nullable=False, index=True)
    # Types: 'RFID Card', 'Biometric Fingerprint', 'Face Template', 'PIN Code', 'Mobile BLE Key'
    credential_type = Column(String(50), nullable=False, default="RFID Card", index=True)
    card_number = Column(String(60), unique=True, nullable=False, index=True)

    # Status: 'Active', 'Suspended', 'Lost / Blocked', 'Expired'
    status = Column(String(30), nullable=False, default="Active", index=True)

    # Access tier: 'Standard Resident', 'VIP All-Access', 'Staff Maintenance', 'Restricted'
    access_tier = Column(String(50), nullable=False, default="Standard Resident")
    curfew_exempt = Column(Boolean, nullable=False, default=False)
    allowed_floors = Column(String(100), nullable=True, default="All")

    issued_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    expires_at = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    pg = relationship("PG", backref="access_credentials")
    customer = relationship("Customer", backref="access_credentials")
    staff = relationship("StaffMember", backref="access_credentials")
    logs = relationship("AccessLog", back_populates="credential", cascade="all, delete-orphan")


class AccessLog(Base):
    __tablename__ = "access_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    device_id = Column(Integer, ForeignKey("access_devices.id", ondelete="CASCADE"), nullable=False, index=True)
    credential_id = Column(Integer, ForeignKey("access_credentials.id", ondelete="SET NULL"), nullable=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True)
    staff_id = Column(Integer, ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True, index=True)

    raw_card_uid = Column(String(60), nullable=False, index=True)
    holder_name = Column(String(100), nullable=False)
    # Direction: 'Entry', 'Exit'
    direction = Column(String(20), nullable=False, default="Entry", index=True)

    # Access results:
    # 'Granted', 'Denied - Curfew Lockout', 'Denied - Blocked / Suspended Card',
    # 'Denied - Device Lockdown', 'Denied - Unauthorized Device / Zone', 'Denied - Unrecognized Credential'
    access_result = Column(String(60), nullable=False, index=True)
    reason = Column(Text, nullable=True)
    body_temperature = Column(Float, nullable=True)

    event_time = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    # Relationships
    pg = relationship("PG", backref="access_logs")
    device = relationship("AccessDevice", back_populates="logs")
    credential = relationship("AccessCredential", back_populates="logs")
    customer = relationship("Customer", backref="access_logs")
    staff = relationship("StaffMember", backref="access_logs")
