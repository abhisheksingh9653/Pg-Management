# PG Management System

A simple, practical, and user-friendly **PG Management System** for normal PGs in India, built with **FastAPI**, **SQLAlchemy 2.0**, **SQLite** (or MySQL), and a clean **Bootstrap 5 / Vanilla JS** frontend.

## User Roles

1. **PG Owner / Admin** (`login.html` -> `dashboard.html`)
2. **Tenant / Resident** (`tenant.html`)

## Owner Portal Modules

1. **Dashboard** — Total rooms, total/occupied/available beds, monthly rent collected, pending rent, pending complaints, quick actions, and recent payments.
2. **Tenants** — Add, edit, view, search, ID proof upload, active/checked-out status, and simple checkout with deposit settlement.
3. **Rooms & Beds** — Room & sharing management, bed occupancy view, duplicate bed prevention, and room shifting.
4. **Rent & Payments** — Monthly rent tracking (`Paid`, `Partial`, `Pending`, `Overdue`), record payments (`Cash`, `UPI`, `Bank Transfer`), payment history, printable receipts, CSV export, and WhatsApp rent reminders.
5. **Expenses** — Add/edit/delete expenses (`Electricity`, `Water`, `Food`, `Maintenance`, `Cleaning`, `Other`) with monthly category summary.
6. **Complaints** — Track and resolve complaints (`Pending`, `In Progress`, `Resolved`).
7. **Notices** — Publish announcements, rent reminders, maintenance updates, and water/electricity notices.
8. **Settings** — Manage PG details, owner profile, password change, and logout.

## Tenant Portal Modules

1. **Home** — Rent status, room/bed summary, open complaints count.
2. **My Room** — Own room & bed details only.
3. **My Rent** — Current month dues, UPI ID, payment history, and printable receipts.
4. **Complaints** — Raise a complaint and track its status and owner update.
5. **Notices** — PG announcements and reminders.
6. **Profile** — Personal details, change PIN, and PG owner contact details.

## Quick Start

1. **Start Backend** (`http://127.0.0.1:8001`): double-click `start_backend.bat` or run:
   ```powershell
   cd backend
   .\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
   ```
2. **Start Frontend** (`http://127.0.0.1:5500`): double-click `start_frontend.bat` or run:
   ```powershell
   .\backend\venv\Scripts\python.exe -m http.server 5500 --bind 127.0.0.1 --directory frontend
   ```
3. **Run Tests**:
   ```powershell
   cd backend
   .\venv\Scripts\python.exe -m pytest -v
   ```

Default owner credentials are configured in `backend/.env`. Tenant portal login uses the tenant's registered 10-digit mobile number and their 4-digit PIN (default: last 4 digits of the mobile number).
