from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.complaint import Complaint
from app.models.customer import Customer
from app.models.pg import PG
from app.models.user import User
from app.schemas.complaint import (
    ComplaintCreate,
    ComplaintResponse,
    ComplaintStatsResponse,
    ComplaintUpdate,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/complaints", tags=["Complaints & Maintenance"])


def get_user_complaint(complaint_id: int, user_id: int, db: Session) -> Complaint:
    """Helper to fetch a complaint and verify ownership via the associated PG."""
    complaint = (
        db.query(Complaint)
        .join(PG, Complaint.pg_id == PG.id)
        .filter(Complaint.id == complaint_id, PG.owner_id == user_id)
        .first()
    )
    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint ticket not found or unauthorized.",
        )
    return complaint


def to_complaint_response(complaint: Complaint) -> ComplaintResponse:
    """Helper to populate pg_name, customer_name, and customer_phone."""
    return ComplaintResponse(
        id=complaint.id,
        pg_id=complaint.pg_id,
        pg_name=complaint.pg.name if complaint.pg else None,
        customer_id=complaint.customer_id,
        customer_name=complaint.customer.name if complaint.customer else None,
        customer_phone=complaint.customer.phone if complaint.customer else None,
        room_no=complaint.room_no,
        title=complaint.title,
        category=complaint.category,
        priority=complaint.priority,
        status=complaint.status,
        description=complaint.description,
        resolution_notes=complaint.resolution_notes,
        created_at=complaint.created_at,
        resolved_at=complaint.resolved_at,
    )


@router.get("", response_model=List[ComplaintResponse])
def list_complaints(
    pg_id: Optional[int] = Query(None, description="Filter by PG property ID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (Open, In Progress, Resolved)"),
    priority_filter: Optional[str] = Query(None, alias="priority", description="Filter by priority (Low, Medium, High, Urgent)"),
    category: Optional[str] = Query(None, description="Filter by category"),
    search: Optional[str] = Query(None, description="Search in title, description, or room"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieve all maintenance tickets and room complaints for the user's properties.
    """
    query = (
        db.query(Complaint)
        .join(PG, Complaint.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
    )

    if pg_id is not None:
        query = query.filter(Complaint.pg_id == pg_id)

    if status_filter and status_filter.strip():
        st_lower = status_filter.strip().lower()
        if st_lower in ("pending", "open"):
            query = query.filter(func.lower(Complaint.status).in_(["open", "pending"]))
        else:
            query = query.filter(func.lower(Complaint.status) == st_lower)

    if priority_filter and priority_filter.strip():
        query = query.filter(func.lower(Complaint.priority) == priority_filter.strip().lower())

    if category and category.strip():
        query = query.filter(func.lower(Complaint.category) == category.strip().lower())

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(Complaint.title).like(term),
                func.lower(Complaint.room_no).like(term),
                func.lower(Complaint.description).like(term),
            )
        )

    # Order by Urgent first, then newest
    complaints = query.order_by(
        Complaint.status.asc(),
        Complaint.id.desc(),
    ).all()

    return [to_complaint_response(c) for c in complaints]


@router.get("/stats", response_model=ComplaintStatsResponse)
def get_complaint_stats(
    pg_id: Optional[int] = Query(None, description="Optional PG property ID filter"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Return high-level complaint counts by status.
    """
    query = (
        db.query(Complaint)
        .join(PG, Complaint.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
    )

    if pg_id is not None:
        query = query.filter(Complaint.pg_id == pg_id)

    all_complaints = query.all()

    total = len(all_complaints)
    open_count = sum(1 for c in all_complaints if c.status.lower() in ("open", "pending"))
    in_prog = sum(1 for c in all_complaints if c.status.lower() == "in progress")
    resolved = sum(1 for c in all_complaints if c.status.lower() == "resolved")
    urgent = sum(1 for c in all_complaints if c.priority.lower() == "urgent" and c.status.lower() != "resolved")

    return ComplaintStatsResponse(
        total=total,
        open=open_count,
        in_progress=in_prog,
        resolved=resolved,
        urgent=urgent,
    )


@router.post("", response_model=ComplaintResponse, status_code=status.HTTP_201_CREATED)
def create_complaint(
    payload: ComplaintCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Log a new maintenance complaint for a room.
    """
    # Verify target PG belongs to the user
    pg = db.query(PG).filter(PG.id == payload.pg_id, PG.owner_id == current_user.id).first()
    if not pg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found or unauthorized.",
        )

    # Verify optional customer belongs to this PG
    if payload.customer_id:
        cust = db.query(Customer).filter(Customer.id == payload.customer_id, Customer.pg_id == pg.id).first()
        if not cust:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Resident not found in this property.",
            )

    complaint = Complaint(
        pg_id=payload.pg_id,
        customer_id=payload.customer_id,
        room_no=payload.room_no.strip(),
        title=payload.title.strip(),
        category=payload.category.strip(),
        priority=payload.priority.strip(),
        status="Open",
        description=payload.description.strip() if payload.description else None,
        created_at=datetime.now(timezone.utc),
    )
    db.add(complaint)
    db.commit()
    db.refresh(complaint)

    return to_complaint_response(complaint)


@router.get("/{complaint_id}", response_model=ComplaintResponse)
def get_complaint(
    complaint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieve single complaint details.
    """
    complaint = get_user_complaint(complaint_id, current_user.id, db)
    return to_complaint_response(complaint)


@router.put("/{complaint_id}", response_model=ComplaintResponse)
def update_complaint(
    complaint_id: int,
    payload: ComplaintUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Update complaint details, status, or add resolution notes.
    """
    complaint = get_user_complaint(complaint_id, current_user.id, db)

    if payload.title is not None:
        complaint.title = payload.title.strip()
    if payload.category is not None:
        complaint.category = payload.category.strip()
    if payload.priority is not None:
        complaint.priority = payload.priority.strip()
    if payload.description is not None:
        complaint.description = payload.description.strip()
    if payload.resolution_notes is not None:
        complaint.resolution_notes = payload.resolution_notes.strip()

    if payload.status is not None:
        new_status = payload.status.strip()
        complaint.status = new_status
        if new_status.lower() == "resolved" and not complaint.resolved_at:
            complaint.resolved_at = datetime.now(timezone.utc)
        elif new_status.lower() != "resolved":
            complaint.resolved_at = None

    db.commit()
    db.refresh(complaint)

    return to_complaint_response(complaint)


@router.delete("/{complaint_id}", status_code=status.HTTP_200_OK)
def delete_complaint(
    complaint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Delete a complaint record.
    """
    complaint = get_user_complaint(complaint_id, current_user.id, db)
    db.delete(complaint)
    db.commit()
    return {"message": "Complaint record deleted successfully", "id": complaint_id}
