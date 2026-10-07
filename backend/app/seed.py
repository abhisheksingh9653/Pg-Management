import sys
from datetime import date, datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models.customer import Customer
from app.models.expense import Expense
from app.models.payment import Payment
from app.models.pg import PG
from app.models.room import Room
from app.models.communication import CommunicationLog
from app.models.settlement import Settlement
from app.models.mess import MessMenu, MealAttendance, MealLeave
from app.models.visitor import VisitorPass
from app.models.utility import ElectricityMeterReading, UtilityBillSplit
from app.models.staff import StaffMember, HousekeepingRequest, StaffSalaryPayment
from app.models.asset import PGAsset, AssetMaintenanceLog, AssetAuditItem
from app.models.parcel import PGParcel
from app.models.onboarding import TenantOnboarding
from app.models.gate_pass import ResidentGatePass
from app.models.inquiry import Inquiry
from app.models.agreement import RentalAgreement, TenantDocument, compute_digital_seal
from app.models.vendor import Vendor, WorkOrder, AMCContract, AMCServiceLog, generate_work_order_number, generate_amc_number
from app.models.access_control import AccessDevice, AccessCredential, AccessLog
from app.models.laundry import LaundryOrder, LinenExchange, LaundryQuota
from app.models.user import User
from app.utils.security import hash_password



def seed_admin_user(db: Session) -> User:
    """Create the initial admin user from environment variables if not already present."""
    existing_user = (
        db.query(User)
        .filter(
            (User.username == settings.ADMIN_USERNAME) | (User.email == settings.ADMIN_EMAIL)
        )
        .first()
    )

    if existing_user:
        print(f"[SEED] Admin user '{existing_user.username}' already exists (ID: {existing_user.id}). Skipping creation.")
        return existing_user

    admin_user = User(
        username=settings.ADMIN_USERNAME,
        email=settings.ADMIN_EMAIL,
        password_hash=hash_password(settings.ADMIN_PASSWORD),
        is_active=True,
    )
    db.add(admin_user)
    db.commit()
    db.refresh(admin_user)

    print(f"[SEED] Initial admin user created successfully:")
    print(f"       Username: {admin_user.username}")
    print(f"       Email:    {admin_user.email}")
    print(f"       Password: {settings.ADMIN_PASSWORD} (from .env)")
    return admin_user


def seed_mess_records(db: Session, admin_user: User, pg: PG, customers: list):
    """Seed comprehensive 7-day weekly menu, today's meal attendance roster, and sample meal leaves."""
    existing_menus = db.query(MessMenu).filter(MessMenu.user_id == admin_user.id).count()
    if existing_menus == 0:
        print(f"[SEED] Creating 7-day weekly mess menu schedule for {pg.name}...")
        menu_items = [
            # Monday
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Monday", meal_type="Breakfast", title="Idli Vada & Sambar", items_description="Steamed idlis, crispy medu vada, coconut chutney, sambar, filter coffee/tea", dietary_type="Veg", timings="07:30 AM - 09:30 AM"),
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Monday", meal_type="Lunch", title="North Indian Thali", items_description="Paneer butter masala, yellow dal tadka, jeera rice, phulkas, cucumber salad, curd", dietary_type="Veg", timings="12:30 PM - 02:30 PM"),
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Monday", meal_type="Dinner", title="Aloo Gobhi & Roti", items_description="Aloo gobhi adraki, dal fry, steamed basmati rice, rotis, gulab jamun", dietary_type="Veg", timings="07:30 PM - 09:45 PM"),
            # Tuesday
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Tuesday", meal_type="Breakfast", title="Poha & Boiled Eggs", items_description="Indori poha with sev, roasted peanuts, boiled eggs / fresh banana, masala chai", dietary_type="Egg", timings="07:30 AM - 09:30 AM"),
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Tuesday", meal_type="Lunch", title="Rajma Chawal Special", items_description="Punjabi rajma masala, fragrant basmati rice, boondi raita, green salad, roasted papad", dietary_type="Veg", timings="12:30 PM - 02:30 PM"),
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Tuesday", meal_type="Dinner", title="Mix Veg Curry & Rice", items_description="Seasonal mix veg in creamy gravy, dal makhani, chapati, steamed rice", dietary_type="Veg", timings="07:30 PM - 09:45 PM"),
            # Wednesday
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Wednesday", meal_type="Breakfast", title="Masala Dosa Feast", items_description="Crispy butter masala dosa, potato masala, tomato chutney, filter coffee", dietary_type="Veg", timings="07:30 AM - 09:30 AM"),
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Wednesday", meal_type="Lunch", title="Chole Bhature & Rice", items_description="Amritsari chole, fluffy bhature or steamed rice, pickled onions, lassi", dietary_type="Veg", timings="12:30 PM - 02:30 PM"),
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Wednesday", meal_type="Dinner", title="Egg Curry / Paneer Bhurji", items_description="Home-style spicy egg curry or paneer bhurji, tawa rotis, steamed rice", dietary_type="Egg", timings="07:30 PM - 09:45 PM"),
            # Thursday
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Thursday", meal_type="Breakfast", title="Aloo Paratha & Curd", items_description="Stuffed spiced aloo parathas, fresh homemade butter, curd, pickle, tea", dietary_type="Veg", timings="07:30 AM - 09:30 AM"),
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Thursday", meal_type="Lunch", title="Kadhi Pakora & Jeera Rice", items_description="Tangy punjabi kadhi with onion pakoras, jeera rice, papad, salad", dietary_type="Veg", timings="12:30 PM - 02:30 PM"),
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Thursday", meal_type="Dinner", title="Soya Chaap Masala & Phulkas", items_description="Tawa soya chaap gravy, dal tadka, phulkas, steamed rice, kheer", dietary_type="Veg", timings="07:30 PM - 09:45 PM"),
            # Friday
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Friday", meal_type="Breakfast", title="Uttapam & Medu Vada", items_description="Onion tomato uttapam, medu vada, sambar, ginger & coconut chutney", dietary_type="Veg", timings="07:30 AM - 09:30 AM"),
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Friday", meal_type="Lunch", title="South Indian Full Meals", items_description="Sambar, rasam, kootu, poriyal, curd, appalam, steamed rice, payasam", dietary_type="Veg", timings="12:30 PM - 02:30 PM"),
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Friday", meal_type="Dinner", title="Veg Fried Rice & Manchurian", items_description="Indo-Chinese veg fried rice, hakka noodles, vegetable manchurian gravy", dietary_type="Veg", is_special=True, timings="07:30 PM - 10:00 PM"),
            # Saturday
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Saturday", meal_type="Breakfast", title="Poori Bhaji & Sooji Halwa", items_description="Hot pooris, spicy aloo bhaji, sooji halwa, filter coffee", dietary_type="Veg", is_special=True, timings="08:00 AM - 10:00 AM"),
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Saturday", meal_type="Lunch", title="Dal Makhani & Naan", items_description="Slow-cooked dal makhani, paneer tikka masala, butter naan, jeera rice", dietary_type="Veg", timings="12:30 PM - 02:30 PM"),
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Saturday", meal_type="Dinner", title="Khichdi & Gujarati Kadhi", items_description="Moong dal khichdi, gujarati sweet-sour kadhi, aloo chokha, papad, achaar", dietary_type="Veg", timings="07:30 PM - 09:30 PM"),
            # Sunday
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Sunday", meal_type="Breakfast", title="Chole Kulche & Sweet Lassi", items_description="Delhi style chole, toasted kulchas, mint chutney, sweet punjabi lassi", dietary_type="Veg", is_special=True, timings="08:30 AM - 10:30 AM"),
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Sunday", meal_type="Lunch", title="Sunday Dum Biryani Feast", items_description="Hyderabadi chicken biryani / paneer dum biryani, mirchi ka salan, onion raita", dietary_type="Non-Veg", is_special=True, timings="12:30 PM - 03:00 PM"),
            MessMenu(user_id=admin_user.id, pg_id=pg.id, day_of_week="Sunday", meal_type="Dinner", title="Pav Bhaji & Tawa Pulao", items_description="Mumbai special butter pav bhaji, tawa pulao, roasted papad, vanilla ice cream", dietary_type="Veg", is_special=True, timings="07:30 PM - 10:00 PM"),
        ]
        db.add_all(menu_items)
        db.commit()

    existing_leaves = db.query(MealLeave).filter(MealLeave.user_id == admin_user.id).count()
    if existing_leaves == 0 and len(customers) >= 3:
        today = date.today()
        print("[SEED] Creating sample meal leaves and attendance...")
        c1, c2, c3 = customers[0], customers[1], customers[2]
        leave1 = MealLeave(
            user_id=admin_user.id,
            pg_id=pg.id,
            customer_id=c3.id,
            start_date=today - timedelta(days=1),
            end_date=today + timedelta(days=3),
            meals_affected="All",
            total_days=5,
            reason="Family wedding in hometown",
            status="Approved",
            rebate_eligible=True,
            rebate_amount_per_day=100.0,
            total_rebate_amount=500.0,
            is_rebate_credited=False,
            admin_notes="Approved by Caretaker. ₹500 rebate credited to next billing cycle.",
        )
        leave2 = MealLeave(
            user_id=admin_user.id,
            pg_id=pg.id,
            customer_id=c1.id,
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=8),
            meals_affected="All",
            total_days=4,
            reason="Diwali festival vacation",
            status="Pending",
            rebate_eligible=True,
            rebate_amount_per_day=100.0,
            total_rebate_amount=400.0,
            is_rebate_credited=False,
            admin_notes=None,
        )
        db.add_all([leave1, leave2])
        db.commit()

        # Attendances for today
        attendances = [
            MealAttendance(user_id=admin_user.id, pg_id=pg.id, customer_id=c1.id, date=today, meal_type="Breakfast", status="Attended", marked_by="Caretaker"),
            MealAttendance(user_id=admin_user.id, pg_id=pg.id, customer_id=c1.id, date=today, meal_type="Lunch", status="Attended", marked_by="Caretaker"),
            MealAttendance(user_id=admin_user.id, pg_id=pg.id, customer_id=c2.id, date=today, meal_type="Breakfast", status="Attended", marked_by="Caretaker"),
            MealAttendance(user_id=admin_user.id, pg_id=pg.id, customer_id=c2.id, date=today, meal_type="Lunch", status="Skipped", marked_by="Resident", notes="Office team lunch"),
            MealAttendance(user_id=admin_user.id, pg_id=pg.id, customer_id=c3.id, date=today, meal_type="Breakfast", status="Leave", marked_by="System", notes="On approved meal leave"),
            MealAttendance(user_id=admin_user.id, pg_id=pg.id, customer_id=c3.id, date=today, meal_type="Lunch", status="Leave", marked_by="System", notes="On approved meal leave"),
        ]
        db.add_all(attendances)
        db.commit()


def seed_visitor_records(db: Session, admin_user: User, pg: PG, customers: list):
    """Seed realistic visitor passes and overnight guest stay requests."""
    existing_visitors = db.query(VisitorPass).filter(VisitorPass.pg_id == pg.id).count()
    if existing_visitors == 0 and len(customers) >= 3:
        print(f"[SEED] Creating sample visitor gate passes and guest stays for {pg.name}...")
        now = datetime.utcnow()
        today = date.today()
        c1, c2, c3 = customers[0], customers[1], customers[2]

        sample_passes = [
            # 1. Approved Overnight Guest Stay - Mother visiting Priya Patel
            VisitorPass(
                pg_id=pg.id,
                customer_id=c2.id,
                pass_code="GP-109244",
                visitor_name="Sunita Patel",
                visitor_phone="9876543110",
                relationship="Parent",
                visit_type="Overnight Stay",
                id_proof_type="Aadhaar",
                id_proof_number="4455 6677 8899",
                expected_arrival=datetime(today.year, today.month, today.day, 14, 0),
                expected_departure=datetime(today.year, today.month, today.day, 10, 0) + timedelta(days=3),
                actual_check_in=datetime(today.year, today.month, today.day, 14, 15),
                actual_check_out=None,
                status="Checked In",
                total_nights=3,
                charge_per_night=500.0,
                total_charges=1500.0,
                is_charge_settled=True,
                purpose="Mother visiting for medical checkup",
                admin_notes="Approved with spot payment receipt. Extra cot provided in Room 101.",
                approved_by=admin_user.username,
            ),
            # 2. Currently Inside PG - Day Visitor for Aarav Sharma
            VisitorPass(
                pg_id=pg.id,
                customer_id=c1.id,
                pass_code="GP-552019",
                visitor_name="Karthik Verma",
                visitor_phone="9876511223",
                relationship="Friend",
                visit_type="Day Visit",
                id_proof_type="Driving License",
                id_proof_number="DL-0420190011223",
                expected_arrival=datetime(today.year, today.month, today.day, 11, 0),
                expected_departure=datetime(today.year, today.month, today.day, 18, 0),
                actual_check_in=datetime(today.year, today.month, today.day, 11, 10),
                actual_check_out=None,
                status="Checked In",
                total_nights=0,
                charge_per_night=0.0,
                total_charges=0.0,
                is_charge_settled=False,
                purpose="Group project study session",
                admin_notes="Gate entry logged at Main Gate reception.",
                approved_by=admin_user.username,
            ),
            # 3. Pending Approval - Overnight stay request for Rohan
            VisitorPass(
                pg_id=pg.id,
                customer_id=c3.id,
                pass_code="GP-772910",
                visitor_name="Rahul Sharma",
                visitor_phone="9876599887",
                relationship="Sibling",
                visit_type="Overnight Stay",
                id_proof_type="Aadhaar",
                id_proof_number="8899 1122 3344",
                expected_arrival=datetime(today.year, today.month, today.day, 16, 0) + timedelta(days=2),
                expected_departure=datetime(today.year, today.month, today.day, 11, 0) + timedelta(days=4),
                actual_check_in=None,
                actual_check_out=None,
                status="Pending",
                total_nights=2,
                charge_per_night=500.0,
                total_charges=1000.0,
                is_charge_settled=False,
                purpose="College campus placement interviews",
                admin_notes="Requested via Resident Portal. Awaiting warden review.",
                approved_by=None,
            ),
            # 4. Checked Out - Past Day visitor
            VisitorPass(
                pg_id=pg.id,
                customer_id=c1.id,
                pass_code="GP-384102",
                visitor_name="Deepak Mehta",
                visitor_phone="9876522334",
                relationship="Colleague",
                visit_type="Day Visit",
                id_proof_type="College ID",
                id_proof_number="COL-2024-883",
                expected_arrival=now - timedelta(days=1, hours=5),
                expected_departure=now - timedelta(days=1, hours=1),
                actual_check_in=now - timedelta(days=1, hours=5),
                actual_check_out=now - timedelta(days=1, hours=1),
                status="Checked Out",
                total_nights=0,
                charge_per_night=0.0,
                total_charges=0.0,
                is_charge_settled=False,
                purpose="Delivering official documents",
                admin_notes="Gate exit verified.",
                approved_by=admin_user.username,
            ),
        ]
        db.add_all(sample_passes)
        db.commit()


def seed_utility_records(db: Session, admin_user: User, pg: PG, customers: list):
    """Seed realistic electricity sub-meter readings and roommate bill splits."""
    existing = db.query(ElectricityMeterReading).filter(ElectricityMeterReading.pg_id == pg.id).count()
    if existing == 0 and len(customers) >= 2:
        print(f"[SEED] Creating sample electricity meter readings and roommate splits for {pg.name}...")
        today = date.today()
        current_cycle = today.strftime("%Y-%m")
        prev_cycle = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")

        c1 = next((c for c in customers if c.room_no == "101"), customers[0])
        c2 = next((c for c in customers if c.room_no == "101" and c.id != c1.id), customers[1])

        # 1. Room 101 - Current Cycle (2 roommates split 50/50)
        reading_101 = ElectricityMeterReading(
            pg_id=pg.id,
            room_number="101",
            meter_number="MTR-101",
            billing_cycle=current_cycle,
            previous_reading=1420.0,
            current_reading=1560.0,
            units_consumed=140.0,
            rate_per_unit=10.0,
            total_amount=1400.0,
            reading_date=today - timedelta(days=2),
            status="Billed",
            notes="October meter audit. Split among Room 101 occupants.",
        )
        db.add(reading_101)
        db.flush()

        # Split 1: Aarav Sharma (Paid)
        split1 = UtilityBillSplit(
            reading_id=reading_101.id,
            customer_id=c1.id,
            pg_id=pg.id,
            room_number="101",
            billing_cycle=current_cycle,
            share_percentage=50.0,
            units_share=70.0,
            amount=700.0,
            status="Paid",
            paid_at=datetime.utcnow() - timedelta(days=1),
            payment_mode="UPI",
            transaction_ref="UPI/UTL/20261005/01",
            notes="Settled via UPI instant payment",
        )
        # Split 2: Priya Patel (Unpaid)
        split2 = UtilityBillSplit(
            reading_id=reading_101.id,
            customer_id=c2.id,
            pg_id=pg.id,
            room_number="101",
            billing_cycle=current_cycle,
            share_percentage=50.0,
            units_share=70.0,
            amount=700.0,
            status="Unpaid",
            notes="Due with October month rent invoice",
        )
        db.add_all([split1, split2])

        # 2. Room 202 - Current Cycle
        c_202 = next((c for c in customers if c.room_no == "202"), None)
        reading_202 = ElectricityMeterReading(
            pg_id=pg.id,
            room_number="202",
            meter_number="MTR-202",
            billing_cycle=current_cycle,
            previous_reading=880.0,
            current_reading=975.0,
            units_consumed=95.0,
            rate_per_unit=10.0,
            total_amount=950.0,
            reading_date=today - timedelta(days=2),
            status="Billed",
            notes="Room 202 regular consumption.",
        )
        db.add(reading_202)
        db.flush()

        if c_202:
            split_202 = UtilityBillSplit(
                reading_id=reading_202.id,
                customer_id=c_202.id,
                pg_id=pg.id,
                room_number="202",
                billing_cycle=current_cycle,
                share_percentage=100.0,
                units_share=95.0,
                amount=950.0,
                status="Unpaid",
                notes="Single occupancy bill",
            )
            db.add(split_202)

        # 3. Room 101 - Previous Month (Fully settled)
        reading_prev = ElectricityMeterReading(
            pg_id=pg.id,
            room_number="101",
            meter_number="MTR-101",
            billing_cycle=prev_cycle,
            previous_reading=1290.0,
            current_reading=1420.0,
            units_consumed=130.0,
            rate_per_unit=10.0,
            total_amount=1300.0,
            reading_date=today - timedelta(days=32),
            status="Paid",
            notes="Previous month bill - all splits settled.",
        )
        db.add(reading_prev)
        db.flush()

        prev_split1 = UtilityBillSplit(
            reading_id=reading_prev.id,
            customer_id=c1.id,
            pg_id=pg.id,
            room_number="101",
            billing_cycle=prev_cycle,
            share_percentage=50.0,
            units_share=65.0,
            amount=650.0,
            status="Paid",
            paid_at=datetime.utcnow() - timedelta(days=28),
            payment_mode="UPI",
            transaction_ref="UPI/UTL/20260905/01",
            notes="Settled on time",
        )
        prev_split2 = UtilityBillSplit(
            reading_id=reading_prev.id,
            customer_id=c2.id,
            pg_id=pg.id,
            room_number="101",
            billing_cycle=prev_cycle,
            share_percentage=50.0,
            units_share=65.0,
            amount=650.0,
            status="Paid",
            paid_at=datetime.utcnow() - timedelta(days=27),
            payment_mode="Cash",
            transaction_ref="CASH-REC-092",
            notes="Cash paid at reception",
        )
        db.add_all([prev_split1, prev_split2])
        db.commit()


def seed_staff_records(db: Session, admin_user: User, pg: PG, customers: list):
    """Seed realistic staff members, housekeeping requests, and salary disbursements."""
    existing_staff = db.query(StaffMember).filter(StaffMember.pg_id == pg.id).count()
    if existing_staff == 0 and len(customers) >= 2:
        print(f"[SEED] Creating sample staff members and housekeeping roster for {pg.name}...")
        today = date.today()
        current_cycle = today.strftime("%Y-%m")
        prev_cycle = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")

        staff1 = StaffMember(
            pg_id=pg.id,
            name="Sunita Devi",
            phone="9876541122",
            role="Housekeeping",
            shift_timings="Morning (08:00 - 16:00)",
            monthly_salary=11500.0,
            status="active",
            joining_date=today - timedelta(days=120),
            id_proof_number="AADHAAR-8839-2041",
            notes="Lead housekeeper for floors 1 to 3.",
        )
        staff2 = StaffMember(
            pg_id=pg.id,
            name="Ramesh Kumar",
            phone="9876541133",
            role="Cook",
            shift_timings="Split (06:00 - 11:00, 17:00 - 21:00)",
            monthly_salary=16000.0,
            status="active",
            joining_date=today - timedelta(days=180),
            id_proof_number="VOTER-ID-DL209384",
            notes="Head cook specializing in North and South Indian menus.",
        )
        staff3 = StaffMember(
            pg_id=pg.id,
            name="Bahadur Singh",
            phone="9876541144",
            role="Security Guard",
            shift_timings="Night (20:00 - 08:00)",
            monthly_salary=13000.0,
            status="active",
            joining_date=today - timedelta(days=90),
            id_proof_number="AADHAAR-9921-5541",
            notes="Gatekeeper and visitor pass checker.",
        )
        staff4 = StaffMember(
            pg_id=pg.id,
            name="Shankar M.",
            phone="9876541155",
            role="Electrician",
            shift_timings="General (10:00 - 18:00)",
            monthly_salary=14000.0,
            status="active",
            joining_date=today - timedelta(days=60),
            id_proof_number="AADHAAR-6622-1109",
            notes="On-call maintenance technician.",
        )
        db.add_all([staff1, staff2, staff3, staff4])
        db.flush()

        # Seed sample housekeeping requests
        c1 = next((c for c in customers if c.room_no == "101"), customers[0])
        c2 = next((c for c in customers if c.room_no == "202"), customers[1])

        # Request 1: Completed with 5-star rating
        req1 = HousekeepingRequest(
            pg_id=pg.id,
            customer_id=c1.id,
            room_number=c1.room_no or "101",
            service_type="Room Cleaning",
            requested_date=today - timedelta(days=1),
            time_slot="Morning (09:00 - 12:00)",
            special_instructions="Please mop under the study desk and vacuum carpet.",
            assigned_staff_id=staff1.id,
            status="Completed",
            completed_at=datetime.utcnow() - timedelta(days=1, hours=2),
            completion_notes="Room swept, mopped, and desk sanitised.",
            rating=5,
            feedback="Prompt and very clean! Great work Sunita.",
        )
        # Request 2: In Progress
        req2 = HousekeepingRequest(
            pg_id=pg.id,
            customer_id=c2.id,
            room_number=c2.room_no or "202",
            service_type="Deep Bathroom Clean",
            requested_date=today,
            time_slot="Afternoon (12:00 - 15:00)",
            special_instructions="Tiles descaling and tap polishing requested.",
            assigned_staff_id=staff1.id,
            status="In Progress",
            completion_notes="Started at 1:15 PM.",
        )
        # Request 3: Requested (Pending assignment)
        req3 = HousekeepingRequest(
            pg_id=pg.id,
            customer_id=c1.id,
            room_number=c1.room_no or "101",
            service_type="Bed Linen Change",
            requested_date=today + timedelta(days=1),
            time_slot="Morning (09:00 - 12:00)",
            special_instructions="Need fresh bedsheet and pillow covers.",
            status="Requested",
        )
        db.add_all([req1, req2, req3])
        db.flush()

        # Seed sample salary disbursement for previous cycle
        salary1 = StaffSalaryPayment(
            staff_id=staff1.id,
            pg_id=pg.id,
            salary_month=prev_cycle,
            amount=11500.0,
            payment_date=today - timedelta(days=5),
            payment_mode="Bank Transfer",
            transaction_ref="NEFT/SAL/20261001/01",
            notes="Previous month salary transferred via NEFT.",
        )
        db.add(salary1)
        db.commit()


def seed_asset_records(db: Session, admin_user: User, pg: PG, customers: list):
    """Seed realistic physical assets, appliances, maintenance logs, and physical audits."""
    existing_assets = db.query(PGAsset).filter(PGAsset.pg_id == pg.id).count()
    if existing_assets == 0:
        print(f"[SEED] Creating sample physical room assets and inventory for {pg.name}...")
        today = date.today()

        # 1. Room 101 - AC
        a1 = PGAsset(
            pg_id=pg.id,
            asset_tag="AST-AC-101",
            name="Voltas 1.5 Ton Split Inverter AC",
            category="Electronics & Appliances",
            location_type="Room",
            room_number="101",
            brand="Voltas",
            model_number="185V Vectra",
            serial_number="VOLT-AC-88912",
            purchase_date=today - timedelta(days=200),
            purchase_cost=34500.0,
            warranty_expiry=today + timedelta(days=530),
            status="Operational",
            condition="Good",
            last_inspected_at=today - timedelta(days=15),
            notes="Mounted on west wall. Includes remote control.",
        )
        # 2. Room 101 - Geyser (Expiring warranty in 5 days)
        a2 = PGAsset(
            pg_id=pg.id,
            asset_tag="AST-GY-101",
            name="Havells 15L Storage Water Geyser",
            category="Electronics & Appliances",
            location_type="Room",
            room_number="101",
            brand="Havells",
            model_number="Monza EC 15L",
            serial_number="HAV-GEY-44211",
            purchase_date=today - timedelta(days=360),
            purchase_cost=7200.0,
            warranty_expiry=today + timedelta(days=5),
            status="Operational",
            condition="Good",
            last_inspected_at=today - timedelta(days=20),
            notes="Attached bathroom geyser. Heating element checked.",
        )
        # 3. Room 101 - Study Furniture Set
        a3 = PGAsset(
            pg_id=pg.id,
            asset_tag="AST-FR-101-1",
            name="Wakefit Study Desk & Ergonomic Chair Set",
            category="Furniture & Fixtures",
            location_type="Room",
            room_number="101",
            brand="Wakefit",
            model_number="Sage Study Unit",
            serial_number="WK-DESK-101-A",
            purchase_date=today - timedelta(days=300),
            purchase_cost=6800.0,
            warranty_expiry=today + timedelta(days=65),
            status="Operational",
            condition="Good",
            last_inspected_at=today - timedelta(days=15),
            notes="Solid wood table with drawer lock.",
        )
        # 4. Room 204 - Daikin AC (Under maintenance / needs repair)
        a4 = PGAsset(
            pg_id=pg.id,
            asset_tag="AST-AC-204",
            name="Daikin 1 Ton 3-Star Split AC",
            category="Electronics & Appliances",
            location_type="Room",
            room_number="204",
            brand="Daikin",
            model_number="FTL35U",
            serial_number="DAIK-AC-90811",
            purchase_date=today - timedelta(days=400),
            purchase_cost=31000.0,
            warranty_expiry=today - timedelta(days=35),
            status="Under Maintenance",
            condition="Needs Repair",
            last_inspected_at=today - timedelta(days=3),
            notes="Cooling coil requires descaling and chemical wash.",
        )
        # 5. Common Area - Front Load Washing Machine
        a5 = PGAsset(
            pg_id=pg.id,
            asset_tag="AST-WM-LOBBY",
            name="Bosch 7.5kg Front Load Commercial Washing Machine",
            category="Electronics & Appliances",
            location_type="Common Area",
            room_number=None,
            brand="Bosch",
            model_number="WAJ2426AIN",
            serial_number="BOSCH-WM-7721",
            purchase_date=today - timedelta(days=150),
            purchase_cost=36000.0,
            warranty_expiry=today + timedelta(days=580),
            status="Operational",
            condition="Good",
            last_inspected_at=today - timedelta(days=10),
            notes="Located in 1st floor laundry utility zone.",
        )
        # 6. Kitchen - Commercial RO Purifier
        a6 = PGAsset(
            pg_id=pg.id,
            asset_tag="AST-RO-KITCHEN",
            name="Aquaguard Commercial 50 LPH RO Water Purifier",
            category="Kitchen & Dining",
            location_type="Kitchen",
            room_number=None,
            brand="Eureka Forbes",
            model_number="Dr. Aquaguard Mega",
            serial_number="EF-RO-11200",
            purchase_date=today - timedelta(days=220),
            purchase_cost=24500.0,
            warranty_expiry=today + timedelta(days=145),
            status="Operational",
            condition="Good",
            last_inspected_at=today - timedelta(days=5),
            notes="Connected to main municipal water feed. 50L/hr capacity.",
        )
        db.add_all([a1, a2, a3, a4, a5, a6])
        db.flush()

        # Maintenance record on RO purifier
        m1 = AssetMaintenanceLog(
            asset_id=a6.id,
            pg_id=pg.id,
            service_type="Routine Servicing",
            service_date=today - timedelta(days=35),
            cost=850.0,
            technician_name="Ramesh (Eureka Forbes Service)",
            technician_phone="9876599112",
            work_summary="Replaced sediment filter, carbon block cartridge, and tested TDS at 68 ppm.",
            next_service_due=today + timedelta(days=145),
        )
        db.add(m1)

        # Audit record on Daikin AC in 204
        au1 = AssetAuditItem(
            asset_id=a4.id,
            pg_id=pg.id,
            audit_date=today - timedelta(days=3),
            audited_by="Caretaker Shankar",
            condition_found="Needs Servicing",
            action_required="Schedule Maintenance",
            estimated_penalty=0.0,
            notes="Airflow weak and room cooling slow. Service booked with Daikin care.",
        )
        db.add(au1)
        db.commit()


def seed_parcel_records(db: Session, admin_user: User, pg: PG, customers: list):
    """Seed realistic resident parcel and courier delivery entries, storage racks, and pickup OTPs."""
    existing_parcels = db.query(PGParcel).filter(PGParcel.pg_id == pg.id).count()
    if existing_parcels == 0 and len(customers) >= 3:
        print(f"[SEED] Creating sample resident parcel delivery records for {pg.name}...")
        now = datetime.utcnow()
        c1, c2, c3 = customers[0], customers[1], customers[2]

        # 1. Aarav Sharma - Amazon (Awaiting Pickup, arrived today)
        p1 = PGParcel(
            pg_id=pg.id,
            customer_id=c1.id,
            carrier="Amazon",
            tracking_number="TBA3091823901",
            package_type="Box / Carton",
            storage_location="Rack A-1",
            pickup_otp="4821",
            status="Awaiting Pickup",
            received_at=now - timedelta(hours=3),
            received_by="Security Guard Mohan",
            notes="Fragile electronics - Handle with care.",
            notification_sent=True,
        )

        # 2. Aarav Sharma - Flipkart (Collected yesterday)
        p2 = PGParcel(
            pg_id=pg.id,
            customer_id=c1.id,
            carrier="Flipkart",
            tracking_number="FMPC092188219",
            package_type="Parcel Bag",
            storage_location="Rack A-3",
            pickup_otp="8192",
            status="Collected",
            received_at=now - timedelta(days=2),
            received_by="Security Guard Mohan",
            collected_at=now - timedelta(days=1, hours=2),
            collected_by=c1.name,
            notes="Clothing order verified with OTP 8192.",
            notification_sent=True,
        )

        # 3. Priya Patel - Blue Dart (Overdue > 3 days)
        p3 = PGParcel(
            pg_id=pg.id,
            customer_id=c2.id,
            carrier="Blue Dart",
            tracking_number="BLUEDART-889012",
            package_type="Box / Carton",
            storage_location="Rack B-2",
            pickup_otp="2934",
            status="Awaiting Pickup",
            received_at=now - timedelta(days=4),
            received_by="Caretaker Shankar",
            notes="Uncollected for 4 days - Overdue automated reminder sent.",
            notification_sent=True,
        )

        # 4. Sneha Reddy - Blinkit / Zepto (Food / Cold Storage)
        p4 = PGParcel(
            pg_id=pg.id,
            customer_id=c3.id,
            carrier="Blinkit / Zepto",
            tracking_number="ZPT-448102",
            package_type="Food / Perishable",
            storage_location="Cold Storage / Fridge",
            pickup_otp="5520",
            status="Awaiting Pickup",
            received_at=now - timedelta(minutes=40),
            received_by="Security Guard Mohan",
            notes="Keep refrigerated until resident collects.",
            notification_sent=True,
        )

        # 5. Priya Patel - DTDC (Collected document)
        p5 = PGParcel(
            pg_id=pg.id,
            customer_id=c2.id,
            carrier="DTDC",
            tracking_number="DTDC-9921445",
            package_type="Document / Envelope",
            storage_location="Lobby Desk",
            pickup_otp="1149",
            status="Collected",
            received_at=now - timedelta(days=5),
            received_by="Caretaker Shankar",
            collected_at=now - timedelta(days=4),
            collected_by=c2.name,
            notes="University marksheets envelope handed over.",
            notification_sent=True,
        )

        db.add_all([p1, p2, p3, p4, p5])
        db.commit()


def seed_onboarding_records(db: Session, admin_user: User, pg: PG, customers: list):
    """Seed resident move-in onboarding records and Form-10 police verification submissions."""
    existing = db.query(TenantOnboarding).filter(TenantOnboarding.pg_id == pg.id).count()
    if existing == 0 and len(customers) >= 3:
        print(f"[SEED] Creating resident move-in onboarding & police verification records for {pg.name}...")
        today = date.today()
        c1, c2, c3 = customers[0], customers[1], customers[2]

        # 1. Aarav Sharma - Verified / Stamped
        o1 = TenantOnboarding(
            pg_id=pg.id,
            customer_id=c1.id,
            police_station_name="Koramangala Police Station (5th Block)",
            police_verification_status="Verified / Stamped",
            submission_date=today - timedelta(days=25),
            verification_date=today - timedelta(days=18),
            acknowledgment_number="KOR/PV/2026/09912",
            permanent_address="#42, 3rd Cross, Civil Lines, Jaipur, Rajasthan - 302006",
            father_or_guardian_name="Rajesh Sharma",
            father_or_guardian_phone="9829012345",
            occupation_type="Software Engineer",
            workplace_or_college="Infosys Ltd, Electronic City",
            work_id_or_student_id="INFY-89211",
            id_document_verified=True,
            police_form_generated=True,
            checkin_checklist="Room keys handed over, AC remote provided, inventory signed off",
            checkin_date=today - timedelta(days=25),
            checkin_by="Property Manager Suresh",
            notes="Police verification completed and stamped copy on file.",
        )

        # 2. Priya Patel - Submitted to Police
        o2 = TenantOnboarding(
            pg_id=pg.id,
            customer_id=c2.id,
            police_station_name="Koramangala Police Station (5th Block)",
            police_verification_status="Submitted to Police",
            submission_date=today - timedelta(days=4),
            acknowledgment_number="KOR/PV/2026/10455",
            permanent_address="Flat 402, Shivalik Heights, Navrangpura, Ahmedabad, Gujarat - 380009",
            father_or_guardian_name="Kishore Patel",
            father_or_guardian_phone="9898012345",
            occupation_type="Financial Analyst",
            workplace_or_college="Deloitte USI, Bellandur",
            work_id_or_student_id="DEL-99014",
            id_document_verified=True,
            police_form_generated=True,
            checkin_checklist="Keys given, sub-meter start reading 0.0 kWh logged",
            checkin_date=today - timedelta(days=6),
            checkin_by="Security Head Mohan",
            notes="Form-10 submitted to local thana. Awaiting physical inspector stamp.",
        )

        # 3. Sneha Reddy - Pending Verification
        o3 = TenantOnboarding(
            pg_id=pg.id,
            customer_id=c3.id,
            police_station_name="Koramangala Police Station (5th Block)",
            police_verification_status="Pending",
            permanent_address="Door No. 12-4-55, Jubilee Hills, Hyderabad, Telangana - 500033",
            father_or_guardian_name="Venkatesh Reddy",
            father_or_guardian_phone="9849012345",
            occupation_type="Corporate Employee",
            workplace_or_college="Amazon Development Centre",
            work_id_or_student_id="AMZ-77192",
            id_document_verified=True,
            police_form_generated=False,
            checkin_checklist="Room inspection completed, keys handed over",
            checkin_date=today - timedelta(days=12),
            checkin_by="Operations Staff",
            notes="Awaiting signature on printed Form-10 declaration.",
        )

        db.add_all([o1, o2, o3])
        db.commit()


def seed_gate_pass_records(db: Session, admin_user: User, pg: PG, customers: list):
    """Seed resident night-out, curfew monitoring, and weekend travel gate passes."""
    existing = db.query(ResidentGatePass).filter(ResidentGatePass.pg_id == pg.id).count()
    if existing == 0 and len(customers) >= 3:
        print(f"[SEED] Creating resident gate pass & curfew movement records for {pg.name}...")
        now = datetime.utcnow()
        c1, c2, c3 = customers[0], customers[1], customers[2]

        # 1. Aarav Sharma - Active Outside (Night-Out Stay, left 3 hours ago, expected back tomorrow 8:00 AM)
        gp1 = ResidentGatePass(
            pg_id=pg.id,
            customer_id=c1.id,
            pass_code="NOP-108234",
            pass_type="Night-Out Stay",
            departure_datetime=now - timedelta(hours=3),
            expected_return_datetime=now + timedelta(hours=14),
            actual_exit_at=now - timedelta(hours=3),
            actual_return_at=None,
            destination_address="Flat 402, Green Glen Layout, Bellandur, Bangalore",
            purpose="Staying at college friend's apartment for weekend project hackathon",
            guardian_contact="9829012345",
            guardian_notified=True,
            status="Out (Active)",
            approved_by="Warden / Manager",
            gate_security_notes="Departed on two-wheeler KA-01-AB-1234. Security pass code verified.",
            created_at=now - timedelta(hours=6),
        )

        # 2. Priya Patel - Curfew Breach! (Expected back 2 hours ago, hasn't returned yet)
        gp2 = ResidentGatePass(
            pg_id=pg.id,
            customer_id=c2.id,
            pass_code="NOP-294018",
            pass_type="Late-Night Entry",
            departure_datetime=now - timedelta(hours=6),
            expected_return_datetime=now - timedelta(hours=2),
            actual_exit_at=now - timedelta(hours=5, minutes=50),
            actual_return_at=None,
            destination_address="Forum Mall, Koramangala & Social Diner",
            purpose="Team dinner outing and late night team celebration",
            guardian_contact="9876543211",
            guardian_notified=True,
            status="Out (Active)",
            approved_by="Warden / Manager",
            gate_security_notes="Curfew breach alert triggered. Automated WhatsApp alert sent to resident.",
            created_at=now - timedelta(hours=8),
        )

        # 3. Sneha Reddy - Upcoming Approved Pass (Weekend Travel / Home Visit, leaving tonight)
        gp3 = ResidentGatePass(
            pg_id=pg.id,
            customer_id=c3.id,
            pass_code="NOP-389104",
            pass_type="Weekend Travel / Home Visit",
            departure_datetime=now + timedelta(hours=4),
            expected_return_datetime=now + timedelta(days=2, hours=10),
            actual_exit_at=None,
            actual_return_at=None,
            destination_address="Door No. 12-4-55, Jubilee Hills, Hyderabad",
            purpose="Family function and festival weekend visit",
            guardian_contact="9849012345",
            guardian_notified=True,
            status="Approved",
            approved_by="Warden / Manager",
            gate_security_notes="Train departure from KSR Bengaluru station at 11:30 PM.",
            created_at=now - timedelta(hours=1),
        )

        # 4. Aarav Sharma - Safely Returned (Office Night Shift earlier this week)
        gp4 = ResidentGatePass(
            pg_id=pg.id,
            customer_id=c1.id,
            pass_code="NOP-482910",
            pass_type="Office Night Shift",
            departure_datetime=now - timedelta(days=3, hours=8),
            expected_return_datetime=now - timedelta(days=2, hours=16),
            actual_exit_at=now - timedelta(days=3, hours=7, minutes=55),
            actual_return_at=now - timedelta(days=2, hours=16, minutes=30),
            destination_address="Infosys Campus, Electronic City Phase 1",
            purpose="Scheduled client production software release deployment",
            guardian_contact="9829012345",
            guardian_notified=False,
            status="Returned",
            approved_by="Warden / Manager",
            gate_security_notes="Clocked in safely at 06:30 AM via main gate biometric.",
            created_at=now - timedelta(days=3, hours=12),
        )

        # 5. Priya Patel - Safely Returned (Weekend Home Visit last week)
        gp5 = ResidentGatePass(
            pg_id=pg.id,
            customer_id=c2.id,
            pass_code="NOP-591230",
            pass_type="Weekend Travel / Home Visit",
            departure_datetime=now - timedelta(days=7),
            expected_return_datetime=now - timedelta(days=5),
            actual_exit_at=now - timedelta(days=7),
            actual_return_at=now - timedelta(days=5, hours=2),
            destination_address="Sector 14, Gurgaon, Haryana",
            purpose="Family visit",
            guardian_contact="9876543211",
            guardian_notified=True,
            status="Returned",
            approved_by="Warden / Manager",
            gate_security_notes="Punched back into premises on schedule.",
            created_at=now - timedelta(days=8),
        )

        db.add_all([gp1, gp2, gp3, gp4, gp5])
        db.commit()


def seed_inquiry_records(db: Session, admin_user: User, pg: PG, customers: list):
    """Seed prospective tenant inquiries, scheduled visits, and bed reservations with token advance."""
    existing = db.query(Inquiry).filter(Inquiry.pg_id == pg.id).count()
    if existing == 0:
        print(f"[SEED] Creating prospective tenant inquiries & bed reservations for {pg.name}...")
        now = datetime.now(timezone.utc)
        today = date.today()

        # 1. New Phone Inquiry: Rohan Verma looking for 2-sharing
        inq1 = Inquiry(
            pg_id=pg.id,
            inquiry_number="INQ-202610-1011",
            prospect_name="Rohan Verma",
            phone="9876543110",
            email="rohan.verma@example.com",
            gender="Male",
            lead_source="Google Maps",
            preferred_sharing="2-Sharing",
            budget_max=8500.0,
            expected_move_in_date=today + timedelta(days=10),
            status="New Inquiry",
            assigned_staff="Operations Manager",
            notes="Working at Oracle tech park. Needs AC 2-sharing room with food included.",
            created_at=now - timedelta(days=1),
        )

        # 2. Site Visit Scheduled: Ananya Deshmukh visiting tomorrow
        inq2 = Inquiry(
            pg_id=pg.id,
            inquiry_number="INQ-202610-2045",
            prospect_name="Ananya Deshmukh",
            phone="9823019888",
            email="ananya.d@example.com",
            gender="Female",
            lead_source="Walk-in",
            preferred_sharing="Single Room",
            budget_max=14000.0,
            expected_move_in_date=today + timedelta(days=7),
            status="Site Visit Scheduled",
            visit_scheduled_at=now + timedelta(days=1, hours=3),
            assigned_staff="Warden",
            next_follow_up_date=today + timedelta(days=1),
            notes="Looking for private balcony single room. Visiting with father tomorrow at 3:00 PM.",
            created_at=now - timedelta(days=2),
        )

        # 3. Bed Reserved (Token Advance Paid): Kartik Iyer holding Room 202 Bed B (Rs. 2000 UPI Token Advance)
        inq3 = Inquiry(
            pg_id=pg.id,
            inquiry_number="INQ-202610-3889",
            prospect_name="Kartik Iyer",
            phone="9845012377",
            email="kartik.iyer@example.com",
            gender="Male",
            lead_source="Referral",
            preferred_sharing="2-Sharing",
            budget_max=9000.0,
            expected_move_in_date=today + timedelta(days=5),
            status="Bed Reserved (Token Paid)",
            visit_conducted_at=now - timedelta(days=1),
            visit_notes="Visited premises yesterday and liked Room 202. Paid Rs. 2,000 token advance via UPI.",
            reserved_room_number="202",
            reserved_bed_number="Bed B",
            token_amount_paid=2000.0,
            token_payment_mode="UPI",
            token_payment_ref="UPI/TKN/2026/99410",
            token_paid_at=now - timedelta(hours=18),
            reservation_valid_until=now + timedelta(days=3),
            token_status="Held",
            assigned_staff="Property Manager",
            notes="Bed reserved until move-in date. Balance deposit and rent to be settled on key handover.",
            created_at=now - timedelta(days=3),
        )

        # 4. Converted Resident: Aarav Sharma (previously converted from Inquiry)
        inq4 = Inquiry(
            pg_id=pg.id,
            inquiry_number="INQ-202609-0812",
            prospect_name="Aarav Sharma",
            phone="9876543210",
            email="aarav.sharma@example.com",
            gender="Male",
            lead_source="JustDial / Web",
            preferred_sharing="2-Sharing",
            budget_max=8000.0,
            expected_move_in_date=today - timedelta(days=30),
            status="Converted to Resident",
            reserved_room_number="101",
            reserved_bed_number="Bed A",
            token_amount_paid=1500.0,
            token_payment_mode="UPI",
            token_payment_ref="UPI/TKN/2026/0812",
            token_paid_at=now - timedelta(days=32),
            token_status="Applied to Rent/Deposit",
            converted_customer_id=customers[0].id if customers else None,
            conversion_date=today - timedelta(days=30),
            notes="Joined smoothly and token advance adjusted into security deposit ledger.",
            created_at=now - timedelta(days=35),
        )

        # 5. Lost Lead: Rahul Gupta (Found other accommodation closer to office)
        inq5 = Inquiry(
            pg_id=pg.id,
            inquiry_number="INQ-202610-0199",
            prospect_name="Rahul Gupta",
            phone="9811099881",
            email="rahul.g@example.com",
            gender="Male",
            lead_source="Phone Call",
            preferred_sharing="3-Sharing",
            budget_max=6000.0,
            expected_move_in_date=today + timedelta(days=2),
            status="Lost / Dropped",
            lost_reason="Selected accommodation closer to office in Whitefield",
            assigned_staff="Front Desk",
            notes="Called back to inform he finalized a hostel walking distance from his tech park.",
            created_at=now - timedelta(days=6),
        )

        db.add_all([inq1, inq2, inq3, inq4, inq5])
        db.commit()


def seed_agreement_records(db: Session, admin_user: User, pg: PG, customers: list):
    """Seed legal 11-month rental agreements, dual signatures, SHA-256 seals, e-stamps, and vault documents."""
    existing = db.query(RentalAgreement).filter(RentalAgreement.pg_id == pg.id).count()
    if existing == 0 and len(customers) >= 3:
        print(f"[SEED] Creating rental agreements and document vault records for {pg.name}...")
        now = datetime.now(timezone.utc)
        today = date.today()
        c1, c2, c3 = customers[0], customers[1], customers[2]

        # 1. Aarav Sharma - Fully Executed 11-Month Agreement
        agr1_num = "AGR-202601-1001"
        seal1 = compute_digital_seal(
            agreement_number=agr1_num,
            pg_id=pg.id,
            customer_id=c1.id,
            rent=8500.0,
            start_date=today - timedelta(days=270),
            end_date=today + timedelta(days=64),
            manager_name="admin",
            resident_name=c1.name,
        )
        agr1 = RentalAgreement(
            pg_id=pg.id,
            customer_id=c1.id,
            agreement_number=agr1_num,
            room_number=c1.room_no or "101",
            bed_number=c1.bed_no or "Bed A",
            start_date=today - timedelta(days=270),
            end_date=today + timedelta(days=64),
            lock_in_period_months=3,
            notice_period_days=30,
            monthly_rent=8500.0,
            security_deposit=17000.0,
            maintenance_charges=500.0,
            utility_terms="Electricity charged as per private submeter reading at Rs. 10 per kWh unit. Water and high-speed Wi-Fi included in base monthly rent.",
            house_rules=(
                "1. Gate closes at 11:00 PM; night-out passes required for overnight absence.\n"
                "2. Non-resident visitors permitted in common areas only between 09:00 AM and 08:00 PM.\n"
                "3. Strictly no smoking, alcohol, narcotics, or hazardous items inside premises.\n"
                "4. Maintain quiet hours between 11:00 PM and 06:00 AM."
            ),
            status="Fully Executed",
            e_stamp_number="IN-KA-990144882200",
            e_stamp_amount=100.0,
            manager_signed_at=now - timedelta(days=270),
            manager_signatory_name="admin",
            resident_signed_at=now - timedelta(days=269),
            resident_signatory_name=c1.name,
            resident_signature_ip="106.51.78.12",
            digital_seal_hash=seal1,
            notes="Original 11-month lease executed with e-stamp duty verification.",
            created_at=now - timedelta(days=270),
        )

        # 2. Priya Patel - Pending Resident Signature
        agr2 = RentalAgreement(
            pg_id=pg.id,
            customer_id=c2.id,
            agreement_number="AGR-202610-2044",
            room_number=c2.room_no or "102",
            bed_number=c2.bed_no or "Bed A",
            start_date=today - timedelta(days=10),
            end_date=today + timedelta(days=324),
            lock_in_period_months=3,
            notice_period_days=30,
            monthly_rent=9000.0,
            security_deposit=18000.0,
            maintenance_charges=0.0,
            utility_terms="Electricity charged as per private submeter reading at Rs. 10 per kWh unit.",
            status="Pending Resident Signature",
            e_stamp_number="IN-KA-778811223344",
            e_stamp_amount=100.0,
            manager_signed_at=now - timedelta(days=10),
            manager_signatory_name="admin",
            notes="Manager pre-signed. Awaiting tenant OTP/digital signature on mobile portal.",
            created_at=now - timedelta(days=10),
        )

        # 3. Sneha Reddy - Expiring in 19 Days (Ready for 1-Click Renewal)
        agr3_num = "AGR-202511-3091"
        seal3 = compute_digital_seal(
            agreement_number=agr3_num,
            pg_id=pg.id,
            customer_id=c3.id,
            rent=8000.0,
            start_date=today - timedelta(days=315),
            end_date=today + timedelta(days=19),
            manager_name="admin",
            resident_name=c3.name,
        )
        agr3 = RentalAgreement(
            pg_id=pg.id,
            customer_id=c3.id,
            agreement_number=agr3_num,
            room_number=c3.room_no or "201",
            bed_number=c3.bed_no or "Bed B",
            start_date=today - timedelta(days=315),
            end_date=today + timedelta(days=19),
            lock_in_period_months=3,
            notice_period_days=30,
            monthly_rent=8000.0,
            security_deposit=16000.0,
            status="Fully Executed",
            e_stamp_number="IN-KA-554433221100",
            e_stamp_amount=100.0,
            manager_signed_at=now - timedelta(days=315),
            manager_signatory_name="admin",
            resident_signed_at=now - timedelta(days=314),
            resident_signatory_name=c3.name,
            resident_signature_ip="49.207.210.88",
            digital_seal_hash=seal3,
            notes="11-month agreement ending soon. Renewal notification dispatched.",
            created_at=now - timedelta(days=315),
        )

        db.add_all([agr1, agr2, agr3])
        db.commit()

    existing_docs = db.query(TenantDocument).filter(TenantDocument.pg_id == pg.id).count()
    if existing_docs == 0 and len(customers) >= 3:
        print(f"[SEED] Creating tenant document vault records for {pg.name}...")
        now = datetime.now(timezone.utc)
        c1, c2, c3 = customers[0], customers[1], customers[2]

        # Seed Tenant Document Vault
        doc1 = TenantDocument(
            pg_id=pg.id,
            customer_id=c1.id,
            document_type="Government ID / Aadhaar",
            document_title="Front & Back Aadhaar Scan (Self-Attested)",
            document_number="XXXX-XXXX-9912",
            file_url="vault/aadhaar_aarav_sharma.pdf",
            verification_status="Verified / Approved",
            verified_by="admin",
            verified_at=now - timedelta(days=265),
            notes="Physical UIDAI card verified during room move-in.",
            created_at=now - timedelta(days=270),
        )
        doc2 = TenantDocument(
            pg_id=pg.id,
            customer_id=c1.id,
            document_type="College / Workplace ID",
            document_title="Infosys Corporate Employee Smartcard",
            document_number="INFY-89211",
            file_url="vault/workid_aarav_infosys.jpg",
            verification_status="Verified / Approved",
            verified_by="admin",
            verified_at=now - timedelta(days=265),
            notes="Verified through employer email intimation.",
            created_at=now - timedelta(days=270),
        )
        doc3 = TenantDocument(
            pg_id=pg.id,
            customer_id=c2.id,
            document_type="Government ID / Aadhaar",
            document_title="Aadhaar Card Copy",
            document_number="XXXX-XXXX-4455",
            file_url="vault/aadhaar_priya_patel.pdf",
            verification_status="Pending Verification",
            notes="Uploaded via resident portal. Awaiting front desk inspection.",
            created_at=now - timedelta(days=9),
        )
        doc4 = TenantDocument(
            pg_id=pg.id,
            customer_id=c3.id,
            document_type="College / Workplace ID",
            document_title="Amazon Tech Badge",
            document_number="AMZ-77192",
            file_url="vault/badge_sneha_amz.jpg",
            verification_status="Verified / Approved",
            verified_by="admin",
            verified_at=now - timedelta(days=300),
            notes="Verified active employment.",
            created_at=now - timedelta(days=310),
        )

        db.add_all([doc1, doc2, doc3, doc4])
        db.commit()


def seed_vendor_records(db: Session, admin_user: User, pg: PG):
    """Seed certified contractors, work orders, AMC contracts, and service visit logs."""
    existing_v = db.query(Vendor).filter(Vendor.pg_id == pg.id).count()
    if existing_v == 0:
        print(f"[SEED] Creating vendors, work orders, and AMC contracts for {pg.name}...")
        now = datetime.now(timezone.utc)
        today = date.today()

        v1 = Vendor(
            pg_id=pg.id,
            name="Apex Elevator Solutions",
            category="Lift / Elevator",
            contact_person="Sunil Sharma",
            phone="9845012345",
            email="support@apexlifts.com",
            address="Plot 14, Industrial Area, Koramangala, Bengaluru",
            gstin="29AABCU9603R1ZM",
            bank_details="HDFC A/c: 50200012345678, IFSC: HDFC0000053",
            rating=4.9,
            status="Active",
            notes="Authorized OEM service partner for Johnson & Schindler passenger elevators.",
            created_at=now - timedelta(days=200),
        )
        v2 = Vendor(
            pg_id=pg.id,
            name="CoolTech HVAC & Refrigeration",
            category="Air Conditioning (HVAC)",
            contact_person="Imran Khan",
            phone="9880198801",
            email="cooltech.blr@gmail.com",
            address="Shop 5, 80 Feet Road, 4th Block, Koramangala",
            gstin="29BBMPI4411Q1ZP",
            rating=4.8,
            status="Active",
            notes="Turnaround time < 4 hours for split AC cooling and refrigerant gas leaks.",
            created_at=now - timedelta(days=180),
        )
        v3 = Vendor(
            pg_id=pg.id,
            name="AquaPure RO & Water Solutions",
            category="RO Water Purifier",
            contact_person="Ganesh Hegde",
            phone="9945233112",
            email="service@aquapurewater.in",
            rating=4.7,
            status="Active",
            notes="Quarterly commercial RO membrane and carbon filter servicing.",
            created_at=now - timedelta(days=150),
        )
        v4 = Vendor(
            pg_id=pg.id,
            name="SafeShield Pest Management",
            category="Pest Control",
            contact_person="Rajesh Babu",
            phone="9731244556",
            rating=5.0,
            status="Active",
            notes="Eco-friendly herbal gel pest control and cockroach eradication.",
            created_at=now - timedelta(days=120),
        )
        v5 = Vendor(
            pg_id=pg.id,
            name="Metro Fast Plumbers & Sanitary",
            category="Plumbing",
            contact_person="Mahesh K",
            phone="9886077123",
            rating=4.6,
            status="Active",
            notes="24/7 emergency water pump, pipeline, and bathroom fitting repairs.",
            created_at=now - timedelta(days=90),
        )

        db.add_all([v1, v2, v3, v4, v5])
        db.flush()

        # Work Orders
        wo1 = WorkOrder(
            work_order_number="WO-202610-1001",
            pg_id=pg.id,
            vendor_id=v5.id,
            title="Overhead Tank Float Valve Replacement & Pressure Test",
            description="Replaced worn float valve on terrace overhead water tank to prevent overflow wastage.",
            category="Plumbing",
            priority="Critical / Emergency",
            room_number="Rooftop Tank",
            estimated_cost=1500.0,
            final_cost=1500.0,
            status="Invoiced & Paid",
            scheduled_date=today - timedelta(days=4),
            completed_at=now - timedelta(days=4),
            invoice_number="INV-METRO-4891",
            notes="Payment settled via UPI and synced to ledger.",
            created_at=now - timedelta(days=5),
        )
        wo2 = WorkOrder(
            work_order_number="WO-202610-1002",
            pg_id=pg.id,
            vendor_id=v2.id,
            title="Room 101 AC Cooling Coil Jet Cleaning & Gas Top-up",
            description="Resident reported inadequate cooling. Outdoor condenser coil washed, R32 gas recharged to 120 PSI.",
            category="Air Conditioning (HVAC)",
            priority="High",
            room_number="101",
            estimated_cost=2200.0,
            final_cost=0.0,
            status="Assigned / In Progress",
            scheduled_date=today + timedelta(days=1),
            notes="Technician visit scheduled for tomorrow morning.",
            created_at=now - timedelta(days=1),
        )
        wo3 = WorkOrder(
            work_order_number="WO-202610-1003",
            pg_id=pg.id,
            vendor_id=None,
            title="2nd Floor Common Corridor LED Batten Light Flickering",
            description="Replace 2 units 20W LED fixtures in east wing passageway.",
            category="Electrical",
            priority="Medium",
            room_number="Floor 2 Corridor",
            estimated_cost=650.0,
            final_cost=0.0,
            status="Draft",
            notes="Awaiting electrician assignment.",
            created_at=now - timedelta(days=2),
        )

        db.add_all([wo1, wo2, wo3])
        db.flush()

        # AMC Contracts
        amc1 = AMCContract(
            contract_number="AMC-202604-5001",
            pg_id=pg.id,
            vendor_id=v1.id,
            title="Comprehensive Annual Passenger Elevator AMC",
            equipment_name="Johnson 8-Passenger Automatic V3F Elevator",
            service_scope="Monthly safety inspection, guide rail lubrication, ARD battery backup testing, and breakdown support within 60 minutes.",
            start_date=today - timedelta(days=180),
            end_date=today + timedelta(days=185),
            service_frequency="Monthly",
            annual_fee=36000.0,
            last_service_date=today - timedelta(days=12),
            next_service_due=today + timedelta(days=18),
            status="Active",
            notes="All breakdown calls and standard consumable parts included.",
            created_at=now - timedelta(days=180),
        )
        amc2 = AMCContract(
            contract_number="AMC-202607-5002",
            pg_id=pg.id,
            vendor_id=v3.id,
            title="Commercial Kitchen & Dining RO Plant AMC",
            equipment_name="Commercial 250 LPH RO + UV Water Treatment Plant",
            service_scope="Quarterly membrane chemical descaling, filter cartridge changes, and water quality TDS lab test certification.",
            start_date=today - timedelta(days=90),
            end_date=today + timedelta(days=275),
            service_frequency="Quarterly",
            annual_fee=14000.0,
            last_service_date=today - timedelta(days=20),
            next_service_due=today + timedelta(days=70),
            status="Active",
            notes="TDS verified below 50 ppm on every cycle.",
            created_at=now - timedelta(days=90),
        )

        db.add_all([amc1, amc2])
        db.flush()

        # AMC Service Logs
        log1 = AMCServiceLog(
            amc_id=amc1.id,
            service_date=today - timedelta(days=12),
            technician_name="Siddharth M",
            work_summary="Monthly routine checkup: Lubricated hoist ropes, verified cabin door safety sensors, tested intercom and ARD battery level.",
            parts_replaced=None,
            additional_charges=0.0,
            supervisor_signoff="admin",
            created_at=now - timedelta(days=12),
        )
        log2 = AMCServiceLog(
            amc_id=amc2.id,
            service_date=today - timedelta(days=20),
            technician_name="Deepak Verma",
            work_summary="Quarterly filter change and sanitization. TDS in: 680 ppm, TDS out: 42 ppm. Operating pressure: 140 PSI.",
            parts_replaced="5 Micron Spun Sediment Filter (20-inch Jumbo)",
            additional_charges=650.0,
            supervisor_signoff="admin",
            created_at=now - timedelta(days=20),
        )

        db.add_all([log1, log2])

def seed_access_control_records(db: Session, admin_user: User, pg: PG, customers: list):
    """Seed smart turnstiles, biometric readers, RFID credentials, and access logs."""
    existing_dev = db.query(AccessDevice).filter(AccessDevice.pg_id == pg.id).count()
    if existing_dev == 0:
        print(f"[SEED] Creating turnstiles, RFID credentials, and telemetry logs for {pg.name}...")
        now = datetime.now(timezone.utc)
        today = date.today()

        d1 = AccessDevice(
            pg_id=pg.id,
            device_name="Main Gate Smart Turnstile (Lane 1)",
            device_code="TRN-GATE-01",
            device_type="Turnstile",
            location="Ground Floor Main Gate",
            ip_address="192.168.1.101",
            status="Online",
            direction_mode="Bi-directional",
            curfew_lockout_enabled=True,
            curfew_start_time="22:30",
            curfew_end_time="06:00",
            emergency_override="Normal",
            created_at=now - timedelta(days=120),
        )
        d2 = AccessDevice(
            pg_id=pg.id,
            device_name="Block A Lift Lobby RFID Door",
            device_code="LCK-LOBBY-01",
            device_type="RFID Door Lock",
            location="Block A 1st Floor Elevator Lobby",
            ip_address="192.168.1.102",
            status="Online",
            direction_mode="Bi-directional",
            curfew_lockout_enabled=False,
            emergency_override="Normal",
            created_at=now - timedelta(days=120),
        )
        d3 = AccessDevice(
            pg_id=pg.id,
            device_name="Dining Hall Biometric Turnstile",
            device_code="TRN-MESS-01",
            device_type="Biometric Fingerprint",
            location="Ground Floor Mess & Dining",
            ip_address="192.168.1.103",
            status="Online",
            direction_mode="Bi-directional",
            curfew_lockout_enabled=False,
            emergency_override="Normal",
            created_at=now - timedelta(days=100),
        )
        d4 = AccessDevice(
            pg_id=pg.id,
            device_name="Rooftop Terrace Emergency Fire Door",
            device_code="LCK-TERRACE-01",
            device_type="RFID Door Lock",
            location="4th Floor Rooftop Access",
            ip_address="192.168.1.104",
            status="Online",
            direction_mode="Exit Only",
            curfew_lockout_enabled=False,
            emergency_override="Normal",
            created_at=now - timedelta(days=80),
        )

        db.add_all([d1, d2, d3, d4])
        db.flush()

        # Seed Credentials
        creds = []
        if len(customers) >= 3:
            c1, c2, c3 = customers[0], customers[1], customers[2]
            cred1 = AccessCredential(
                pg_id=pg.id,
                customer_id=c1.id,
                holder_name=c1.name,
                credential_type="RFID Card",
                card_number="RFID-2610-8801",
                status="Active",
                access_tier="Standard Resident",
                curfew_exempt=False,
                allowed_floors="All",
                issued_at=now - timedelta(days=90),
                notes="Primary encrypted smartcard given upon check-in.",
                created_at=now - timedelta(days=90),
            )
            cred2 = AccessCredential(
                pg_id=pg.id,
                customer_id=c2.id,
                holder_name=c2.name,
                credential_type="Biometric Fingerprint",
                card_number="BIO-2610-9902",
                status="Active",
                access_tier="Standard Resident",
                curfew_exempt=False,
                allowed_floors="Ground, 1, 2",
                issued_at=now - timedelta(days=80),
                notes="Biometric thumb template enrolled.",
                created_at=now - timedelta(days=80),
            )
            cred3 = AccessCredential(
                pg_id=pg.id,
                customer_id=c3.id,
                holder_name=c3.name,
                credential_type="Face Template",
                card_number="FACE-2610-7703",
                status="Active",
                access_tier="VIP All-Access",
                curfew_exempt=True,
                allowed_floors="All",
                issued_at=now - timedelta(days=70),
                notes="Shift doctor / healthcare professional with curfew exemption.",
                created_at=now - timedelta(days=70),
            )
            creds.extend([cred1, cred2, cred3])

        # Staff master key
        staff_cred = AccessCredential(
            pg_id=pg.id,
            holder_name="Ramesh Caretaker (Staff Master)",
            credential_type="RFID Card",
            card_number="RFID-STAFF-001",
            status="Active",
            access_tier="Staff Maintenance",
            curfew_exempt=True,
            allowed_floors="All",
            issued_at=now - timedelta(days=120),
            notes="Property supervisor master maintenance pass.",
            created_at=now - timedelta(days=120),
        )
        creds.append(staff_cred)

        db.add_all(creds)
        db.flush()

        # Seed Access Logs
        logs = [
            AccessLog(
                pg_id=pg.id,
                device_id=d1.id,
                credential_id=creds[0].id if creds else None,
                customer_id=creds[0].customer_id if creds else None,
                raw_card_uid="RFID-2610-8801",
                holder_name="Aarav Sharma",
                direction="Entry",
                access_result="Granted",
                reason="Credential valid & permissions verified.",
                body_temperature=36.5,
                event_time=now - timedelta(hours=3, minutes=15),
            ),
            AccessLog(
                pg_id=pg.id,
                device_id=d1.id,
                credential_id=creds[1].id if len(creds) > 1 else None,
                customer_id=creds[1].customer_id if len(creds) > 1 else None,
                raw_card_uid="BIO-2610-9902",
                holder_name="Priya Patel",
                direction="Entry",
                access_result="Granted",
                reason="Credential valid & permissions verified.",
                body_temperature=36.4,
                event_time=now - timedelta(hours=2, minutes=40),
            ),
            AccessLog(
                pg_id=pg.id,
                device_id=d1.id,
                credential_id=creds[2].id if len(creds) > 2 else None,
                customer_id=creds[2].customer_id if len(creds) > 2 else None,
                raw_card_uid="FACE-2610-7703",
                holder_name="Sneha Reddy",
                direction="Entry",
                access_result="Granted",
                reason="VIP All-Access curfew exempt verified.",
                body_temperature=36.6,
                event_time=now - timedelta(hours=14, minutes=15),
            ),
            AccessLog(
                pg_id=pg.id,
                device_id=d1.id,
                raw_card_uid="RFID-UNKNOWN-99",
                holder_name="Unregistered User",
                direction="Entry",
                access_result="Denied - Unrecognized Credential",
                reason="Card UID not found in authorization directory.",
                event_time=now - timedelta(hours=5, minutes=10),
            ),
            AccessLog(
                pg_id=pg.id,
                device_id=d1.id,
                credential_id=creds[0].id if creds else None,
                customer_id=creds[0].customer_id if creds else None,
                raw_card_uid="RFID-2610-8801",
                holder_name="Aarav Sharma",
                direction="Entry",
                access_result="Denied - Curfew Lockout",
                reason="Curfew window active (22:30 - 06:00). Late entry blocked.",
                event_time=now - timedelta(days=1, hours=3),
            ),
        ]
        db.add_all(logs)
        db.commit()


def seed_laundry_records(db: Session, admin_user: User, pg: PG, customers: list):
    """Seed sample laundry orders, linen hygiene cycles, and resident wash quotas."""
    existing_orders = db.query(LaundryOrder).filter(LaundryOrder.pg_id == pg.id).count()
    if existing_orders == 0:
        print("[SEED] Creating sample laundry orders, linen exchanges, and wash quotas...")
        now = datetime.now(timezone.utc)
        today = date.today()
        month_key = now.strftime("%Y-%m")

        c1 = customers[0] if len(customers) > 0 else None
        c2 = customers[1] if len(customers) > 1 else None
        c3 = customers[2] if len(customers) > 2 else None

        # 1. Monthly Quotas
        for cust in (c1, c2, c3):
            if cust:
                quota = LaundryQuota(
                    pg_id=pg.id,
                    customer_id=cust.id,
                    month_year=month_key,
                    allocated_kg=15.0,
                    used_kg=7.2 if cust == c1 else (3.0 if cust == c2 else 12.5),
                    remaining_kg=7.8 if cust == c1 else (12.0 if cust == c2 else 2.5),
                    extra_spent=0.0 if cust != c3 else 250.0,
                )
                db.add(quota)
        db.flush()

        # 2. Orders
        sample_orders = []
        if c1:
            sample_orders.append(
                LaundryOrder(
                    pg_id=pg.id,
                    customer_id=c1.id,
                    order_number="LND-2610-1011",
                    bag_tag_code="BAG-AS101",
                    service_type="Wash & Iron",
                    status="In Washing Machine",
                    total_pieces=12,
                    total_weight_kg=4.2,
                    shirt_count=5,
                    pant_count=3,
                    innerwear_count=4,
                    quota_free_applied_kg=4.2,
                    billable_weight_kg=0.0,
                    total_amount=0.0,
                    payment_status="Included in Rent",
                    intake_date=now - timedelta(hours=6),
                    expected_delivery_date=today + timedelta(days=2),
                    notes="Office wear shirts, light starch on collars.",
                )
            )
        if c2:
            sample_orders.append(
                LaundryOrder(
                    pg_id=pg.id,
                    customer_id=c2.id,
                    order_number="LND-2610-1022",
                    bag_tag_code="BAG-PP202",
                    service_type="Wash & Fold",
                    status="Ready for Pickup",
                    total_pieces=8,
                    total_weight_kg=3.0,
                    shirt_count=4,
                    pant_count=2,
                    towel_count=2,
                    quota_free_applied_kg=3.0,
                    billable_weight_kg=0.0,
                    total_amount=0.0,
                    payment_status="Included in Rent",
                    intake_date=now - timedelta(days=1, hours=4),
                    expected_delivery_date=today,
                    notes="Bag ready at concierge collection desk counter #2.",
                )
            )
        if c3:
            sample_orders.append(
                LaundryOrder(
                    pg_id=pg.id,
                    customer_id=c3.id,
                    order_number="LND-2610-1033",
                    bag_tag_code="BAG-SR303",
                    service_type="Premium Dry Clean",
                    status="Delivered / Returned",
                    total_pieces=3,
                    total_weight_kg=2.5,
                    shirt_count=2,
                    pant_count=1,
                    express_service=True,
                    quota_free_applied_kg=0.0,
                    billable_weight_kg=2.5,
                    rate_per_kg=60.0,
                    extra_charges=100.0,
                    total_amount=250.0,
                    payment_status="Paid / Ledger Billed",
                    intake_date=now - timedelta(days=2, hours=10),
                    expected_delivery_date=today - timedelta(days=1),
                    actual_delivered_at=now - timedelta(hours=18),
                    rating=5,
                    feedback_notes="Pristine blazer dry cleaning and on-time doorstep delivery!",
                    notes="Delicate silk mix fabrics handled with special dry wash.",
                )
            )
        if c1:
            # Over-quota order
            sample_orders.append(
                LaundryOrder(
                    pg_id=pg.id,
                    customer_id=c1.id,
                    order_number="LND-2610-1044",
                    bag_tag_code="BAG-AS104",
                    service_type="Wash & Iron",
                    status="Drying & Ironing",
                    total_pieces=16,
                    total_weight_kg=8.0,
                    shirt_count=6,
                    pant_count=4,
                    towel_count=2,
                    bedsheet_count=4,
                    quota_free_applied_kg=3.0,
                    billable_weight_kg=5.0,
                    rate_per_kg=50.0,
                    extra_charges=0.0,
                    total_amount=250.0,
                    payment_status="Pending Settlement",
                    intake_date=now - timedelta(hours=16),
                    expected_delivery_date=today + timedelta(days=1),
                    notes="Winter blanket and bed linen included. 5kg excess weight billed.",
                )
            )
        db.add_all(sample_orders)

        # 3. Linen Exchanges
        sample_linen = []
        if c1:
            sample_linen.append(
                LinenExchange(
                    pg_id=pg.id,
                    customer_id=c1.id,
                    room_number=c1.room_no or "101",
                    bed_number=c1.bed_no or "Bed A",
                    cycle_date=today - timedelta(days=3),
                    items_issued="Standard Bedsheet & Pillow Cover",
                    status="Issued / Replaced",
                    cleanliness_rating=5,
                    staff_handler="Lakshmi Housekeeper",
                    notes="Bi-weekly routine linen change. Fresh laundered cotton set given.",
                )
            )
        if c2:
            sample_linen.append(
                LinenExchange(
                    pg_id=pg.id,
                    customer_id=c2.id,
                    room_number=c2.room_no or "202",
                    bed_number=c2.bed_no or "Bed B",
                    cycle_date=today,
                    items_issued="Complete Linen Kit",
                    status="Due",
                    staff_handler="Ramesh Caretaker",
                    notes="Scheduled for afternoon housekeeping change round.",
                )
            )
        if c3:
            sample_linen.append(
                LinenExchange(
                    pg_id=pg.id,
                    customer_id=c3.id,
                    room_number=c3.room_no or "301",
                    bed_number=c3.bed_no or "Bed A",
                    cycle_date=today - timedelta(days=14),
                    items_issued="Quilt Cover & Pillowcases",
                    status="Returned to Laundry",
                    cleanliness_rating=4,
                    staff_handler="Suresh Maintenance",
                    notes="Previous set sent to central laundry for wash cycle.",
                )
            )
        db.add_all(sample_linen)
        db.commit()


def seed_sample_data(db: Session, admin_user: User):
    """Seed realistic properties, residents, and payment transactions for demo."""
    existing_pgs = db.query(PG).filter(PG.owner_id == admin_user.id).count()
    if existing_pgs > 0:
        customers = (
            db.query(Customer)
            .join(PG, Customer.pg_id == PG.id)
            .filter(PG.owner_id == admin_user.id)
            .all()
        )
        pg1 = db.query(PG).filter(PG.owner_id == admin_user.id).first()
        if pg1 and customers:
            seed_mess_records(db, admin_user, pg1, customers)
            seed_visitor_records(db, admin_user, pg1, customers)
            seed_utility_records(db, admin_user, pg1, customers)
            seed_staff_records(db, admin_user, pg1, customers)
            seed_asset_records(db, admin_user, pg1, customers)
            seed_parcel_records(db, admin_user, pg1, customers)
            seed_onboarding_records(db, admin_user, pg1, customers)
            seed_gate_pass_records(db, admin_user, pg1, customers)
            seed_inquiry_records(db, admin_user, pg1, customers)
            seed_agreement_records(db, admin_user, pg1, customers)
            seed_vendor_records(db, admin_user, pg1)
            seed_access_control_records(db, admin_user, pg1, customers)
            seed_laundry_records(db, admin_user, pg1, customers)
            if len(customers) >= 3:
                from app.routers.communications import build_whatsapp_url, generate_rent_reminder_text, generate_welcome_kit_text
                c1, c2, c3 = customers[0], customers[1], customers[2]
                pg1 = c1.pg
                today = date.today()
                current_month = today.strftime("%Y-%m")
                month_clean = current_month.replace("-", "")

                msg1 = generate_rent_reminder_text(
                    name=c2.name,
                    pg_name=pg1.name,
                    room_no=c2.room_no,
                    bed_no=c2.bed_no,
                    monthly_rent=c2.monthly_rent,
                    balance_due=3500.0,
                    billing_month=current_month,
                    is_overdue=True,
                    days_overdue=1,
                )
                msg2 = generate_welcome_kit_text(c1, pg1)
                msg3 = (
                    f"✅ *PAYMENT RECEIPT*\n\n"
                    f"Dear {c3.name},\n\n"
                    f"Thank you for your rent payment for *{current_month}* at *{pg1.name}*.\n"
                    f"Amount Paid: Rs. 12,000.00\n"
                    f"Receipt No: REC-{month_clean}-0003\n"
                    f"Remaining Balance: Rs. 0.00\n\n"
                    f"— *Management, {pg1.name}*"
                )

                sample_comms = [
                    CommunicationLog(
                        user_id=admin_user.id,
                        pg_id=pg1.id,
                        customer_id=c2.id,
                        recipient_name=c2.name,
                        recipient_phone=c2.phone,
                        recipient_email=c2.email,
                        message_type="overdue_notice",
                        channel="whatsapp",
                        subject=f"Urgent: Overdue Rent Notice - {pg1.name}",
                        message_body=msg1,
                        whatsapp_url=build_whatsapp_url(c2.phone, msg1),
                        status="sent",
                        notes="Automated rent due reminder",
                    ),
                    CommunicationLog(
                        user_id=admin_user.id,
                        pg_id=pg1.id,
                        customer_id=c1.id,
                        recipient_name=c1.name,
                        recipient_phone=c1.phone,
                        recipient_email=c1.email,
                        message_type="welcome_kit",
                        channel="both",
                        subject=f"Welcome to {pg1.name}! Onboarding Details",
                        message_body=msg2,
                        whatsapp_url=build_whatsapp_url(c1.phone, msg2),
                        status="sent",
                        notes="Tenant onboarding package",
                    ),
                    CommunicationLog(
                        user_id=admin_user.id,
                        pg_id=pg1.id,
                        customer_id=c3.id,
                        recipient_name=c3.name,
                        recipient_phone=c3.phone,
                        recipient_email=c3.email,
                        message_type="payment_receipt",
                        channel="whatsapp",
                        subject=f"Payment Receipt - {pg1.name}",
                        message_body=msg3,
                        whatsapp_url=build_whatsapp_url(c3.phone, msg3),
                        status="sent",
                        notes="Payment acknowledgement",
                    ),
                ]
                db.add_all(sample_comms)
                db.commit()
                print("[SEED] Created sample communication logs for existing demo data.")
        print("[SEED] Properties already exist for admin user. Skipping sample data creation.")
        return

    print("[SEED] Creating sample PG properties...")
    pg1 = PG(
        name="Silver Oak Premium PG",
        city="Bengaluru",
        address="#42, 8th Main, 4th Block, Koramangala",
        contact_number="9876543210",
        status="active",
        description="Luxury 2-sharing & 3-sharing rooms with 3-time meals, 300 Mbps Wi-Fi, and daily housekeeping.",
        owner_id=admin_user.id,
    )
    pg2 = PG(
        name="Greenfield Heights PG",
        city="Bengaluru",
        address="#115, 27th Main, Sector 1, HSR Layout",
        contact_number="9876543211",
        status="active",
        description="Modern executive accommodation near tech parks with gym, laundry, and power backup.",
        owner_id=admin_user.id,
    )
    db.add_all([pg1, pg2])
    db.commit()
    db.refresh(pg1)
    db.refresh(pg2)

    today = date.today()
    current_month = today.strftime("%Y-%m")
    month_clean = current_month.replace("-", "")

    print("[SEED] Creating sample residents...")
    customers = [
        Customer(
            pg_id=pg1.id,
            name="Aarav Sharma",
            phone="9876500001",
            email="aarav.sharma@example.com",
            room_no="101",
            bed_no="Bed-A",
            joining_date=today - timedelta(days=90),
            monthly_rent=8500.0,
            security_deposit=10000.0,
            id_proof_type="Aadhaar Card",
            id_proof_number="4521 8890 1234",
            emergency_contact_name="Rajesh Sharma",
            emergency_contact_phone="9876500091",
            address="Delhi, India",
            status="active",
        ),
        Customer(
            pg_id=pg1.id,
            name="Priya Patel",
            phone="9876500002",
            email="priya.patel@example.com",
            room_no="101",
            bed_no="Bed-B",
            joining_date=today - timedelta(days=60),
            monthly_rent=8500.0,
            security_deposit=10000.0,
            id_proof_type="PAN Card",
            id_proof_number="ABCDE1234F",
            emergency_contact_name="Mahesh Patel",
            emergency_contact_phone="9876500092",
            address="Ahmedabad, Gujarat",
            status="active",
        ),
        Customer(
            pg_id=pg1.id,
            name="Rohan Mehta",
            phone="9876500003",
            email="rohan.mehta@example.com",
            room_no="202",
            bed_no="Single",
            joining_date=today - timedelta(days=120),
            monthly_rent=12000.0,
            security_deposit=15000.0,
            id_proof_type="Passport",
            id_proof_number="Z8765432",
            emergency_contact_name="Sunil Mehta",
            emergency_contact_phone="9876500093",
            address="Mumbai, Maharashtra",
            status="active",
        ),
        Customer(
            pg_id=pg2.id,
            name="Sneha Reddy",
            phone="9876500004",
            email="sneha.reddy@example.com",
            room_no="204",
            bed_no="Bed-A",
            joining_date=today - timedelta(days=45),
            monthly_rent=9000.0,
            security_deposit=12000.0,
            id_proof_type="Voter ID",
            id_proof_number="VTR8899001",
            emergency_contact_name="Kiran Reddy",
            emergency_contact_phone="9876500094",
            address="Hyderabad, Telangana",
            status="active",
        ),
        Customer(
            pg_id=pg2.id,
            name="Vikram Singh",
            phone="9876500005",
            email="vikram.singh@example.com",
            room_no="301",
            bed_no="Bed-A",
            joining_date=today - timedelta(days=30),
            monthly_rent=7500.0,
            security_deposit=8000.0,
            id_proof_type="Driving License",
            id_proof_number="DL-0420110098765",
            emergency_contact_name="Balwant Singh",
            emergency_contact_phone="9876500095",
            address="Jaipur, Rajasthan",
            status="active",
        ),
        Customer(
            pg_id=pg1.id,
            name="Ananya Iyer",
            phone="9876500006",
            email="ananya.iyer@example.com",
            room_no="302",
            bed_no="Single",
            joining_date=today - timedelta(days=180),
            leaving_date=today - timedelta(days=10),
            monthly_rent=11000.0,
            security_deposit=15000.0,
            id_proof_type="Aadhaar Card",
            id_proof_number="9876 5432 1098",
            emergency_contact_name="V. Iyer",
            emergency_contact_phone="9876500096",
            address="Chennai, Tamil Nadu",
            status="vacated",
        ),
    ]
    db.add_all(customers)
    db.commit()
    for c in customers:
        db.refresh(c)

    print("[SEED] Creating sample payment transactions...")
    payments = [
        # Full payment - Aarav
        Payment(
            customer_id=customers[0].id,
            amount_paid=8500.0,
            total_due=8500.0,
            billing_month=current_month,
            payment_date=today - timedelta(days=5),
            payment_mode="UPI",
            status="paid",
            receipt_number=f"REC-{month_clean}-0001",
            transaction_reference="UPI98765432101",
            notes="Google Pay payment received",
        ),
        # Partial payment - Priya (₹5,000 paid out of ₹8,500)
        Payment(
            customer_id=customers[1].id,
            amount_paid=5000.0,
            total_due=8500.0,
            billing_month=current_month,
            payment_date=today - timedelta(days=4),
            payment_mode="Cash",
            status="partial",
            receipt_number=f"REC-{month_clean}-0002",
            transaction_reference=None,
            notes="Partial cash payment. Balance of ₹3,500 due by 15th.",
        ),
        # Full payment - Rohan
        Payment(
            customer_id=customers[2].id,
            amount_paid=12000.0,
            total_due=12000.0,
            billing_month=current_month,
            payment_date=today - timedelta(days=3),
            payment_mode="Bank Transfer",
            status="paid",
            receipt_number=f"REC-{month_clean}-0003",
            transaction_reference="NEFT20261003445",
            notes="HDFC Bank IMPS transfer",
        ),
        # Full payment - Vikram
        Payment(
            customer_id=customers[4].id,
            amount_paid=7500.0,
            total_due=7500.0,
            billing_month=current_month,
            payment_date=today - timedelta(days=2),
            payment_mode="UPI",
            status="paid",
            receipt_number=f"REC-{month_clean}-0004",
            transaction_reference="PhonePe9988776655",
            notes="PhonePe UPI transaction",
        ),
    ]
    db.add_all(payments)
    db.commit()

    print("[SEED] Creating sample maintenance complaints...")
    from app.models.complaint import Complaint
    complaints = [
        Complaint(
            pg_id=pg1.id,
            customer_id=customers[0].id,
            room_no="101",
            title="Geyser heating element tripping MCB",
            category="Electrical",
            priority="Urgent",
            status="Open",
            description="Whenever we turn on the bathroom geyser, the room MCB switches off immediately.",
            created_at=datetime.utcnow() - timedelta(hours=4),
        ),
        Complaint(
            pg_id=pg1.id,
            customer_id=customers[2].id,
            room_no="202",
            title="Wi-Fi 5GHz band frequent dropouts",
            category="Wi-Fi / Internet",
            priority="Medium",
            status="In Progress",
            description="The router on the 2nd floor drops connection during work hours. Please restart or check cable.",
            resolution_notes="Technician scheduled to visit today at 4:30 PM.",
            created_at=datetime.utcnow() - timedelta(days=1),
        ),
        Complaint(
            pg_id=pg2.id,
            customer_id=customers[3].id,
            room_no="204",
            title="Washbasin tap continuous dripping",
            category="Plumbing",
            priority="High",
            status="Open",
            description="The mixer valve washer is worn out, leaking water continuously.",
            created_at=datetime.utcnow() - timedelta(hours=18),
        ),
        Complaint(
            pg_id=pg2.id,
            customer_id=customers[4].id,
            room_no="301",
            title="Study chair hydraulic cylinder replaced",
            category="Carpentry",
            priority="Low",
            status="Resolved",
            description="The height adjustment cylinder in study chair sank down.",
            resolution_notes="Replaced with new heavy-duty hydraulic cylinder from storage.",
            created_at=datetime.utcnow() - timedelta(days=3),
            resolved_at=datetime.utcnow() - timedelta(days=1),
        ),
    ]
    db.add_all(complaints)
    db.commit()

    # Seed sample expenses
    existing_expenses = db.query(Expense).filter(Expense.owner_id == admin_user.id).count()
    if existing_expenses == 0:
        print("[SEED] Creating sample operational expenses...")
        sample_expenses = [
            Expense(
                owner_id=admin_user.id,
                pg_id=pg1.id,
                title="BESCOM Commercial Electricity Bill",
                category="Electricity",
                amount=5420.0,
                expense_date=today - timedelta(days=5),
                billing_month=current_month,
                payment_mode="UPI",
                reference_number="BESCOM-OCT-9982",
                notes="Bi-monthly meter cycle consumption for Phase 1",
            ),
            Expense(
                owner_id=admin_user.id,
                pg_id=pg1.id,
                title="Monthly Grocery & Mess Provisions",
                category="Food & Mess",
                amount=8500.0,
                expense_date=today - timedelta(days=3),
                billing_month=current_month,
                payment_mode="Bank Transfer",
                reference_number="TXN-GROC-4421",
                notes="Rice bags, pulses, cooking oils, and daily dairy",
            ),
            Expense(
                owner_id=admin_user.id,
                pg_id=pg1.id,
                title="Airtel Enterprise Fiber 300Mbps",
                category="Wi-Fi & Internet",
                amount=1415.0,
                expense_date=today - timedelta(days=8),
                billing_month=current_month,
                payment_mode="UPI",
                reference_number="AIRTEL-88392",
                notes="Unlimited commercial broadband",
            ),
            Expense(
                owner_id=admin_user.id,
                pg_id=pg2.id,
                title="BWSSB Municipal Water Supply Bill",
                category="Water",
                amount=1850.0,
                expense_date=today - timedelta(days=6),
                billing_month=current_month,
                payment_mode="Net Banking",
                reference_number="BWSSB-7721-HSR",
                notes="Regular monthly water consumption",
            ),
            Expense(
                owner_id=admin_user.id,
                pg_id=pg2.id,
                title="Housekeeping Staff Monthly Salary",
                category="Salaries",
                amount=6000.0,
                expense_date=today - timedelta(days=2),
                billing_month=current_month,
                payment_mode="Bank Transfer",
                reference_number="SAL-OCT-01",
                notes="Part-time cleaning and maintenance associate",
            ),
            Expense(
                owner_id=admin_user.id,
                pg_id=pg2.id,
                title="Plumbing Repairs & Valve Replacements",
                category="Maintenance & Repairs",
                amount=1200.0,
                expense_date=today - timedelta(days=1),
                billing_month=current_month,
                payment_mode="Cash",
                reference_number="CASH-VOUCHER-04",
                notes="Washbasin tap replacement & pipe sealant",
            ),
        ]
        db.add_all(sample_expenses)
        db.commit()

    # Seed sample rooms
    existing_rooms = db.query(Room).join(PG, Room.pg_id == PG.id).filter(PG.owner_id == admin_user.id).count()
    if existing_rooms == 0:
        print("[SEED] Creating sample PG rooms for floor & bed matrix...")
        sample_rooms = [
            # PG 1 - Silver Oak Premium PG
            Room(pg_id=pg1.id, room_number="G01", floor="Ground Floor", sharing_type=1, base_rent=12000.0, has_attached_bathroom=True, has_ac=True, has_balcony=False),
            Room(pg_id=pg1.id, room_number="G02", floor="Ground Floor", sharing_type=2, base_rent=9000.0, has_attached_bathroom=True, has_ac=True, has_balcony=False),
            Room(pg_id=pg1.id, room_number="101", floor="1st Floor", sharing_type=2, base_rent=8500.0, has_attached_bathroom=True, has_ac=False, has_balcony=True),
            Room(pg_id=pg1.id, room_number="102", floor="1st Floor", sharing_type=3, base_rent=7500.0, has_attached_bathroom=True, has_ac=False, has_balcony=False),
            Room(pg_id=pg1.id, room_number="103", floor="1st Floor", sharing_type=2, base_rent=8500.0, has_attached_bathroom=True, has_ac=True, has_balcony=True),
            Room(pg_id=pg1.id, room_number="201", floor="2nd Floor", sharing_type=2, base_rent=8500.0, has_attached_bathroom=True, has_ac=False, has_balcony=True),
            Room(pg_id=pg1.id, room_number="202", floor="2nd Floor", sharing_type=3, base_rent=7500.0, has_attached_bathroom=True, has_ac=False, has_balcony=False),
            Room(pg_id=pg1.id, room_number="203", floor="2nd Floor", sharing_type=2, base_rent=8500.0, has_attached_bathroom=True, has_ac=True, has_balcony=False),

            # PG 2 - Greenfield Heights PG
            Room(pg_id=pg2.id, room_number="111", floor="1st Floor", sharing_type=2, base_rent=8000.0, has_attached_bathroom=True, has_ac=False, has_balcony=False),
            Room(pg_id=pg2.id, room_number="112", floor="1st Floor", sharing_type=2, base_rent=8000.0, has_attached_bathroom=True, has_ac=False, has_balcony=False),
            Room(pg_id=pg2.id, room_number="204", floor="2nd Floor", sharing_type=2, base_rent=9000.0, has_attached_bathroom=True, has_ac=True, has_balcony=True),
            Room(pg_id=pg2.id, room_number="301", floor="3rd Floor", sharing_type=1, base_rent=11000.0, has_attached_bathroom=True, has_ac=True, has_balcony=False),
            Room(pg_id=pg2.id, room_number="504", floor="5th Floor", sharing_type=2, base_rent=8000.0, has_attached_bathroom=True, has_ac=False, has_balcony=True),
        ]
        db.add_all(sample_rooms)
        db.commit()

    # Seed sample communications logs
    existing_comms = db.query(CommunicationLog).filter(CommunicationLog.user_id == admin_user.id).count()
    if existing_comms == 0:
        print("[SEED] Creating sample communication logs (rent reminders, welcome kits, receipts)...")
        from app.routers.communications import build_whatsapp_url, generate_rent_reminder_text, generate_welcome_kit_text

        c1 = customers[0]
        c2 = customers[1]
        c3 = customers[2]

        msg1 = generate_rent_reminder_text(
            name=c2.name,
            pg_name=pg1.name,
            room_no=c2.room_no,
            bed_no=c2.bed_no,
            monthly_rent=c2.monthly_rent,
            balance_due=3500.0,
            billing_month=current_month,
            is_overdue=True,
            days_overdue=1,
        )

        msg2 = generate_welcome_kit_text(c1, pg1)

        msg3 = (
            f"✅ *PAYMENT RECEIPT*\n\n"
            f"Dear {c3.name},\n\n"
            f"Thank you for your rent payment for *{current_month}* at *{pg1.name}*.\n"
            f"Amount Paid: Rs. 12,000.00\n"
            f"Receipt No: REC-{month_clean}-0003\n"
            f"Remaining Balance: Rs. 0.00\n\n"
            f"— *Management, {pg1.name}*"
        )

        sample_comms = [
            CommunicationLog(
                user_id=admin_user.id,
                pg_id=pg1.id,
                customer_id=c2.id,
                recipient_name=c2.name,
                recipient_phone=c2.phone,
                recipient_email=c2.email,
                message_type="overdue_notice",
                channel="whatsapp",
                subject=f"Urgent: Overdue Rent Notice - {pg1.name}",
                message_body=msg1,
                whatsapp_url=build_whatsapp_url(c2.phone, msg1),
                status="sent",
                notes="Automated rent due reminder",
            ),
            CommunicationLog(
                user_id=admin_user.id,
                pg_id=pg1.id,
                customer_id=c1.id,
                recipient_name=c1.name,
                recipient_phone=c1.phone,
                recipient_email=c1.email,
                message_type="welcome_kit",
                channel="both",
                subject=f"Welcome to {pg1.name}! Onboarding Details",
                message_body=msg2,
                whatsapp_url=build_whatsapp_url(c1.phone, msg2),
                status="sent",
                notes="Tenant onboarding package",
            ),
            CommunicationLog(
                user_id=admin_user.id,
                pg_id=pg1.id,
                customer_id=c3.id,
                recipient_name=c3.name,
                recipient_phone=c3.phone,
                recipient_email=c3.email,
                message_type="payment_receipt",
                channel="whatsapp",
                subject=f"Payment Receipt - {pg1.name}",
                message_body=msg3,
                whatsapp_url=build_whatsapp_url(c3.phone, msg3),
                status="sent",
                notes="Payment acknowledgement",
            ),
        ]
        db.add_all(sample_comms)
        db.commit()

        # Seed realistic Move-Out Clearance & Security Deposit Settlement records
        print("[SEED] Creating sample move-out clearance and deposit settlement records...")
        sample_settlements = [
            # 1. Fully settled & refunded - Ananya Iyer (Vacated)
            Settlement(
                user_id=admin_user.id,
                pg_id=pg1.id,
                customer_id=customers[5].id,
                settlement_number=f"CLR-{month_clean}-0001",
                status="refunded",
                notice_date=today - timedelta(days=40),
                vacate_date=today - timedelta(days=10),
                keys_returned=True,
                room_inspection_passed=True,
                inspection_notes="Room inspected: No damages found, all electrical fixtures intact, key handed over.",
                inventory_checklist="Keys: OK; Fan: OK; Geyser: OK; AC Remote: OK; Cupboard: OK",
                security_deposit_held=15000.0,
                unpaid_rent_deduction=0.0,
                utility_charges_deduction=400.0,
                damage_repair_deduction=0.0,
                cleaning_charges_deduction=600.0,
                other_deductions=0.0,
                deduction_reasons="Final month utility electricity adjustment (₹400) and deep cleaning sanitization fee (₹600)",
                net_refund_amount=14000.0,
                refund_payment_mode="UPI",
                refund_transaction_ref="UPI/20260926/AXIS8839210",
                refund_paid_date=today - timedelta(days=9),
                tenant_bank_account="ananya.iyer@okhdfcbank",
                tenant_forwarding_address="Flat 402, Green Meadows, Chennai, Tamil Nadu",
                cleared_by="admin",
            ),
            # 2. In-Progress Clearance / Under Inspection - Priya Patel
            Settlement(
                user_id=admin_user.id,
                pg_id=pg1.id,
                customer_id=customers[1].id,
                settlement_number=f"CLR-{month_clean}-0002",
                status="under_inspection",
                notice_date=today - timedelta(days=5),
                vacate_date=today + timedelta(days=25),
                keys_returned=False,
                room_inspection_passed=False,
                inspection_notes="Notice received: Relocating to new branch. Scheduled physical handover on vacate date.",
                inventory_checklist="Pending Handover Inspection",
                security_deposit_held=10000.0,
                unpaid_rent_deduction=0.0,
                utility_charges_deduction=0.0,
                damage_repair_deduction=0.0,
                cleaning_charges_deduction=0.0,
                other_deductions=0.0,
                net_refund_amount=10000.0,
                tenant_bank_account="priya.patel@icici",
                tenant_forwarding_address="Indiranagar, Bengaluru, Karnataka",
                cleared_by="admin",
            ),
        ]
        db.add_all(sample_settlements)
        db.commit()

        # Seed realistic Mess & Meal Attendance, Weekly Menu, and Meal Leaves
        seed_mess_records(db, admin_user, pg1, customers)

        # Seed realistic Visitor & Overnight Guest Passes
        seed_visitor_records(db, admin_user, pg1, customers)

        # Seed realistic Electricity Sub-Meter Readings & Roommate Splits
        seed_utility_records(db, admin_user, pg1, customers)

        # Seed realistic Staff, Housekeeping & Service Roster
        seed_staff_records(db, admin_user, pg1, customers)

        # Seed realistic Physical Assets & Inventory
        seed_asset_records(db, admin_user, pg1, customers)

        # Seed realistic Resident Parcels & Deliveries
        seed_parcel_records(db, admin_user, pg1, customers)

        # Seed realistic Resident Move-in Onboarding & Police Verification
        seed_onboarding_records(db, admin_user, pg1, customers)

        # Seed realistic Resident Gate Passes & Curfew Monitoring
        seed_gate_pass_records(db, admin_user, pg1, customers)

        # Seed realistic Prospective Inquiries & Bed Reservations
        seed_inquiry_records(db, admin_user, pg1, customers)

        # Seed realistic Rental Agreements & Document Vault
        seed_agreement_records(db, admin_user, pg1, customers)

        # Seed realistic Vendors, Work Orders & AMC Contracts
        seed_vendor_records(db, admin_user, pg1)

        # Seed realistic Smart Turnstiles & Access Control
        seed_access_control_records(db, admin_user, pg1, customers)

        # Seed realistic Smart Laundry, Linen Exchange & Valet Concierge
        seed_laundry_records(db, admin_user, pg1, customers)

    print("[SEED] Sample properties, residents, payments, complaints, expenses, rooms, communications, settlements, mess, visitors, utilities, staff, assets, onboarding, gate passes, inquiries, agreements, vendors, access control, and laundry seeded successfully!")


def run_seed(with_demo: bool = False):
    """Initializes tables and seeds the admin user and optional demo data."""
    print("=" * 60)
    print("Initializing database tables...")
    Base.metadata.create_all(bind=engine)
    print("Database tables initialized successfully.")

    db: Session = SessionLocal()
    try:
        admin = seed_admin_user(db)
        if with_demo:
            seed_sample_data(db, admin)
        print("=" * 60)
        print("Database seed completed successfully.")
    except Exception as e:
        db.rollback()
        print(f"[ERROR] Database seeding failed: {e}", file=sys.stderr)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    with_demo = "--demo" in sys.argv
    run_seed(with_demo=with_demo)

