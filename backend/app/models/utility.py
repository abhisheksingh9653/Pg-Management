from datetime import date, datetime, timezone
from sqlalchemy import Column, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from app.database import Base


class ElectricityMeterReading(Base):
    __tablename__ = "electricity_meter_readings"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    room_number = Column(String(20), nullable=False, index=True)
    meter_number = Column(String(50), nullable=False, default="MTR-MAIN")
    billing_cycle = Column(String(20), nullable=False, index=True)  # Format: "YYYY-MM", e.g. "2026-10"
    previous_reading = Column(Float, nullable=False, default=0.0)
    current_reading = Column(Float, nullable=False, default=0.0)
    units_consumed = Column(Float, nullable=False, default=0.0)
    rate_per_unit = Column(Float, nullable=False, default=10.0)  # INR per unit (kWh)
    total_amount = Column(Float, nullable=False, default=0.0)
    reading_date = Column(Date, nullable=False, default=date.today)
    status = Column(String(20), nullable=False, default="Billed")  # "Billed", "Finalized", "Paid"
    notes = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    pg = relationship("PG", backref="meter_readings")
    splits = relationship("UtilityBillSplit", back_populates="reading", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return (
            f"<ElectricityMeterReading id={self.id} pg_id={self.pg_id} room={self.room_number} "
            f"cycle={self.billing_cycle} units={self.units_consumed} total={self.total_amount}>"
        )


class UtilityBillSplit(Base):
    __tablename__ = "utility_bill_splits"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    reading_id = Column(Integer, ForeignKey("electricity_meter_readings.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    room_number = Column(String(20), nullable=False)
    billing_cycle = Column(String(20), nullable=False, index=True)
    share_percentage = Column(Float, nullable=False, default=50.0)  # e.g., 50.0 for 2-sharing, 33.33 for 3-sharing
    units_share = Column(Float, nullable=False, default=0.0)
    amount = Column(Float, nullable=False, default=0.0)
    status = Column(String(20), nullable=False, default="Unpaid")  # "Unpaid", "Paid"
    paid_at = Column(DateTime(timezone=True), nullable=True)
    payment_mode = Column(String(50), nullable=True)  # UPI, Cash, Bank Transfer, Added to Rent
    transaction_ref = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    reading = relationship("ElectricityMeterReading", back_populates="splits")
    customer = relationship("Customer", backref="utility_splits")
    pg = relationship("PG", backref="utility_splits")

    def __repr__(self) -> str:
        return (
            f"<UtilityBillSplit id={self.id} reading_id={self.reading_id} customer_id={self.customer_id} "
            f"amount={self.amount} status={self.status}>"
        )
