from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base


class Room(Base):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="CASCADE"), nullable=False, index=True)
    room_number = Column(String(20), nullable=False, index=True)
    floor = Column(String(50), nullable=False, default="1st Floor")
    sharing_type = Column(Integer, nullable=False, default=2)  # 1 (Single), 2 (Double), 3 (Triple), 4 (Four)
    base_rent = Column(Float, nullable=False, default=0.0)
    has_attached_bathroom = Column(Boolean, default=True, nullable=False)
    has_ac = Column(Boolean, default=False, nullable=False)
    has_balcony = Column(Boolean, default=False, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint("pg_id", "room_number", name="uq_pg_room_number"),
    )

    # Relationship to PG
    pg = relationship("PG", back_populates="rooms")

    def __repr__(self) -> str:
        return f"<Room id={self.id} pg_id={self.pg_id} room_number='{self.room_number}' sharing={self.sharing_type}>"
