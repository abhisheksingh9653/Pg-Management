"""
Smart Laundry, Linen Exchange & Valet Concierge Models
Milestone 28: Digital laundry batch tracking, fabric piece breakdowns,
monthly wash quota allowances, bed linen hygiene cycles, and over-quota billing.
"""

import random
import string
from datetime import datetime, date, timezone
from sqlalchemy import Column, Integer, String, Text, Float, Boolean, Date, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


def generate_laundry_order_number() -> str:
    now = datetime.now(timezone.utc)
    rand_digits = "".join(random.choices(string.digits, k=4))
    return f"LND-{now.strftime('%y%m')}-{rand_digits}"


def generate_bag_tag_code() -> str:
    rand_chars = "".join(random.choices(string.ascii_uppercase, k=2))
    rand_digits = "".join(random.choices(string.digits, k=4))
    return f"BAG-{rand_chars}{rand_digits}"


class LaundryOrder(Base):
    __tablename__ = "laundry_orders"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)

    order_number = Column(String(50), unique=True, nullable=False, index=True)
    bag_tag_code = Column(String(50), nullable=False, index=True)

    # Service Types: 'Wash & Fold', 'Wash & Iron', 'Steam Pressing', 'Premium Dry Clean', 'Bed Linen Exchange'
    service_type = Column(String(50), nullable=False, default="Wash & Iron", index=True)

    # Status: 'Intake / Received', 'In Washing Machine', 'Drying & Ironing', 'Ready for Pickup', 'Delivered / Returned', 'Cancelled'
    status = Column(String(50), nullable=False, default="Intake / Received", index=True)

    # Physical Piece breakdown
    total_pieces = Column(Integer, nullable=False, default=0)
    total_weight_kg = Column(Float, nullable=False, default=0.0)
    shirt_count = Column(Integer, nullable=False, default=0)
    pant_count = Column(Integer, nullable=False, default=0)
    innerwear_count = Column(Integer, nullable=False, default=0)
    towel_count = Column(Integer, nullable=False, default=0)
    bedsheet_count = Column(Integer, nullable=False, default=0)
    other_count = Column(Integer, nullable=False, default=0)

    # Priority / Express option (24h turnaround)
    express_service = Column(Boolean, nullable=False, default=False)

    # Quota & Billing calculations
    quota_free_applied_kg = Column(Float, nullable=False, default=0.0)
    billable_weight_kg = Column(Float, nullable=False, default=0.0)
    rate_per_kg = Column(Float, nullable=False, default=50.0)
    extra_charges = Column(Float, nullable=False, default=0.0)
    total_amount = Column(Float, nullable=False, default=0.0)

    # Payment / Settlement: 'Included in Rent', 'Pending Settlement', 'Paid / Ledger Billed'
    payment_status = Column(String(50), nullable=False, default="Included in Rent", index=True)
    linked_payment_id = Column(Integer, nullable=True)

    # Timestamps & Schedule
    intake_date = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    expected_delivery_date = Column(Date, nullable=True)
    actual_delivered_at = Column(DateTime, nullable=True)

    # Feedback & Notes
    notes = Column(Text, nullable=True)
    rating = Column(Integer, nullable=True)  # 1 to 5
    feedback_notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    pg = relationship("PG")
    customer = relationship("Customer")


class LinenExchange(Base):
    __tablename__ = "linen_exchanges"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)

    room_number = Column(String(50), nullable=True)
    bed_number = Column(String(50), nullable=True)
    cycle_date = Column(Date, nullable=False, default=date.today)

    # Items Issued: 'Standard Bedsheet & Pillow Cover', 'Quilt Cover', 'Complete Linen Kit'
    items_issued = Column(String(100), nullable=False, default="Standard Bedsheet & Pillow Cover")

    # Status: 'Due', 'Issued / Replaced', 'Returned to Laundry', 'Overdue'
    status = Column(String(50), nullable=False, default="Issued / Replaced", index=True)

    cleanliness_rating = Column(Integer, nullable=True)
    staff_handler = Column(String(100), nullable=True, default="Staff Concierge")
    notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    pg = relationship("PG")
    customer = relationship("Customer")


class LaundryQuota(Base):
    __tablename__ = "laundry_quotas"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)

    # Month Year formatted as YYYY-MM e.g. '2026-10'
    month_year = Column(String(7), nullable=False, index=True)
    allocated_kg = Column(Float, nullable=False, default=15.0)
    used_kg = Column(Float, nullable=False, default=0.0)
    remaining_kg = Column(Float, nullable=False, default=15.0)
    extra_spent = Column(Float, nullable=False, default=0.0)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    pg = relationship("PG")
    customer = relationship("Customer")
