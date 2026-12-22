from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class Complaint(Base):
    __tablename__ = "complaints"

    id = Column(Integer, primary_key=True, index=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True)
    room_no = Column(String(50), nullable=False)
    title = Column(String(200), nullable=False)
    category = Column(String(50), default="Plumbing", nullable=False)  # Plumbing, Electrical, Wi-Fi, Cleaning, Carpentry, Other
    priority = Column(String(20), default="Medium", nullable=False)  # Low, Medium, High, Urgent
    status = Column(String(20), default="Open", nullable=False)  # Open, In Progress, Resolved
    description = Column(Text, nullable=True)
    resolution_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    resolved_at = Column(DateTime, nullable=True)

    # Relationships
    pg = relationship("PG", backref="complaints")
    customer = relationship("Customer", backref="complaints")
