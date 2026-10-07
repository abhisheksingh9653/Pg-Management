"""
Tenant Onboarding & Police Verification Model
Handles move-in onboarding records, Form-10 police verification submissions,
guardian information, room check-in checklists, and police station jurisdiction tracking.
"""

from datetime import datetime, date, timezone
from sqlalchemy import Column, Integer, String, Text, Boolean, Date, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


class TenantOnboarding(Base):
    __tablename__ = "tenant_onboarding_records"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)

    # Police Verification Details
    police_station_name = Column(String(150), nullable=True, default="Local Police Station (Jurisdiction)")
    police_verification_status = Column(String(50), nullable=False, default="Pending")  # Pending, Submitted to Police, Verified / Stamped, Rejected
    submission_date = Column(Date, nullable=True)
    verification_date = Column(Date, nullable=True)
    acknowledgment_number = Column(String(100), nullable=True)  # e.g., POL/2026/BLR/8821

    # Personal, Family & Background Details for Form-10
    permanent_address = Column(Text, nullable=True)
    father_or_guardian_name = Column(String(120), nullable=True)
    father_or_guardian_phone = Column(String(30), nullable=True)
    occupation_type = Column(String(80), nullable=True, default="Corporate Employee")  # Student, Corporate Employee, Software Professional, etc.
    workplace_or_college = Column(String(200), nullable=True)
    work_id_or_student_id = Column(String(100), nullable=True)

    # Move-In & Compliance Flags
    id_document_verified = Column(Boolean, nullable=False, default=False)
    police_form_generated = Column(Boolean, nullable=False, default=False)
    checkin_checklist = Column(Text, nullable=True)  # JSON or text notes for room keys, inventory check, meter reading
    checkin_date = Column(Date, nullable=True)
    checkin_by = Column(String(100), nullable=True, default="Operations Manager")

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
    pg = relationship("PG")
    customer = relationship("Customer")

    def __repr__(self) -> str:
        return (
            f"<TenantOnboarding id={self.id} customer_id={self.customer_id} "
            f"status='{self.police_verification_status}' station='{self.police_station_name}'>"
        )
