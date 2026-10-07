import random
import string
from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship as sa_relationship

from app.database import Base


def generate_gate_pass_code() -> str:
    """Generate a unique 6-digit night-out gate pass code like NOP-849201."""
    digits = "".join(random.choices(string.digits, k=6))
    return f"NOP-{digits}"


class ResidentGatePass(Base):
    __tablename__ = "resident_gate_passes"

    id = Column(Integer, primary_key=True, index=True)
    pg_id = Column(Integer, ForeignKey("pgs.id"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False, index=True)

    pass_code = Column(String(30), unique=True, index=True, default=generate_gate_pass_code)
    pass_type = Column(String(50), nullable=False, default="Night-Out Stay")
    # Types: "Night-Out Stay", "Late-Night Entry", "Weekend Travel / Home Visit", "Office Night Shift", "Emergency Leave"

    departure_datetime = Column(DateTime, nullable=False)
    expected_return_datetime = Column(DateTime, nullable=False)

    actual_exit_at = Column(DateTime, nullable=True)
    actual_return_at = Column(DateTime, nullable=True)

    destination_address = Column(String(255), nullable=True)
    purpose = Column(String(255), nullable=True)
    guardian_contact = Column(String(20), nullable=True)
    guardian_notified = Column(Boolean, default=False)

    status = Column(String(30), nullable=False, default="Approved")
    # Statuses: "Pending Approval", "Approved", "Out (Active)", "Returned", "Curfew Breach", "Rejected", "Cancelled"

    approved_by = Column(String(100), nullable=True, default="Warden / Manager")
    gate_security_notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    pg = sa_relationship("PG", backref="gate_passes")
    customer = sa_relationship("Customer", backref="gate_passes")
