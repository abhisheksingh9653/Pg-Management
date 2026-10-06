from datetime import datetime, timezone
from sqlalchemy import Column, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from app.database import Base


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    amount_paid = Column(Float, nullable=False, default=0.0)
    total_due = Column(Float, nullable=False, default=0.0)
    billing_month = Column(String(7), nullable=False, index=True)  # Format: YYYY-MM e.g. 2026-10
    payment_date = Column(Date, nullable=False)
    payment_mode = Column(String(30), nullable=False, default="UPI")  # UPI, Cash, Bank Transfer, Cheque, Card
    status = Column(String(20), nullable=False, default="paid")  # paid, partial, unpaid
    receipt_number = Column(String(50), unique=True, index=True, nullable=False)
    transaction_reference = Column(String(100), nullable=True)  # UTR / UPI Ref / Cheque No
    notes = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    customer = relationship("Customer", back_populates="payments")

    def __repr__(self) -> str:
        return f"<Payment id={self.id} receipt='{self.receipt_number}' amount={self.amount_paid} status='{self.status}'>"
