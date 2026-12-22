from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.notice import Notice
from app.models.pg import PG
from app.models.user import User
from app.schemas.notice import NoticeCreate, NoticeResponse, NoticeUpdate
from app.utils.deps import get_current_user

router = APIRouter(prefix="/notices", tags=["Notice Board & Announcements"])


def get_user_notice(notice_id: int, user_id: int, db: Session) -> Notice:
    """Fetch a notice verifying owner matches current user."""
    notice = db.query(Notice).filter(Notice.id == notice_id, Notice.owner_id == user_id).first()
    if not notice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notice not found or unauthorized.",
        )
    return notice


def to_notice_response(notice: Notice) -> NoticeResponse:
    return NoticeResponse(
        id=notice.id,
        pg_id=notice.pg_id,
        pg_name=notice.pg.name if notice.pg else "All Properties",
        title=notice.title,
        message=notice.message,
        category=notice.category,
        priority=notice.priority,
        is_pinned=notice.is_pinned,
        created_at=notice.created_at,
        expires_at=notice.expires_at,
    )


@router.get("", response_model=List[NoticeResponse])
def list_notices(
    pg_id: Optional[int] = Query(None, description="Filter by PG property ID"),
    category: Optional[str] = Query(None, description="Filter by category"),
    priority: Optional[str] = Query(None, description="Filter by priority"),
    search: Optional[str] = Query(None, description="Search in title or message"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieve all notices published by the logged-in user.
    """
    query = db.query(Notice).filter(Notice.owner_id == current_user.id)

    if pg_id is not None:
        # Include notices targeting this PG specifically OR all properties (pg_id is None)
        query = query.filter(or_(Notice.pg_id == pg_id, Notice.pg_id.is_(None)))

    if category and category.strip() and category.lower() != "all":
        query = query.filter(func.lower(Notice.category) == category.strip().lower())

    if priority and priority.strip() and priority.lower() != "all":
        query = query.filter(func.lower(Notice.priority) == priority.strip().lower())

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(Notice.title).like(term),
                func.lower(Notice.message).like(term),
            )
        )

    # Pinned notices first, then newest
    notices = query.order_by(
        Notice.is_pinned.desc(),
        Notice.created_at.desc(),
        Notice.id.desc(),
    ).all()

    return [to_notice_response(n) for n in notices]


@router.post("", response_model=NoticeResponse, status_code=status.HTTP_201_CREATED)
def create_notice(
    payload: NoticeCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Publish a new digital notice or circular.
    """
    if payload.pg_id is not None:
        pg = db.query(PG).filter(PG.id == payload.pg_id, PG.owner_id == current_user.id).first()
        if not pg:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Property not found or unauthorized.",
            )

    notice = Notice(
        owner_id=current_user.id,
        pg_id=payload.pg_id,
        title=payload.title.strip(),
        message=payload.message.strip(),
        category=payload.category.strip(),
        priority=payload.priority.strip(),
        is_pinned=payload.is_pinned,
        expires_at=payload.expires_at,
        created_at=datetime.now(timezone.utc),
    )
    db.add(notice)
    db.commit()
    db.refresh(notice)

    return to_notice_response(notice)


@router.get("/{notice_id}", response_model=NoticeResponse)
def get_notice(
    notice_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieve single notice details.
    """
    notice = get_user_notice(notice_id, current_user.id, db)
    return to_notice_response(notice)


@router.put("/{notice_id}", response_model=NoticeResponse)
def update_notice(
    notice_id: int,
    payload: NoticeUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Update notice content or toggle pin status.
    """
    notice = get_user_notice(notice_id, current_user.id, db)

    if payload.pg_id is not None:
        if payload.pg_id == 0:
            notice.pg_id = None
        else:
            pg = db.query(PG).filter(PG.id == payload.pg_id, PG.owner_id == current_user.id).first()
            if not pg:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
            notice.pg_id = payload.pg_id

    if payload.title is not None:
        notice.title = payload.title.strip()
    if payload.message is not None:
        notice.message = payload.message.strip()
    if payload.category is not None:
        notice.category = payload.category.strip()
    if payload.priority is not None:
        notice.priority = payload.priority.strip()
    if payload.is_pinned is not None:
        notice.is_pinned = payload.is_pinned
    if payload.expires_at is not None:
        notice.expires_at = payload.expires_at

    db.commit()
    db.refresh(notice)

    return to_notice_response(notice)


@router.delete("/{notice_id}", status_code=status.HTTP_200_OK)
def delete_notice(
    notice_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Delete a notice.
    """
    notice = get_user_notice(notice_id, current_user.id, db)
    db.delete(notice)
    db.commit()
    return {"message": "Notice deleted successfully", "id": notice_id}
