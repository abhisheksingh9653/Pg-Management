"""
Staff, Housekeeping & Service Task Roster Models
SQLAlchemy 2.0 ORM definitions for PG Management System
"""

from datetime import datetime, date
from typing import Optional, List
from sqlalchemy import Column, Integer, String, Float, Date, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


class StaffMember(Base):
    """
    Tracks PG staff, housekeeping crew, cooks, security guards, and caretakers.
    """
    __tablename__ = "staff_members"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="SET NULL"), nullable=True, index=True)
    name = Column(String(100), nullable=False)
    phone = Column(String(20), nullable=False)
    role = Column(String(50), nullable=False)  # "Housekeeping", "Cook", "Security Guard", "Electrician", "Plumber", "Caretaker"
    shift_timings = Column(String(50), default="Morning (08:00 - 16:00)")
    monthly_salary = Column(Float, default=12000.0)
    status = Column(String(20), default="active")  # "active", "on_leave", "inactive"
    joining_date = Column(Date, default=date.today)
    id_proof_number = Column(String(50), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    pg = relationship("PG", backref="staff_members")
    housekeeping_tasks = relationship("HousekeepingRequest", back_populates="assigned_staff", passive_deletes=True)
    salary_payments = relationship("StaffSalaryPayment", back_populates="staff", cascade="all, delete-orphan", passive_deletes=True)


class HousekeepingRequest(Base):
    """
    Tracks resident room cleaning requests, periodic linen changes, and housekeeping execution.
    """
    __tablename__ = "housekeeping_requests"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    room_number = Column(String(20), nullable=False)
    service_type = Column(String(50), nullable=False)  # "Room Cleaning", "Deep Bathroom Clean", "Bed Linen Change", "Dusting & Mopping", "Trash Disposal"
    requested_date = Column(Date, default=date.today)
    time_slot = Column(String(50), default="Morning (09:00 - 12:00)")  # "Morning (09:00 - 12:00)", "Afternoon (12:00 - 15:00)", "Evening (15:00 - 18:00)"
    special_instructions = Column(Text, nullable=True)
    assigned_staff_id = Column(Integer, ForeignKey("staff_members.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(20), default="Requested")  # "Requested", "Assigned", "In Progress", "Completed", "Cancelled"
    completed_at = Column(DateTime, nullable=True)
    completion_notes = Column(Text, nullable=True)
    rating = Column(Integer, nullable=True)  # 1 to 5 stars
    feedback = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    pg = relationship("PG")
    customer = relationship("Customer")
    assigned_staff = relationship("StaffMember", back_populates="housekeeping_tasks")


class StaffSalaryPayment(Base):
    """
    Tracks monthly staff salary payouts and disbursements.
    """
    __tablename__ = "staff_salary_payments"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    staff_id = Column(Integer, ForeignKey("staff_members.id", ondelete="CASCADE"), nullable=False, index=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="SET NULL"), nullable=True, index=True)
    salary_month = Column(String(7), nullable=False)  # "YYYY-MM"
    amount = Column(Float, nullable=False)
    payment_date = Column(Date, default=date.today)
    payment_mode = Column(String(30), default="UPI")  # "UPI", "Cash", "Bank Transfer"
    transaction_ref = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    staff = relationship("StaffMember", back_populates="salary_payments")
    pg = relationship("PG")
