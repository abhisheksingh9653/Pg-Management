from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class CommunicationLog(Base):
    __tablename__ = "communication_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    pg_id = Column(Integer, ForeignKey("pgs.id", ondelete="SET NULL"), nullable=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True)

    recipient_name = Column(String(100), nullable=False)
    recipient_phone = Column(String(20), nullable=False)
    recipient_email = Column(String(255), nullable=True)

    # message_type: rent_reminder, overdue_notice, payment_receipt, welcome_kit, custom_notice
    message_type = Column(String(50), nullable=False, default="rent_reminder", index=True)

    # channel: whatsapp, email, both
    channel = Column(String(20), nullable=False, default="whatsapp")

    subject = Column(String(255), nullable=True)
    message_body = Column(Text, nullable=False)
    whatsapp_url = Column(Text, nullable=True)

    # status: sent, delivered, failed
    status = Column(String(20), nullable=False, default="sent")

    sent_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    error_message = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)

    # Relationships
    user = relationship("User")
    pg = relationship("PG")
    customer = relationship("Customer")

    def __repr__(self):
        return f"<CommunicationLog id={self.id} type='{self.message_type}' recipient='{self.recipient_name}' channel='{self.channel}'>"
