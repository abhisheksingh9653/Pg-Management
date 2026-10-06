# PG Customer Management System

A production-grade, full-stack **Multi-Property PG Customer & Fee Management System** built with **FastAPI** (Python 3.13), **SQLAlchemy 2.0**, **MySQL 8**, and a modern **Vanilla JavaScript (ES6+) / HTML5 / Bootstrap 5** frontend.

---

## 🌟 Key Features

### 1. Multi-Property (PG) Management
- **Owner Isolation**: Landlords only access properties and residents owned by their account.
- **Full CRUD Operations**: Property name, address, city, contact mobile, description, and status.
- **Unique Name Constraint**: Prevents duplicate property names under the same landlord.
- **Deletion Guard**: Strict integrity enforcement preventing property deletion while active residents are registered.
- **Occupancy & Capacity Metrics**: Live counts of active vs. vacated residents per branch.

### 2. Resident (Customer) Management & KYC
- **Resident Directory**: Filter by property, status (`active` / `vacated`), and instant text search across name, phone, room, and bed.
- **Room & Bed Allocation**: Explicit room numbers and bed identifiers (e.g. `Room 101 / Bed-A`).
- **Indian Mobile Validation**: Validates 10-digit mobile numbers starting with 6–9; gracefully handles `+91`, `91`, or leading `0` prefixes.
- **KYC Document Uploads**: Direct uploads of ID proofs (Aadhaar, PAN, Passport, Driving License) in PDF, PNG, JPG formats up to 5MB, stored safely in `backend/uploads/`.
- **Departure / Vacate Workflow**: Easily mark residents as vacated with check-out dates without losing historical audit trails.

### 3. Rent & Fee Payment Tracking
- **Fee Collection Flow**: Record monthly rent with automatic detection of resident monthly rent commitments.
- **Automated Receipt Numbering**: Structured serial numbering format `REC-YYYYMM-XXXX` (e.g. `REC-202610-0001`).
- **Payment Modes**: Supports UPI (with UTR/Reference number), Cash, Bank Transfer, Cheque, and Card.
- **Printable Receipts**: Dedicated `@media print` formatted digital receipts with landlord business branding, resident details, and transaction verification.
- **Outstanding Dues Calculation**: Real-time breakdown of expected rent vs. paid amounts with a dedicated Outstanding Dues drawer.

### 4. Business Analytics & CSV Data Exports
- **Executive KPI Dashboard**: Expected rent, collected rent this cycle, pending balance, collection efficiency percentage bar, lifetime revenue, and escrow security deposits held.
- **One-Click CSV Data Exports**:
  - `residents_directory.csv`: Complete resident roster with emergency contacts, room allocations, and KYC proof numbers.
  - `payments_ledger.csv`: Full accounting ledger of transactions and receipt numbers.
  - `pending_dues_report.csv`: Targeted list of residents with outstanding balances for rapid collection follow-up.
- **Recent Activity Feeds**: Latest 5 payment receipts and latest 5 resident check-in records.

### 5. Security & Authentication
- **JWT (JSON Web Tokens)**: Secure token-based authentication with 480-minute sliding expiration.
- **Bcrypt Password Hashing**: Passwords stored using industry-standard salt hashing.
- **Automatic 401 Interception**: Automatic credential invalidation and redirection on expired sessions.
- **Change Password**: Self-service landlord password update with real-time validation.

---

## 🏗️ Project Architecture

```
pg managment/
├── backend/
│   ├── app/
│   │   ├── config.py              # Environment configuration & CORS
│   │   ├── database.py            # SQLAlchemy engine, session maker, health check
│   │   ├── main.py                # FastAPI entry point & route mounting
│   │   ├── models/                # SQLAlchemy ORM models (User, PG, Customer, Payment)
│   │   ├── routers/               # Modular API routes (auth, pgs, customers, payments, reports)
│   │   ├── schemas/               # Pydantic v2 validation models
│   │   ├── seed.py                # Database initializer & admin seeder
│   │   └── utils/                 # Password hashing, JWT, dependency injection
│   ├── tests/
│   │   ├── conftest.py            # In-memory SQLite fixtures & TestClient setup
│   │   └── test_api_endpoints.py  # End-to-end integration test suite
│   ├── uploads/                   # Stored resident KYC documents
│   ├── requirements.txt           # Python package dependencies
│   ├── pytest.ini                 # Pytest runner settings
│   └── .env                       # Environment variables
├── frontend/
│   ├── css/
│   │   └── style.css              # Custom tokens, badges, loaders, print styles
│   ├── js/
│   │   ├── api.js                 # Centralized fetch client with bearer injection & 401 redirect
│   │   ├── auth.js                # Session management & route protection
│   │   ├── config.js              # Global base URL and storage keys
│   │   ├── customers.js           # Residents directory, modal forms, KYC uploads
│   │   ├── payments.js            # Fee collection, receipt generation, dues calculations
│   │   ├── pgs.js                 # Property cards, CRUD modals, deletion guard
│   │   └── reports.js             # Analytics overview, CSV downloads, password updates
│   ├── dashboard.html             # Multi-tab responsive management dashboard
│   └── login.html                 # Authentication login screen
├── seed_db.bat                    # One-click database seeder
├── start_backend.bat              # One-click backend server launcher
├── start_frontend.bat             # One-click frontend launcher (port 5500)
└── README.md
```

---

## 🚀 Quick Start Guide

### Prerequisites
1. **Python 3.11+** installed.
2. **MySQL Server** (via XAMPP, WampServer, or native MySQL 8 on port 3306).

### Step 1: Database Setup
Ensure MySQL is running and create the database:
```sql
CREATE DATABASE IF NOT EXISTS pg_management;
```

### Step 2: Initialize & Seed Database
- **Standard Admin Seeder**: Double-click `seed_db.bat` or run:
  ```powershell
  cd backend
  .\venv\Scripts\python.exe -m app.seed
  ```
- **Rich Multi-PG Demo Data**: Double-click `seed_demo_data.bat` or run:
  ```powershell
  cd backend
  .\venv\Scripts\python.exe -m app.seed --demo
  ```
*Default Credentials from `.env`:*
- **Username / Email**: `admin` or `admin@example.com`
- **Password**: `Admin@1234`

### Step 3: Start the Backend API
Double-click `start_backend.bat` or run:
```powershell
cd backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```
- API is live at: `http://127.0.0.1:8001`
- Interactive Swagger UI: `http://127.0.0.1:8001/docs`
- Health check: `http://127.0.0.1:8001/api/health`

### Step 4: Launch the Frontend
Double-click `start_frontend.bat` or open `http://127.0.0.1:5500/login.html`.

### Step 5: Full End-to-End Simulation
Run the complete automated 8-step simulation script:
```powershell
cd backend
.\venv\Scripts\python.exe verify_e2e_flow.py
```

---

## 🧪 Running Automated Tests

A comprehensive integration test suite with an in-memory SQLite database is included. Tests execute without needing an external MySQL connection:

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest -v
```

**Results:**
```text
tests/test_api_endpoints.py::test_health_check PASSED                    [ 14%]
tests/test_api_endpoints.py::test_auth_login_success PASSED              [ 28%]
tests/test_api_endpoints.py::test_auth_login_invalid_credentials PASSED  [ 42%]
tests/test_api_endpoints.py::test_auth_me PASSED                         [ 57%]
tests/test_api_endpoints.py::test_pg_crud_workflow PASSED                [ 71%]
tests/test_api_endpoints.py::test_customer_and_payment_workflow PASSED   [ 85%]
tests/test_api_endpoints.py::test_reports_and_analytics PASSED           [100%]

======================== 7 passed in 5.56s =========================
```

---

## 📡 API Endpoints Overview

| Module | Method | Endpoint | Description |
|---|---|---|---|
| **Auth** | `POST` | `/api/auth/login` | Login and obtain JWT token |
| | `POST` | `/api/auth/logout` | Client token invalidation |
| | `GET` | `/api/auth/me` | Fetch authenticated landlord profile |
| | `POST` | `/api/auth/change-password` | Update account password |
| **Properties** | `GET` | `/api/pgs` | List owner's PG properties |
| | `POST` | `/api/pgs` | Create new PG property |
| | `GET` | `/api/pgs/{id}` | Get property details & metrics |
| | `PUT` | `/api/pgs/{id}` | Update property details |
| | `DELETE` | `/api/pgs/{id}` | Delete PG (guarded against active residents) |
| **Residents** | `GET` | `/api/customers` | List residents with search/filter |
| | `POST` | `/api/customers` | Register new resident |
| | `GET` | `/api/customers/stats` | Active vs. vacated counts |
| | `GET` | `/api/customers/{id}` | Get resident profile |
| | `PUT` | `/api/customers/{id}` | Update resident details |
| | `DELETE` | `/api/customers/{id}` | Delete resident record |
| | `POST` | `/api/customers/{id}/vacate` | Mark resident as vacated |
| | `POST` | `/api/customers/{id}/upload-document` | Upload KYC ID document |
| **Payments** | `GET` | `/api/payments` | List payment transactions |
| | `POST` | `/api/payments` | Record payment & generate receipt |
| | `GET` | `/api/payments/stats` | Monthly collection metrics |
| | `GET` | `/api/payments/pending-dues` | Calculate unpaid balances |
| | `GET` | `/api/payments/{id}` | Get payment details |
| | `PUT` | `/api/payments/{id}` | Update payment details |
| | `DELETE` | `/api/payments/{id}` | Delete payment record |
| | `GET` | `/api/payments/{id}/receipt` | Printable receipt payload |
| **Reports** | `GET` | `/api/reports/overview` | Financial KPIs & activity feed |
| | `GET` | `/api/reports/export/customers` | CSV export of residents |
| | `GET` | `/api/reports/export/payments` | CSV export of payments |
| | `GET` | `/api/reports/export/pending-dues` | CSV export of unpaid dues |
| **System** | `GET` | `/api/health` | Service and database health |

---

## 🛡️ License
Private project for PG Property & Tenant Management.
