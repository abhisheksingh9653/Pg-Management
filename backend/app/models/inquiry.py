"""
Prospective Tenant Inquiry, Bed Reservation & Token Advance CRM Model
Tracks prospective tenant inquiries, lead pipelines, scheduled site visits,
token advance bed holds with expiry, and conversion to active resident customer.
"""

from datetime import datetime, timezone
import random
import string
from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def generate_inquiry_number() -> str:
    now = datetime.now(timezone.utc)
    rand_chars = "".join(random.choices(string.digits, k=4))
    return f"INQ-{now.strftime('%Y%m')}-{rand_chars}"


class Inquiry(Base):
    __tablename__ = "inquiries"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    inquiry_number = Column(String(50), unique=True, index=True, default=generate_inquiry_number, nullable=False)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)

    # Prospect Details
    prospect_name = Column(String(100), nullable=False, index=True)
    phone = Column(String(20), nullable=False, index=True)
    email = Column(String(255), nullable=True)
    gender = Column(String(20), nullable=True, default="Any")  # Male, Female, Any
    lead_source = Column(String(50), nullable=False, default="Walk-in")  # Walk-in, Google Maps, JustDial / Web, Referral, Phone Call, Other

    # Requirement Criteria
    preferred_sharing = Column(String(30), nullable=False, default="2-Sharing")  # Single Room, 2-Sharing, 3-Sharing, 4-Sharing, Any
    budget_max = Column(Float, nullable=False, default=0.0)
    expected_move_in_date = Column(Date, nullable=True)

    # CRM Pipeline Status
    # Statuses: "New Inquiry", "Site Visit Scheduled", "Visited / Interested", "Bed Reserved (Token Paid)", "Converted to Resident", "Lost / Dropped"
    status = Column(String(50), nullable=False, default="New Inquiry", index=True)

    # Site Visit & Follow-up Details
    visit_scheduled_at = Column(DateTime(timezone=True), nullable=True)
    visit_conducted_at = Column(DateTime(timezone=True), nullable=True)
    visit_notes = Column(Text, nullable=True)
    next_follow_up_date = Column(Date, nullable=True)
    assigned_staff = Column(String(100), nullable=True, default="Front Desk / Warden")

    # Bed Reservation & Token Advance Hold
    reserved_room_number = Column(String(20), nullable=True)
    reserved_bed_number = Column(String(20), nullable=True)
    token_amount_paid = Column(Float, nullable=False, default=0.0)
    token_payment_mode = Column(String(30), nullable=True)  # UPI, Cash, Bank Transfer, Card
    token_payment_ref = Column(String(100), nullable=True)  # UTR / UPI Ref / Transaction No
    token_paid_at = Column(DateTime(timezone=True), nullable=True)
    reservation_valid_until = Column(DateTime(timezone=True), nullable=True)
    token_status = Column(String(40), nullable=False, default="None")  # None, Held, Applied to Rent/Deposit, Refunded, Forfeited

    # Resident Conversion Link
    converted_customer_id = Column(Integer, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True)
    conversion_date = Column(Date, nullable=True)

    # Loss Reason
    lost_reason = Column(String(100), nullable=True)  # High Rent, No Vacancy, Location Issue, Selected Competitor, Changed Plans, Other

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
    converted_customer = relationship("Customer")

    def __repr__(self) -> str:
        return f"<Inquiry id={self.id} num='{self.inquiry_number}' name='{self.prospect_name}' status='{self.status}'>"
