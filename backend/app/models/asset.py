"""
SQLAlchemy Models for Asset & Inventory Management Desk
Tracks room and property assets, appliances, warranty periods, maintenance logs, and physical audits.
"""

from datetime import datetime, date
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Date,
    DateTime,
    ForeignKey,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


class PGAsset(Base):
    __tablename__ = "pg_assets"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    asset_tag = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    category = Column(String(50), nullable=False)  # "Electronics & Appliances", "Furniture & Fixtures", "Plumbing & Sanitary", "Kitchen & Dining", "Safety & Security", "Network & IT"
    location_type = Column(String(30), default="Room", nullable=False)  # "Room", "Common Area", "Kitchen", "Dining Hall", "Reception & Lobby", "Terrace & Rooftop"
    room_number = Column(String(20), nullable=True, index=True)
    brand = Column(String(50), nullable=True)
    model_number = Column(String(100), nullable=True)
    serial_number = Column(String(100), nullable=True)
    purchase_date = Column(Date, nullable=True)
    purchase_cost = Column(Float, default=0.0, nullable=False)
    warranty_expiry = Column(Date, nullable=True)
    status = Column(String(30), default="Operational", nullable=False)  # "Operational", "Under Maintenance", "Damaged", "Decommissioned"
    condition = Column(String(30), default="Good", nullable=False)  # "Brand New", "Good", "Fair", "Needs Repair", "Broken"
    last_inspected_at = Column(Date, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    pg = relationship("PG", backref="assets")
    maintenance_logs = relationship(
        "AssetMaintenanceLog",
        back_populates="asset",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="desc(AssetMaintenanceLog.service_date)",
    )
    audit_items = relationship(
        "AssetAuditItem",
        back_populates="asset",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="desc(AssetAuditItem.audit_date)",
    )


class AssetMaintenanceLog(Base):
    __tablename__ = "asset_maintenance_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("pg_assets.id", ondelete="CASCADE"), nullable=False, index=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    service_type = Column(String(50), nullable=False)  # "Routine Servicing", "Breakdown Repair", "Deep Cleaning", "Parts Replacement", "Inspection"
    service_date = Column(Date, nullable=False)
    cost = Column(Float, default=0.0, nullable=False)
    technician_name = Column(String(100), nullable=True)
    technician_phone = Column(String(20), nullable=True)
    work_summary = Column(Text, nullable=False)
    next_service_due = Column(Date, nullable=True)
    synced_expense_id = Column(Integer, ForeignKey("expenses.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    asset = relationship("PGAsset", back_populates="maintenance_logs")
    synced_expense = relationship("Expense")


class AssetAuditItem(Base):
    __tablename__ = "asset_audit_items"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("pg_assets.id", ondelete="CASCADE"), nullable=False, index=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    audit_date = Column(Date, nullable=False)
    audited_by = Column(String(100), nullable=True)
    condition_found = Column(String(30), nullable=False)  # "Functional & Clean", "Minor Wear", "Needs Servicing", "Damaged / Broken", "Missing"
    action_required = Column(String(50), default="None", nullable=False)  # "None", "Schedule Maintenance", "Parts Replacement", "Deduct from Tenant Deposit", "Decommission"
    estimated_penalty = Column(Float, default=0.0, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    asset = relationship("PGAsset", back_populates="audit_items")
