from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.pg import PG
from app.models.user import User
from app.schemas.pg import PGCreate, PGResponse, PGUpdate
from app.utils.deps import get_current_user

router = APIRouter(prefix="/pgs", tags=["PGs"])


def get_pg_customer_count(pg_id: int, db: Session) -> int:
    """Helper to check customer count for a PG if the customers table exists."""
    try:
        result = db.execute(
            text("SELECT COUNT(*) FROM customers WHERE pg_id = :pg_id"),
            {"pg_id": pg_id},
        ).scalar()
        return result or 0
    except Exception:
        db.rollback()
        return 0


@router.get("", response_model=List[PGResponse])
def list_pgs(
    search: Optional[str] = Query(None, description="Search by PG name or city"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (active/inactive)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieve all PGs owned by the logged-in user with optional search and status filtering.
    """
    query = db.query(PG).filter(PG.owner_id == current_user.id)

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(PG.name).like(term),
                func.lower(PG.city).like(term),
            )
        )

    if status_filter and status_filter.strip().lower() in {"active", "inactive"}:
        query = query.filter(PG.status == status_filter.strip().lower())

    pgs = query.order_by(PG.id.desc()).all()

    # Populate customer counts
    response_list = []
    for pg in pgs:
        pg_dict = {
            "id": pg.id,
            "owner_id": pg.owner_id,
            "name": pg.name,
            "address": pg.address,
            "city": pg.city,
            "contact_number": pg.contact_number,
            "description": pg.description,
            "status": pg.status,
            "created_at": pg.created_at,
            "customer_count": get_pg_customer_count(pg.id, db),
        }
        response_list.append(PGResponse(**pg_dict))

    return response_list


@router.post("", response_model=PGResponse, status_code=status.HTTP_201_CREATED)
def create_pg(
    pg_data: PGCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Create a new PG property for the logged-in user.
    Enforces unique name per owner.
    """
    cleaned_name = pg_data.name.strip()

    # Check unique constraint (owner_id, name)
    existing_pg = (
        db.query(PG)
        .filter(
            PG.owner_id == current_user.id,
            func.lower(PG.name) == cleaned_name.lower(),
        )
        .first()
    )
    if existing_pg:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A PG named '{cleaned_name}' already exists in your account.",
        )

    new_pg = PG(
        owner_id=current_user.id,
        name=cleaned_name,
        address=pg_data.address.strip() if pg_data.address else None,
        city=pg_data.city.strip() if pg_data.city else None,
        contact_number=pg_data.contact_number,
        description=pg_data.description.strip() if pg_data.description else None,
        status=pg_data.status,
    )
    db.add(new_pg)
    db.commit()
    db.refresh(new_pg)

    return PGResponse(
        id=new_pg.id,
        owner_id=new_pg.owner_id,
        name=new_pg.name,
        address=new_pg.address,
        city=new_pg.city,
        contact_number=new_pg.contact_number,
        description=new_pg.description,
        status=new_pg.status,
        created_at=new_pg.created_at,
        customer_count=0,
    )


@router.get("/{pg_id}", response_model=PGResponse)
def get_pg(
    pg_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieve details of a specific PG owned by the logged-in user.
    """
    pg = db.query(PG).filter(PG.id == pg_id, PG.owner_id == current_user.id).first()
    if not pg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PG not found.",
        )

    return PGResponse(
        id=pg.id,
        owner_id=pg.owner_id,
        name=pg.name,
        address=pg.address,
        city=pg.city,
        contact_number=pg.contact_number,
        description=pg.description,
        status=pg.status,
        created_at=pg.created_at,
        customer_count=get_pg_customer_count(pg.id, db),
    )


@router.put("/{pg_id}", response_model=PGResponse)
def update_pg(
    pg_id: int,
    pg_update: PGUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Update a PG property owned by the logged-in user.
    """
    pg = db.query(PG).filter(PG.id == pg_id, PG.owner_id == current_user.id).first()
    if not pg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PG not found.",
        )

    if pg_update.name is not None:
        cleaned_name = pg_update.name.strip()
        # Verify unique name per owner
        name_conflict = (
            db.query(PG)
            .filter(
                PG.owner_id == current_user.id,
                PG.id != pg_id,
                func.lower(PG.name) == cleaned_name.lower(),
            )
            .first()
        )
        if name_conflict:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Another PG with the name '{cleaned_name}' already exists in your account.",
            )
        pg.name = cleaned_name

    if pg_update.address is not None:
        pg.address = pg_update.address.strip() if pg_update.address else None

    if pg_update.city is not None:
        pg.city = pg_update.city.strip() if pg_update.city else None

    if pg_update.contact_number is not None:
        pg.contact_number = pg_update.contact_number

    if pg_update.description is not None:
        pg.description = pg_update.description.strip() if pg_update.description else None

    if pg_update.status is not None:
        pg.status = pg_update.status

    db.commit()
    db.refresh(pg)

    return PGResponse(
        id=pg.id,
        owner_id=pg.owner_id,
        name=pg.name,
        address=pg.address,
        city=pg.city,
        contact_number=pg.contact_number,
        description=pg.description,
        status=pg.status,
        created_at=pg.created_at,
        customer_count=get_pg_customer_count(pg.id, db),
    )


@router.delete("/{pg_id}")
def delete_pg(
    pg_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Delete a PG property owned by the logged-in user.
    Blocked if any customers exist in the PG (Section 5.3).
    """
    pg = db.query(PG).filter(PG.id == pg_id, PG.owner_id == current_user.id).first()
    if not pg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PG not found.",
        )

    customer_count = get_pg_customer_count(pg_id, db)
    if customer_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete PG while tenant records exist in this property.",
        )

    db.delete(pg)
    db.commit()

    return {"message": "PG deleted successfully"}
