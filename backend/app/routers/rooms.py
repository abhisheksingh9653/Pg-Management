import re
from datetime import datetime, timezone
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.customer import Customer
from app.models.pg import PG
from app.models.room import Room
from app.models.user import User
from app.schemas.room import (
    BedCustomerInfo,
    BedSlot,
    BulkGenerateRooms,
    FloorSection,
    MatrixSummary,
    OccupancyMatrixResponse,
    RoomCreate,
    RoomDetailItem,
    RoomResponse,
    RoomTransferRequest,
    RoomUpdate,
)
from app.utils.deps import get_current_user

router = APIRouter(prefix="/rooms", tags=["Rooms & Bed Allocation Matrix"])


def get_user_pg(pg_id: int, user_id: int, db: Session) -> PG:
    pg = db.query(PG).filter(PG.id == pg_id, PG.owner_id == user_id).first()
    if not pg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found or unauthorized.",
        )
    return pg


def get_user_room(room_id: int, user_id: int, db: Session) -> Room:
    room = (
        db.query(Room)
        .join(PG, Room.pg_id == PG.id)
        .filter(Room.id == room_id, PG.owner_id == user_id)
        .first()
    )
    if not room:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found or unauthorized.",
        )
    return room


def generate_bed_slots(room_number: str, sharing_type: int, occupants: List[Customer]) -> List[BedSlot]:
    """
    Constructs a list of bed slots matching the room's sharing type,
    assigning active occupants to their respective bed labels or sequential slots.
    """
    total_slots = max(sharing_type, len(occupants), 1)
    default_labels = ["Bed-A", "Bed-B", "Bed-C", "Bed-D", "Bed-E", "Bed-F", "Bed-G", "Bed-H"]

    assigned_customers = set()
    slots: List[BedSlot] = []

    # First pass: Match by exact customer.bed_no if specified
    for i in range(total_slots):
        label = default_labels[i] if i < len(default_labels) else f"Bed-{i+1}"
        matched_cust = None
        for c in occupants:
            if c.id not in assigned_customers and c.bed_no:
                clean_c_bed = c.bed_no.strip().lower().replace(" ", "").replace("-", "")
                clean_lbl = label.strip().lower().replace(" ", "").replace("-", "")
                if clean_c_bed == clean_lbl or clean_c_bed == str(i + 1) or clean_c_bed == f"bed{i+1}":
                    matched_cust = c
                    assigned_customers.add(c.id)
                    break

        if matched_cust:
            slots.append(
                BedSlot(
                    bed_no=matched_cust.bed_no or label,
                    is_occupied=True,
                    customer=BedCustomerInfo(
                        id=matched_cust.id,
                        name=matched_cust.name,
                        phone=matched_cust.phone,
                        monthly_rent=matched_cust.monthly_rent,
                        joining_date=matched_cust.joining_date.isoformat(),
                        status=matched_cust.status,
                    ),
                )
            )
        else:
            slots.append(BedSlot(bed_no=label, is_occupied=False, customer=None))

    # Second pass: Place remaining occupants in vacant slots
    remaining = [c for c in occupants if c.id not in assigned_customers]
    rem_idx = 0
    for s in slots:
        if not s.is_occupied and rem_idx < len(remaining):
            c = remaining[rem_idx]
            s.is_occupied = True
            s.bed_no = c.bed_no or s.bed_no
            s.customer = BedCustomerInfo(
                id=c.id,
                name=c.name,
                phone=c.phone,
                monthly_rent=c.monthly_rent,
                joining_date=c.joining_date.isoformat(),
                status=c.status,
            )
            rem_idx += 1

    return slots


@router.get("", response_model=List[RoomResponse])
def list_rooms(
    pg_id: Optional[int] = Query(None, description="Filter by PG property"),
    floor: Optional[str] = Query(None, description="Filter by floor name"),
    search: Optional[str] = Query(None, description="Search room number"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List all configured rooms with real-time occupancy counts.
    """
    query = (
        db.query(Room)
        .join(PG, Room.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
    )

    if pg_id is not None:
        query = query.filter(Room.pg_id == pg_id)

    if floor and floor.strip() and floor.lower() != "all":
        query = query.filter(func.lower(Room.floor) == floor.strip().lower())

    if search and search.strip():
        query = query.filter(Room.room_number.ilike(f"%{search.strip()}%"))

    rooms = query.order_by(Room.floor, Room.room_number).all()

    # Pre-fetch all active occupants for fast in-memory mapping
    active_customers = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id, Customer.status == "active")
        .all()
    )

    occupant_map: Dict[tuple, List[Customer]] = {}
    for c in active_customers:
        key = (c.pg_id, c.room_no.strip().lower())
        occupant_map.setdefault(key, []).append(c)

    results = []
    for r in rooms:
        key = (r.pg_id, r.room_number.strip().lower())
        occ_list = occupant_map.get(key, [])
        occ_count = len(occ_list)
        vac_count = max(0, r.sharing_type - occ_count)

        if occ_count >= r.sharing_type:
            room_status = "Fully Occupied"
        elif occ_count > 0:
            room_status = "Partially Vacant"
        else:
            room_status = "Vacant"

        results.append(
            RoomResponse(
                id=r.id,
                pg_id=r.pg_id,
                pg_name=r.pg.name if r.pg else "Unknown PG",
                room_number=r.room_number,
                floor=r.floor,
                sharing_type=r.sharing_type,
                base_rent=r.base_rent,
                has_attached_bathroom=r.has_attached_bathroom,
                has_ac=r.has_ac,
                has_balcony=r.has_balcony,
                total_beds=r.sharing_type,
                occupied_count=occ_count,
                vacant_count=vac_count,
                status=room_status,
                created_at=r.created_at,
            )
        )

    return results


@router.get("/occupancy-matrix", response_model=OccupancyMatrixResponse)
def get_occupancy_matrix(
    pg_id: Optional[int] = Query(None, description="Optional PG property filter"),
    floor: Optional[str] = Query(None, description="Optional floor filter"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Constructs the interactive floor-by-floor room and bed allocation matrix.
    Also auto-detects rooms from active residents if not explicitly declared in the database.
    """
    pg_name = None
    if pg_id is not None:
        target_pg = get_user_pg(pg_id, current_user.id, db)
        pg_name = target_pg.name

    # 1. Fetch configured rooms
    room_query = (
        db.query(Room)
        .join(PG, Room.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
    )
    if pg_id is not None:
        room_query = room_query.filter(Room.pg_id == pg_id)

    configured_rooms = room_query.all()

    # 2. Fetch all active residents
    cust_query = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id, Customer.status == "active")
    )
    if pg_id is not None:
        cust_query = cust_query.filter(Customer.pg_id == pg_id)

    active_customers = cust_query.all()

    occupants_by_room: Dict[tuple, List[Customer]] = {}
    for c in active_customers:
        key = (c.pg_id, c.room_no.strip().lower())
        occupants_by_room.setdefault(key, []).append(c)

    # 3. Auto-discover any rooms that residents are assigned to but not in Room table
    existing_room_keys = {(r.pg_id, r.room_number.strip().lower()) for r in configured_rooms}
    synthesized_rooms = []

    for (c_pg_id, c_room_str), c_list in occupants_by_room.items():
        if (c_pg_id, c_room_str) not in existing_room_keys:
            # Determine floor estimation (e.g. 101 -> 1st Floor, 201 -> 2nd Floor)
            raw_room = c_list[0].room_no
            first_digit = re.search(r"\d", raw_room)
            floor_est = "1st Floor"
            if first_digit:
                d = first_digit.group(0)
                if d == "1":
                    floor_est = "1st Floor"
                elif d == "2":
                    floor_est = "2nd Floor"
                elif d == "3":
                    floor_est = "3rd Floor"
                elif d == "4":
                    floor_est = "4th Floor"
                elif d == "5":
                    floor_est = "5th Floor"
                elif d == "0":
                    floor_est = "Ground Floor"

            sharing_est = max(2, len(c_list))
            pg_obj = c_list[0].pg
            synthesized_rooms.append(
                Room(
                    id=-1 * len(synthesized_rooms) - 1,
                    pg_id=c_pg_id,
                    room_number=raw_room,
                    floor=floor_est,
                    sharing_type=sharing_est,
                    base_rent=c_list[0].monthly_rent,
                    has_attached_bathroom=True,
                    has_ac=False,
                    has_balcony=False,
                    pg=pg_obj,
                )
            )

    all_rooms = list(configured_rooms) + synthesized_rooms

    if floor and floor.strip() and floor.lower() != "all":
        all_rooms = [r for r in all_rooms if r.floor.strip().lower() == floor.strip().lower()]

    # Sort rooms floor-wise and naturally by room number
    def natural_sort_key(r: Room):
        # Floor priority: Ground Floor = 0, 1st = 1, 2nd = 2...
        f_lower = r.floor.lower()
        if "ground" in f_lower:
            floor_rank = 0
        elif "1" in f_lower:
            floor_rank = 1
        elif "2" in f_lower:
            floor_rank = 2
        elif "3" in f_lower:
            floor_rank = 3
        elif "4" in f_lower:
            floor_rank = 4
        elif "5" in f_lower:
            floor_rank = 5
        else:
            floor_rank = 9

        # Room number digits
        num_part = re.findall(r"\d+", r.room_number)
        num_val = int(num_part[0]) if num_part else 0
        return (floor_rank, r.floor, num_val, r.room_number)

    all_rooms.sort(key=natural_sort_key)

    # 4. Group by Floor
    floors_map: Dict[str, List[RoomDetailItem]] = {}
    total_capacity = 0
    total_occupied = 0

    for r in all_rooms:
        key = (r.pg_id, r.room_number.strip().lower())
        occ_list = occupants_by_room.get(key, [])
        bed_slots = generate_bed_slots(r.room_number, r.sharing_type, occ_list)

        occ_count = sum(1 for s in bed_slots if s.is_occupied)
        vac_count = sum(1 for s in bed_slots if not s.is_occupied)
        total_beds = len(bed_slots)

        total_capacity += total_beds
        total_occupied += occ_count

        if vac_count == 0:
            room_status = "Fully Occupied"
        elif occ_count > 0:
            room_status = f"{vac_count} Bed{'s' if vac_count > 1 else ''} Vacant"
        else:
            room_status = "Completely Empty"

        item = RoomDetailItem(
            id=r.id,
            pg_id=r.pg_id,
            pg_name=r.pg.name if r.pg else "PG Property",
            room_number=r.room_number,
            floor=r.floor,
            sharing_type=r.sharing_type,
            base_rent=r.base_rent,
            has_attached_bathroom=r.has_attached_bathroom,
            has_ac=r.has_ac,
            has_balcony=r.has_balcony,
            total_beds=total_beds,
            occupied_count=occ_count,
            vacant_count=vac_count,
            status=room_status,
            beds=bed_slots,
        )
        floors_map.setdefault(r.floor, []).append(item)

    # Format floors output
    floor_sections: List[FloorSection] = []
    for fl_name, fl_rooms in floors_map.items():
        fl_beds = sum(rm.total_beds for rm in fl_rooms)
        fl_occ = sum(rm.occupied_count for rm in fl_rooms)
        fl_vac = sum(rm.vacant_count for rm in fl_rooms)

        floor_sections.append(
            FloorSection(
                floor_name=fl_name,
                total_rooms=len(fl_rooms),
                total_beds=fl_beds,
                occupied_beds=fl_occ,
                vacant_beds=fl_vac,
                rooms=fl_rooms,
            )
        )

    # Global summary
    total_pgs = (
        db.query(PG)
        .filter(PG.owner_id == current_user.id)
        .count()
    )
    total_vacant = max(0, total_capacity - total_occupied)
    occ_rate = round((total_occupied / total_capacity * 100), 1) if total_capacity > 0 else 0.0

    return OccupancyMatrixResponse(
        pg_id=pg_id,
        pg_name=pg_name,
        summary=MatrixSummary(
            total_properties=total_pgs,
            total_rooms=len(all_rooms),
            total_capacity_beds=total_capacity,
            occupied_beds=total_occupied,
            vacant_beds=total_vacant,
            occupancy_rate_percent=min(100.0, occ_rate),
        ),
        floors=floor_sections,
    )


@router.post("", response_model=RoomResponse, status_code=status.HTTP_201_CREATED)
def create_room(
    payload: RoomCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Configure a new room in a PG property.
    """
    pg = get_user_pg(payload.pg_id, current_user.id, db)

    # Check uniqueness
    existing = (
        db.query(Room)
        .filter(Room.pg_id == payload.pg_id, func.lower(Room.room_number) == payload.room_number.strip().lower())
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Room '{payload.room_number}' already exists in '{pg.name}'.",
        )

    room = Room(
        pg_id=payload.pg_id,
        room_number=payload.room_number.strip(),
        floor=payload.floor.strip(),
        sharing_type=payload.sharing_type,
        base_rent=round(float(payload.base_rent), 2),
        has_attached_bathroom=payload.has_attached_bathroom,
        has_ac=payload.has_ac,
        has_balcony=payload.has_balcony,
    )
    db.add(room)
    db.commit()
    db.refresh(room)

    return RoomResponse(
        id=room.id,
        pg_id=room.pg_id,
        pg_name=pg.name,
        room_number=room.room_number,
        floor=room.floor,
        sharing_type=room.sharing_type,
        base_rent=room.base_rent,
        has_attached_bathroom=room.has_attached_bathroom,
        has_ac=room.has_ac,
        has_balcony=room.has_balcony,
        total_beds=room.sharing_type,
        occupied_count=0,
        vacant_count=room.sharing_type,
        status="Vacant",
        created_at=room.created_at,
    )


@router.post("/bulk-generate", status_code=status.HTTP_201_CREATED)
def bulk_generate_rooms(
    payload: BulkGenerateRooms,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Rapid room generator: creates a sequential batch of rooms on a floor in 1-click.
    """
    pg = get_user_pg(payload.pg_id, current_user.id, db)

    created_count = 0
    skipped_count = 0

    for i in range(payload.count):
        num = payload.start_number + i
        room_no = f"{payload.prefix}{num:02d}" if len(payload.prefix) > 0 and payload.prefix.endswith("0") else f"{payload.prefix}{num}"

        # Check existing
        exists = (
            db.query(Room)
            .filter(Room.pg_id == payload.pg_id, func.lower(Room.room_number) == room_no.lower())
            .first()
        )
        if exists:
            skipped_count += 1
            continue

        room = Room(
            pg_id=payload.pg_id,
            room_number=room_no,
            floor=payload.floor.strip(),
            sharing_type=payload.sharing_type,
            base_rent=round(float(payload.base_rent), 2),
            has_attached_bathroom=payload.has_attached_bathroom,
            has_ac=payload.has_ac,
            has_balcony=payload.has_balcony,
        )
        db.add(room)
        created_count += 1

    db.commit()

    return {
        "message": f"Bulk room generator completed: {created_count} rooms created, {skipped_count} skipped.",
        "pg_id": pg.id,
        "pg_name": pg.name,
        "created_count": created_count,
        "skipped_count": skipped_count,
    }


@router.get("/vacancies")
def list_available_vacancies(
    pg_id: Optional[int] = Query(None, description="Filter by PG property"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns a fast dropdown-ready list of vacant beds across properties for quick transfers or admissions.
    """
    query = (
        db.query(Room)
        .join(PG, Room.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id)
    )
    if pg_id is not None:
        query = query.filter(Room.pg_id == pg_id)

    rooms = query.order_by(Room.pg_id, Room.floor, Room.room_number).all()

    active_customers = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(PG.owner_id == current_user.id, Customer.status == "active")
        .all()
    )

    occupant_map: Dict[tuple, List[Customer]] = {}
    for c in active_customers:
        key = (c.pg_id, c.room_no.strip().lower())
        occupant_map.setdefault(key, []).append(c)

    vacant_slots = []
    for r in rooms:
        key = (r.pg_id, r.room_number.strip().lower())
        occ_list = occupant_map.get(key, [])
        slots = generate_bed_slots(r.room_number, r.sharing_type, occ_list)
        for s in slots:
            if not s.is_occupied:
                vacant_slots.append({
                    "pg_id": r.pg_id,
                    "pg_name": r.pg.name if r.pg else "",
                    "room_id": r.id,
                    "room_number": r.room_number,
                    "floor": r.floor,
                    "bed_no": s.bed_no,
                    "sharing_type": r.sharing_type,
                    "base_rent": r.base_rent,
                    "label": f"{r.pg.name if r.pg else ''} - Room {r.room_number} ({r.floor}) [{s.bed_no}] - ₹{r.base_rent}",
                })

    return vacant_slots


@router.get("/{room_id}", response_model=RoomResponse)
def get_room(
    room_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get single room details.
    """
    room = get_user_room(room_id, current_user.id, db)
    active_count = (
        db.query(Customer)
        .filter(
            Customer.pg_id == room.pg_id,
            func.lower(Customer.room_no) == room.room_number.strip().lower(),
            Customer.status == "active",
        )
        .count()
    )
    vac_count = max(0, room.sharing_type - active_count)
    st = "Fully Occupied" if active_count >= room.sharing_type else ("Partially Vacant" if active_count > 0 else "Vacant")

    return RoomResponse(
        id=room.id,
        pg_id=room.pg_id,
        pg_name=room.pg.name if room.pg else "Unknown PG",
        room_number=room.room_number,
        floor=room.floor,
        sharing_type=room.sharing_type,
        base_rent=room.base_rent,
        has_attached_bathroom=room.has_attached_bathroom,
        has_ac=room.has_ac,
        has_balcony=room.has_balcony,
        total_beds=room.sharing_type,
        occupied_count=active_count,
        vacant_count=vac_count,
        status=st,
        created_at=room.created_at,
    )


@router.put("/{room_id}", response_model=RoomResponse)
def update_room(
    room_id: int,
    payload: RoomUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Update room configuration (floor, sharing type, base rent, amenities).
    """
    room = get_user_room(room_id, current_user.id, db)

    if payload.room_number is not None and payload.room_number.strip():
        new_num = payload.room_number.strip()
        if new_num.lower() != room.room_number.lower():
            # Check unique
            clash = (
                db.query(Room)
                .filter(Room.pg_id == room.pg_id, func.lower(Room.room_number) == new_num.lower())
                .first()
            )
            if clash:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Room '{new_num}' already exists.")
            room.room_number = new_num

    if payload.floor is not None and payload.floor.strip():
        room.floor = payload.floor.strip()

    if payload.sharing_type is not None:
        room.sharing_type = payload.sharing_type

    if payload.base_rent is not None:
        room.base_rent = round(float(payload.base_rent), 2)

    if payload.has_attached_bathroom is not None:
        room.has_attached_bathroom = payload.has_attached_bathroom

    if payload.has_ac is not None:
        room.has_ac = payload.has_ac

    if payload.has_balcony is not None:
        room.has_balcony = payload.has_balcony

    db.commit()
    db.refresh(room)

    active_count = (
        db.query(Customer)
        .filter(
            Customer.pg_id == room.pg_id,
            func.lower(Customer.room_no) == room.room_number.strip().lower(),
            Customer.status == "active",
        )
        .count()
    )
    vac_count = max(0, room.sharing_type - active_count)
    st = "Fully Occupied" if active_count >= room.sharing_type else ("Partially Vacant" if active_count > 0 else "Vacant")

    return RoomResponse(
        id=room.id,
        pg_id=room.pg_id,
        pg_name=room.pg.name if room.pg else "Unknown PG",
        room_number=room.room_number,
        floor=room.floor,
        sharing_type=room.sharing_type,
        base_rent=room.base_rent,
        has_attached_bathroom=room.has_attached_bathroom,
        has_ac=room.has_ac,
        has_balcony=room.has_balcony,
        total_beds=room.sharing_type,
        occupied_count=active_count,
        vacant_count=vac_count,
        status=st,
        created_at=room.created_at,
    )


@router.delete("/{room_id}", status_code=status.HTTP_200_OK)
def delete_room(
    room_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Delete a room. Refuses deletion if active residents reside in this room.
    """
    room = get_user_room(room_id, current_user.id, db)

    active_occupants = (
        db.query(Customer)
        .filter(
            Customer.pg_id == room.pg_id,
            func.lower(Customer.room_no) == room.room_number.strip().lower(),
            Customer.status == "active",
        )
        .all()
    )

    if active_occupants:
        names = ", ".join([c.name for c in active_occupants])
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete Room {room.room_number}. There are {len(active_occupants)} active resident(s) staying in this room: {names}. Please transfer them first.",
        )

    db.delete(room)
    db.commit()
    return {"message": f"Room {room.room_number} deleted successfully.", "id": room_id}


@router.post("/transfer", status_code=status.HTTP_200_OK)
def transfer_resident(
    payload: RoomTransferRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Transfers an active resident to a new property, room, and bed.
    """
    # 1. Fetch resident verifying ownership
    customer = (
        db.query(Customer)
        .join(PG, Customer.pg_id == PG.id)
        .filter(Customer.id == payload.customer_id, PG.owner_id == current_user.id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resident not found.")

    # 2. Verify target PG ownership
    dest_pg = get_user_pg(payload.new_pg_id, current_user.id, db)

    # 3. Check target room capacity
    target_room = (
        db.query(Room)
        .filter(Room.pg_id == payload.new_pg_id, func.lower(Room.room_number) == payload.new_room_no.strip().lower())
        .first()
    )

    if target_room:
        active_in_target = (
            db.query(Customer)
            .filter(
                Customer.pg_id == payload.new_pg_id,
                func.lower(Customer.room_no) == target_room.room_number.strip().lower(),
                Customer.status == "active",
                Customer.id != customer.id,
            )
            .count()
        )
        if active_in_target >= target_room.sharing_type:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Target Room {target_room.room_number} is already fully occupied ({active_in_target}/{target_room.sharing_type} beds).",
            )

    old_location = f"{customer.pg.name if customer.pg else 'PG'} (Room {customer.room_no}, {customer.bed_no or 'Bed'})"
    new_bed = payload.new_bed_no.strip() if payload.new_bed_no else "Bed-A"

    # Prevent duplicate bed allocation in target room
    norm_target_bed = new_bed.lower().replace(" ", "").replace("-", "")
    existing_in_room = (
        db.query(Customer)
        .filter(
            Customer.pg_id == payload.new_pg_id,
            func.lower(Customer.room_no) == payload.new_room_no.strip().lower(),
            Customer.status == "active",
            Customer.id != customer.id,
        )
        .all()
    )
    for occ in existing_in_room:
        if occ.bed_no and occ.bed_no.strip().lower().replace(" ", "").replace("-", "") == norm_target_bed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Room {payload.new_room_no} ({new_bed}) is already occupied by {occ.name}. Please choose another bed.",
            )

    # Apply transfer
    customer.pg_id = payload.new_pg_id
    customer.room_no = payload.new_room_no.strip()
    customer.bed_no = new_bed

    if payload.new_monthly_rent is not None and payload.new_monthly_rent > 0:
        customer.monthly_rent = round(float(payload.new_monthly_rent), 2)

    # Append note log
    timestamp = datetime.now(timezone.utc).strftime("%d-%b-%Y %H:%M")
    transfer_log = f"[{timestamp}] Transferred from {old_location} to {dest_pg.name} (Room {customer.room_no}, {new_bed}). Reason: {payload.reason or 'Room change request'}"
    customer.notes = f"{customer.notes}\n{transfer_log}" if customer.notes else transfer_log

    db.commit()
    db.refresh(customer)

    return {
        "message": f"Resident {customer.name} successfully transferred to Room {customer.room_no} ({new_bed}).",
        "customer_id": customer.id,
        "name": customer.name,
        "new_pg_name": dest_pg.name,
        "new_room_no": customer.room_no,
        "new_bed_no": customer.bed_no,
        "monthly_rent": customer.monthly_rent,
    }
