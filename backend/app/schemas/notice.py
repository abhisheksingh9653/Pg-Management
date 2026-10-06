from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class NoticeBase(BaseModel):
    pg_id: Optional[int] = Field(None, description="Target PG property ID (null means all properties)")
    title: str = Field(..., min_length=3, max_length=200, description="Notice headline")
    message: str = Field(..., min_length=5, description="Full notice content")
    category: str = Field(default="General", description="General, Maintenance, Rules, Event, Urgent Alert")
    priority: str = Field(default="Normal", description="Normal, Important, Urgent")
    is_pinned: bool = Field(default=False, description="Pin notice to the top")
    expires_at: Optional[datetime] = Field(None, description="Optional expiry timestamp")


class NoticeCreate(NoticeBase):
    pass


class NoticeUpdate(BaseModel):
    pg_id: Optional[int] = None
    title: Optional[str] = None
    message: Optional[str] = None
    category: Optional[str] = None
    priority: Optional[str] = None
    is_pinned: Optional[bool] = None
    expires_at: Optional[datetime] = None


class NoticeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pg_id: Optional[int] = None
    pg_name: Optional[str] = None
    title: str
    message: str
    category: str
    priority: str
    is_pinned: bool
    created_at: datetime
    expires_at: Optional[datetime] = None
