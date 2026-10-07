"""
Vendor Directory, Maintenance Work Orders & AMC Contracts Model
Milestone 26: Complete procurement, facility operations, contractor directory,
and preventative maintenance lifecycle for PG & Hostel properties.
"""

import random
import string
from datetime import datetime, date, timezone
from sqlalchemy import Column, Integer, String, Text, Float, Date, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


def generate_work_order_number() -> str:
    now = datetime.now(timezone.utc)
    rand_chars = "".join(random.choices(string.digits, k=4))
    return f"WO-{now.strftime('%Y%m')}-{rand_chars}"


def generate_amc_number() -> str:
    now = datetime.now(timezone.utc)
    rand_chars = "".join(random.choices(string.digits, k=4))
    return f"AMC-{now.strftime('%Y%m')}-{rand_chars}"


class Vendor(Base):
    __tablename__ = "vendors"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)

    name = Column(String(100), nullable=False, index=True)
    # Categories: 'Plumbing', 'Electrical', 'Air Conditioning (HVAC)', 'Pest Control',
    # 'Lift / Elevator', 'RO Water Purifier', 'Diesel Generator (DG)', 'Carpentry & Civil', 'Fire Safety', 'Other'
    category = Column(String(50), nullable=False, index=True)
    contact_person = Column(String(100), nullable=True)
    phone = Column(String(20), nullable=False)
    email = Column(String(100), nullable=True)
    address = Column(Text, nullable=True)
    gstin = Column(String(20), nullable=True)
    bank_details = Column(String(150), nullable=True)
    rating = Column(Float, nullable=False, default=5.0)

    # Status: 'Active', 'Inactive', 'Blacklisted'
    status = Column(String(30), nullable=False, default="Active", index=True)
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
    work_orders = relationship("WorkOrder", back_populates="vendor", cascade="all, delete-orphan")
    amc_contracts = relationship("AMCContract", back_populates="vendor", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Vendor id={self.id} name='{self.name}' category='{self.category}' status='{self.status}'>"


class WorkOrder(Base):
    __tablename__ = "work_orders"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    work_order_number = Column(String(50), unique=True, index=True, nullable=False, default=generate_work_order_number)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id", ondelete="SET NULL"), nullable=True, index=True)

    title = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(50), nullable=False, index=True)

    # Priority: 'Low', 'Medium', 'High', 'Critical / Emergency'
    priority = Column(String(30), nullable=False, default="Medium", index=True)

    room_number = Column(String(50), nullable=True)
    related_complaint_id = Column(Integer, ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True)
    related_asset_id = Column(Integer, ForeignKey("pg_assets.id", ondelete="SET NULL"), nullable=True)

    estimated_cost = Column(Float, nullable=False, default=0.0)
    final_cost = Column(Float, nullable=False, default=0.0)

    # Status: 'Draft', 'Assigned / In Progress', 'Completed', 'Cancelled', 'Invoiced & Paid'
    status = Column(String(30), nullable=False, default="Draft", index=True)

    scheduled_date = Column(Date, nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Auto-synced expense when work order is invoiced/settled
    expense_id = Column(Integer, ForeignKey("expenses.id", ondelete="SET NULL"), nullable=True)

    invoice_number = Column(String(60), nullable=True)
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
    vendor = relationship("Vendor", back_populates="work_orders")
    expense = relationship("Expense")

    def __repr__(self) -> str:
        return f"<WorkOrder {self.work_order_number} title='{self.title}' status='{self.status}'>"


class AMCContract(Base):
    __tablename__ = "amc_contracts"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    contract_number = Column(String(50), unique=True, index=True, nullable=False, default=generate_amc_number)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False, index=True)

    title = Column(String(150), nullable=False)
    equipment_name = Column(String(100), nullable=False)  # e.g. 'Schindler 6-Passenger Elevator'
    service_scope = Column(Text, nullable=True)

    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)

    # Service Frequency: 'Monthly', 'Bi-Monthly', 'Quarterly', 'Half-Yearly', 'Annual'
    service_frequency = Column(String(30), nullable=False, default="Monthly")
    annual_fee = Column(Float, nullable=False, default=0.0)

    last_service_date = Column(Date, nullable=True)
    next_service_due = Column(Date, nullable=True)

    # Status: 'Active', 'Expiring Soon', 'Expired', 'Renewed', 'Terminated'
    status = Column(String(30), nullable=False, default="Active", index=True)

    renewal_parent_id = Column(Integer, ForeignKey("amc_contracts.id", ondelete="SET NULL"), nullable=True)
    expense_id = Column(Integer, ForeignKey("expenses.id", ondelete="SET NULL"), nullable=True)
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
    vendor = relationship("Vendor", back_populates="amc_contracts")
    service_logs = relationship("AMCServiceLog", back_populates="amc_contract", cascade="all, delete-orphan")
    expense = relationship("Expense")

    def __repr__(self) -> str:
        return f"<AMCContract {self.contract_number} title='{self.title}' status='{self.status}'>"


class AMCServiceLog(Base):
    __tablename__ = "amc_service_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    amc_id = Column(Integer, ForeignKey("amc_contracts.id", ondelete="CASCADE"), nullable=False, index=True)

    service_date = Column(Date, nullable=False)
    technician_name = Column(String(100), nullable=True)
    work_summary = Column(Text, nullable=False)
    parts_replaced = Column(Text, nullable=True)
    additional_charges = Column(Float, nullable=False, default=0.0)
    supervisor_signoff = Column(String(100), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    amc_contract = relationship("AMCContract", back_populates="service_logs")

    def __repr__(self) -> str:
        return f"<AMCServiceLog id={self.id} amc_id={self.amc_id} date={self.service_date}>"
