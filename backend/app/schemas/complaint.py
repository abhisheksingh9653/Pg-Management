from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class ComplaintBase(BaseModel):
    pg_id: int = Field(..., description="Target PG property ID")
    customer_id: Optional[int] = Field(None, description="Optional associated resident ID")
    room_no: str = Field(..., min_length=1, max_length=50, description="Room number")
    title: str = Field(..., min_length=3, max_length=200, description="Brief summary of the issue")
    category: str = Field(default="Plumbing", description="Plumbing, Electrical, Wi-Fi, Cleaning, Carpentry, Other")
    priority: str = Field(default="Medium", description="Low, Medium, High, Urgent")
    description: Optional[str] = Field(None, description="Detailed explanation of the issue")


class ComplaintCreate(ComplaintBase):
    pass


class ComplaintUpdate(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = Field(None, description="Open, In Progress, Resolved")
    description: Optional[str] = None
    resolution_notes: Optional[str] = None


class ComplaintResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pg_id: int
    pg_name: Optional[str] = None
    customer_id: Optional[int] = None
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    room_no: str
    title: str
    category: str
    priority: str
    status: str
    description: Optional[str] = None
    resolution_notes: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None


class ComplaintStatsResponse(BaseModel):
    total: int = 0
    open: int = 0
    in_progress: int = 0
    resolved: int = 0
    urgent: int = 0
