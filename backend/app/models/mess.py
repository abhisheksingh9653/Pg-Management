from datetime import date, datetime
from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class MessMenu(Base):
    """
    Weekly meal menu scheduled for a PG property across days of the week and meal slots.
    """
    __tablename__ = "mess_menus"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)

    day_of_week = Column(String(20), nullable=False, index=True)  # Monday, Tuesday, ..., Sunday
    meal_type = Column(String(20), nullable=False, index=True)    # Breakfast, Lunch, Snacks, Dinner
    title = Column(String(100), nullable=False)                   # e.g. "Masala Dosa & Sambar"
    items_description = Column(Text, nullable=True)               # e.g. "Masala Dosa, Coconut Chutney, Tomato Chutney, Filter Coffee"
    dietary_type = Column(String(20), default="Veg")              # Veg, Non-Veg, Egg
    is_special = Column(Boolean, default=False)                   # True for Sunday feasts / festival meals
    timings = Column(String(50), nullable=True)                   # e.g. "07:30 AM - 09:30 AM"

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    pg = relationship("PG", backref="mess_menus")
    owner = relationship("User", backref="mess_menus")


class MealAttendance(Base):
    """
    Meal headcount and individual resident attendance recording.
    """
    __tablename__ = "meal_attendances"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)

    date = Column(Date, nullable=False, index=True, default=date.today)
    meal_type = Column(String(20), nullable=False, index=True)  # Breakfast, Lunch, Snacks, Dinner
    status = Column(String(20), default="Attended")             # Attended, Skipped, Leave
    marked_by = Column(String(50), default="Caretaker")         # Resident, Caretaker, System
    notes = Column(String(255), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    customer = relationship("Customer", backref="meal_attendances")
    pg = relationship("PG", backref="meal_attendances")


class MealLeave(Base):
    """
    Resident planned meal opt-outs or multi-day leave applications with mess rebate tracking.
    """
    __tablename__ = "meal_leaves"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)

    start_date = Column(Date, nullable=False, index=True)
    end_date = Column(Date, nullable=False, index=True)
    meals_affected = Column(String(50), default="All")          # All, Lunch Only, Dinner Only, etc.
    total_days = Column(Integer, default=1)
    reason = Column(String(255), nullable=True)                 # e.g. "Going home for festival"

    status = Column(String(20), default="Pending", index=True)  # Pending, Approved, Rejected, Cancelled
    rebate_eligible = Column(Boolean, default=False)
    rebate_amount_per_day = Column(Float, default=100.0)
    total_rebate_amount = Column(Float, default=0.0)
    is_rebate_credited = Column(Boolean, default=False)
    admin_notes = Column(String(255), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    customer = relationship("Customer", backref="meal_leaves")
    pg = relationship("PG", backref="meal_leaves")
