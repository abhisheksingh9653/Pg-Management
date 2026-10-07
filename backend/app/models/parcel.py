"""
SQLAlchemy Model for Resident Parcel & Courier Delivery Desk
Tracks gate inward packages, delivery carriers, storage rack allocation, security pickup OTPs, and handover audits.
"""

from datetime import datetime
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


class PGParcel(Base):
    __tablename__ = "pg_parcels"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    tracking_number = Column(String(100), nullable=True, index=True)
    carrier = Column(String(50), nullable=False)  # Amazon, Flipkart, Blue Dart, Delhivery, DTDC, India Post, Zepto/Blinkit, Swiggy, Other
    package_type = Column(String(50), default="Box / Carton", nullable=False)  # Box / Carton, Parcel Bag, Document / Envelope, Food / Perishable, Heavy Package
    storage_location = Column(String(50), default="Main Rack", nullable=False)  # Rack A-1, Rack A-2, Rack B-1, Shelf Top, Cold Storage, Security Cabin
    pickup_otp = Column(String(10), nullable=False)  # 4-digit secret verification OTP
    status = Column(String(30), default="Awaiting Pickup", nullable=False, index=True)  # Awaiting Pickup, Collected, Returned / Expired
    received_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    received_by = Column(String(100), default="Security Desk", nullable=False)
    collected_at = Column(DateTime, nullable=True)
    collected_by = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)
    notification_sent = Column(Boolean, default=False, nullable=False)

    # Relationships
    pg = relationship("PG", backref="parcels")
    customer = relationship("Customer", backref="parcels")
