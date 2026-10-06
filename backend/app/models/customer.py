from datetime import datetime, timezone
from sqlalchemy import Column, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from app.database import Base


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="RESTRICT"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    phone = Column(String(20), nullable=False, index=True)
    email = Column(String(255), nullable=True)
    room_no = Column(String(20), nullable=False)
    bed_no = Column(String(20), nullable=True)
    joining_date = Column(Date, nullable=False)
    leaving_date = Column(Date, nullable=True)
    monthly_rent = Column(Float, nullable=False, default=0.0)
    security_deposit = Column(Float, nullable=False, default=0.0)
    id_proof_type = Column(String(50), nullable=True)
    id_proof_number = Column(String(50), nullable=True)
    id_proof_document = Column(String(255), nullable=True)
    emergency_contact_name = Column(String(100), nullable=True)
    emergency_contact_phone = Column(String(20), nullable=True)
    address = Column(String(255), nullable=True)
    status = Column(String(20), default="active", nullable=False)  # active, vacated
    portal_pin = Column(String(20), nullable=True, default=None)  # optional custom PIN (defaults to last 4 digits of phone)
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
    pg = relationship("PG", back_populates="customers")
    payments = relationship("Payment", back_populates="customer", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Customer id={self.id} name='{self.name}' pg_id={self.pg_id} room='{self.room_no}' status='{self.status}'>"
