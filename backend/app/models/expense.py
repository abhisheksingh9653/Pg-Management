from datetime import datetime, timezone
from sqlalchemy import Column, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=True, index=True)
    title = Column(String(200), nullable=False)
    category = Column(String(50), default="Electricity", nullable=False)  # Electricity, Water, Wi-Fi, Food & Mess, Salaries & Staff, Maintenance & Repairs, Rent / Lease, Other
    amount = Column(Float, nullable=False, default=0.0)
    expense_date = Column(Date, nullable=False)
    billing_month = Column(String(7), nullable=False, index=True)  # Format: YYYY-MM
    payment_mode = Column(String(30), default="UPI", nullable=False)  # UPI, Cash, Bank Transfer, Cheque, Card, Other
    reference_number = Column(String(100), nullable=True)  # Bill invoice / receipt number
    receipt_document = Column(String(255), nullable=True)  # Uploaded receipt filename
    notes = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    owner = relationship("User", backref="expenses")
    pg = relationship("PG", backref="expenses")

    def __repr__(self) -> str:
        return f"<Expense id={self.id} title='{self.title}' amount={self.amount} category='{self.category}'>"
