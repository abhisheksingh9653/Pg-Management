from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base


class PG(Base):
    __tablename__ = "pgs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    address = Column(String(255), nullable=True)
    city = Column(String(100), nullable=True)
    contact_number = Column(String(20), nullable=True)
    description = Column(Text, nullable=True)
    status = Column(String(20), default="active", nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint("owner_id", "name", name="uq_owner_pg_name"),
    )

    # Relationships
    owner = relationship("User", back_populates="pgs")
    customers = relationship("Customer", back_populates="pg")
    rooms = relationship("Room", back_populates="pg", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<PG id={self.id} name='{self.name}' owner_id={self.owner_id} status='{self.status}'>"
