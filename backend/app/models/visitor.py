import random
import string
from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship as sa_relationship

from app.database import Base


def generate_pass_code() -> str:
    """Generate a unique 6-digit gate pass code like GP-849201."""
    digits = "".join(random.choices(string.digits, k=6))
    return f"GP-{digits}"


class VisitorPass(Base):
    __tablename__ = "visitor_passes"

    id = Column(Integer, primary_key=True, index=True)
    pg_id = Column(Integer, ForeignKey("pgs.id"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False, index=True)

    pass_code = Column(String(20), unique=True, index=True, default=generate_pass_code)
    visitor_name = Column(String(120), nullable=False)
    visitor_phone = Column(String(20), nullable=False)
    relationship = Column(String(50), nullable=False, default="Friend")  # Parent, Sibling, Friend, Colleague, Other
    visit_type = Column(String(30), nullable=False, default="Day Visit")  # Day Visit, Overnight Stay

    id_proof_type = Column(String(50), nullable=False, default="Aadhaar")  # Aadhaar, Driving License, Passport, Voter ID, College ID
    id_proof_number = Column(String(50), nullable=True)

    expected_arrival = Column(DateTime, nullable=False)
    expected_departure = Column(DateTime, nullable=False)
    actual_check_in = Column(DateTime, nullable=True)
    actual_check_out = Column(DateTime, nullable=True)

    status = Column(String(30), nullable=False, default="Pending")
    # Pending, Approved, Checked In, Checked Out, Rejected, Cancelled

    total_nights = Column(Integer, default=0)
    charge_per_night = Column(Float, default=0.0)
    total_charges = Column(Float, default=0.0)
    is_charge_settled = Column(Boolean, default=False)

    purpose = Column(String(255), nullable=True)
    admin_notes = Column(String(255), nullable=True)
    approved_by = Column(String(100), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    pg = sa_relationship("PG", backref="visitor_passes")
    customer = sa_relationship("Customer", backref="visitor_passes")
