from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.utils.validators import validate_indian_mobile


class PGBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, description="Name of the PG property")
    address: Optional[str] = Field(None, max_length=255, description="Street address")
    city: Optional[str] = Field(None, max_length=100, description="City")
    contact_number: Optional[str] = Field(None, description="Contact phone number")
    description: Optional[str] = Field(None, description="Additional notes or description")
    status: str = Field("active", description="Property status: active or inactive")

    @field_validator("contact_number")
    @classmethod
    def validate_contact(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        return validate_indian_mobile(v)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        clean_status = v.strip().lower()
        if clean_status not in {"active", "inactive"}:
            raise ValueError("Status must be either 'active' or 'inactive'.")
        return clean_status


class PGCreate(PGBase):
    pass


class PGUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    address: Optional[str] = Field(None, max_length=255)
    city: Optional[str] = Field(None, max_length=100)
    contact_number: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None

    @field_validator("contact_number")
    @classmethod
    def validate_contact(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        return validate_indian_mobile(v)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean_status = v.strip().lower()
        if clean_status not in {"active", "inactive"}:
            raise ValueError("Status must be either 'active' or 'inactive'.")
        return clean_status


class PGResponse(PGBase):
    id: int
    owner_id: int
    created_at: datetime
    customer_count: int = 0

    model_config = ConfigDict(from_attributes=True)
