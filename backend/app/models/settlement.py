from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class Settlement(Base):
    __tablename__ = "settlements"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="SET NULL"), nullable=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)

    # Serial Number e.g. CLR-202610-0001
    settlement_number = Column(String(50), unique=True, nullable=False, index=True)

    # Status: pending, under_inspection, approved, refunded, forfeited
    status = Column(String(30), nullable=False, default="pending", index=True)

    notice_date = Column(Date, nullable=True)
    vacate_date = Column(Date, nullable=False)

    # Room handover & physical inspection
    keys_returned = Column(Boolean, default=True, nullable=False)
    room_inspection_passed = Column(Boolean, default=True, nullable=False)
    inspection_notes = Column(Text, nullable=True)
    inventory_checklist = Column(Text, nullable=True)  # e.g. "Keys: OK; Fan: OK; Geyser: OK; AC Remote: OK"

    # Financial settlement calculations
    security_deposit_held = Column(Float, nullable=False, default=0.0)
    unpaid_rent_deduction = Column(Float, nullable=False, default=0.0)
    utility_charges_deduction = Column(Float, nullable=False, default=0.0)
    damage_repair_deduction = Column(Float, nullable=False, default=0.0)
    cleaning_charges_deduction = Column(Float, nullable=False, default=0.0)
    other_deductions = Column(Float, nullable=False, default=0.0)
    deduction_reasons = Column(Text, nullable=True)

    # Net Refund = security_deposit_held - (all deductions)
    net_refund_amount = Column(Float, nullable=False, default=0.0)

    # Payout details
    refund_payment_mode = Column(String(30), nullable=True)  # UPI, Bank Transfer, Cash, Cheque
    refund_transaction_ref = Column(String(100), nullable=True)  # UTR / Cheque No
    refund_paid_date = Column(Date, nullable=True)
    tenant_bank_account = Column(String(100), nullable=True)  # Forwarding UPI / Bank Details
    tenant_forwarding_address = Column(String(255), nullable=True)
    cleared_by = Column(String(100), nullable=True)  # Manager / Warden name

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
    user = relationship("User")
    pg = relationship("PG")
    customer = relationship("Customer")

    def __repr__(self):
        return f"<Settlement id={self.id} ref='{self.settlement_number}' cust_id={self.customer_id} status='{self.status}' refund={self.net_refund_amount}>"
