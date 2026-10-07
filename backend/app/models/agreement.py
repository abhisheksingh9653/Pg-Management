"""
Rental Agreement & Tenant Document Vault Model
Handles 11-month legal rental agreements, digital e-signatures,
SHA-256 seal verification, e-stamp tracking, auto-renewal contracts,
and secure tenant document vault.
"""

import hashlib
import random
import string
from datetime import datetime, date, timezone
from sqlalchemy import Column, Integer, String, Text, Float, Date, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


def generate_agreement_number() -> str:
    now = datetime.now(timezone.utc)
    rand_chars = "".join(random.choices(string.digits, k=4))
    return f"AGR-{now.strftime('%Y%m')}-{rand_chars}"


def compute_digital_seal(agreement_number: str, pg_id: int, customer_id: int, rent: float, start_date: date, end_date: date, manager_name: str, resident_name: str) -> str:
    raw = f"{agreement_number}|{pg_id}|{customer_id}|{rent:.2f}|{start_date}|{end_date}|{manager_name}|{resident_name}|PG_SECURE_STAMP_2026"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class RentalAgreement(Base):
    __tablename__ = "rental_agreements"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    agreement_number = Column(String(50), unique=True, index=True, nullable=False, default=generate_agreement_number)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)

    # Room and Bed
    room_number = Column(String(50), nullable=False)
    bed_number = Column(String(50), nullable=True, default="Bed A")

    # Tenancy Duration & Lock-in
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)  # Standard 11-month tenure
    lock_in_period_months = Column(Integer, nullable=False, default=3)
    notice_period_days = Column(Integer, nullable=False, default=30)

    # Financial Terms
    monthly_rent = Column(Float, nullable=False, default=0.0)
    security_deposit = Column(Float, nullable=False, default=0.0)
    maintenance_charges = Column(Float, nullable=False, default=0.0)
    utility_terms = Column(
        Text,
        nullable=False,
        default="Electricity charged as per private submeter reading at Rs. 10 per kWh unit. Water and high-speed Wi-Fi included in base monthly rent."
    )

    # House Rules & Policies
    house_rules = Column(
        Text,
        nullable=False,
        default=(
            "1. Gate closes at 11:00 PM; night-out passes required for overnight absence.\n"
            "2. Non-resident visitors permitted in common areas only between 09:00 AM and 08:00 PM.\n"
            "3. Strictly no smoking, alcohol, narcotics, or hazardous items inside premises.\n"
            "4. Maintain quiet hours between 11:00 PM and 06:00 AM."
        )
    )

    # Agreement State
    # Options: 'Draft', 'Pending Resident Signature', 'Fully Executed', 'Expired', 'Terminated', 'Renewed'
    status = Column(String(50), nullable=False, default="Draft", index=True)

    # E-Stamp & Legal Details
    e_stamp_number = Column(String(100), nullable=True)  # e.g. IN-KA-992288114400
    e_stamp_amount = Column(Float, nullable=False, default=100.0)

    # E-Signature Workflow
    manager_signed_at = Column(DateTime(timezone=True), nullable=True)
    manager_signatory_name = Column(String(100), nullable=True)
    resident_signed_at = Column(DateTime(timezone=True), nullable=True)
    resident_signatory_name = Column(String(100), nullable=True)
    resident_signature_ip = Column(String(50), nullable=True)
    digital_seal_hash = Column(String(64), nullable=True)  # SHA-256 seal

    # Renewal Hierarchy
    renewal_parent_id = Column(Integer, ForeignKey("rental_agreements.id", ondelete="SET NULL"), nullable=True)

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
    renewal_parent = relationship("RentalAgreement", remote_side=[id])

    def __repr__(self) -> str:
        return f"<RentalAgreement {self.agreement_number} customer_id={self.customer_id} status='{self.status}'>"


class TenantDocument(Base):
    __tablename__ = "tenant_documents"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)

    # Document Classification
    # Options: 'Aadhaar Card', 'PAN Card', 'College / Workplace ID', 'Police Verification Acknowledgement', 'Rental Agreement Copy', 'Other'
    document_type = Column(String(60), nullable=False, index=True)
    document_title = Column(String(150), nullable=False)
    document_number = Column(String(100), nullable=True)
    file_url = Column(String(255), nullable=True)

    # Verification Lifecycle
    # Options: 'Pending Verification', 'Verified / Approved', 'Rejected / Re-upload Required'
    verification_status = Column(String(50), nullable=False, default="Pending Verification", index=True)
    verified_by = Column(String(100), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    rejection_reason = Column(Text, nullable=True)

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
        return f"<TenantDocument id={self.id} customer_id={self.customer_id} type='{self.document_type}' status='{self.verification_status}'>"
