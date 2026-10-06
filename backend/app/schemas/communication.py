from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class ReminderCandidate(BaseModel):
    customer_id: int
    pg_id: int
    pg_name: str
    name: str
    phone: str
    email: Optional[str] = None
    room_no: str
    bed_no: Optional[str] = None
    monthly_rent: float
    paid_amount: float
    balance_due: float
    billing_month: str
    due_date: str
    status: str  # "due_soon", "due_today", "overdue", "unpaid", "partially_paid"
    days_overdue: int
    last_reminded_at: Optional[datetime] = None
    suggested_whatsapp_url: str
    preview_message: str


class SendSingleReminderRequest(BaseModel):
    customer_id: int = Field(..., gt=0)
    message_type: str = Field(default="rent_reminder", description="rent_reminder, overdue_notice, payment_receipt, welcome_kit, custom_notice")
    channel: str = Field(default="whatsapp", description="whatsapp, email, both")
    custom_message: Optional[str] = None
    billing_month: Optional[str] = None


class SendBatchRemindersRequest(BaseModel):
    pg_id: Optional[int] = Field(None, description="Optional PG property ID filter")
    billing_month: Optional[str] = Field(None, description="YYYY-MM billing cycle")
    filter_type: str = Field(default="all_dues", description="all_dues, overdue_only, due_soon")
    channel: str = Field(default="whatsapp", description="whatsapp, email, both")


class CommunicationLogResponse(BaseModel):
    id: int
    user_id: int
    pg_id: Optional[int] = None
    pg_name: Optional[str] = None
    customer_id: Optional[int] = None
    recipient_name: str
    recipient_phone: str
    recipient_email: Optional[str] = None
    message_type: str
    channel: str
    subject: Optional[str] = None
    message_body: str
    whatsapp_url: Optional[str] = None
    status: str
    sent_at: datetime
    error_message: Optional[str] = None
    notes: Optional[str] = None


class CommunicationsStatsResponse(BaseModel):
    total_dispatches: int
    dispatches_this_month: int
    rent_reminders_sent: int
    pending_dues_candidates: int
    critical_overdue_candidates: int
    last_dispatch_time: Optional[datetime] = None


class BatchDispatchResponse(BaseModel):
    message: str
    total_candidates: int
    dispatched_count: int
    items: List[CommunicationLogResponse]
