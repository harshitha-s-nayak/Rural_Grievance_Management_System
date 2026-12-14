# Rural Management System (Gram Panchayat Portal)

A modern, responsive web application built for college mini-projects to manage and resolve rural citizen grievances transparently.

---

## 🌟 Key Highlights & Features

1. **Design Theme**: Professional Navy Blue (`#0A192F`, `#0F2B5C`) and White (`#FFFFFF`, `#F8FAFC`) palette.
2. **Fixed Sidebar Layout**:
   - Navigation stays **fixed on the left side** of the screen.
   - Dynamic page content scrolls smoothly on the **right side**.
   - Fully responsive on mobile devices with an interactive drawer menu.
3. **Citizen Registration with Mobile Verification**:
   - **Step 1**: 10-digit mobile number validation with a simulated 6-digit OTP verification code.
   - **Step 2**: Citizen profile details.
   - **Automatic Unique Username Generation**: Automatically assigns an official unique username (e.g., `CITIZEN-80124`).
   - Returning citizens log in using their **unique username and password**.
4. **Official Karnataka LGD 3-Tier Dependent Location System**:
   - Built directly on the **Government of India Local Government Directory (LGD)** dataset (State Code `29`).
   - Contains **all 31 Districts, 238 Taluks, and 5,946 Gram Panchayats in Karnataka** with zero invented or sample entries.
   - **Behavior**:
     - Initially populates all 31 Karnataka districts alphabetically.
     - Selecting a district dynamically loads only the taluks belonging to that district and resets the previous selections.
     - Selecting a taluk dynamically loads only the Gram Panchayats belonging to that taluk and resets any previous GP selection.
     - Selecting a Gram Panchayat saves the complete District, Taluk, and Gram Panchayat with the grievance.
5. **Strict Citizen Privacy Protection**:
   - In accordance with rural administrative standards, **no personal house numbers, door numbers, or private street addresses are collected**.
   - Location is captured strictly at the official administrative **District, Taluk, and Gram Panchayat** levels.
5. **Grievance Submission & Tracking**:
   - Every submitted grievance is assigned a unique reference code (e.g., `GRV-2026-1001`).
   - Categories covered: Drinking Water, Streetlights, Roads & Culverts, Sanitation, Irrigation, Ration, etc.
   - Real-time 4-step visual progress tracker: `Submitted` ➔ `Under Review` ➔ `In Progress` ➔ `Resolved`.
6. **Admin / Panchayat Officer Console**:
   - Key grievance counters (Total, Pending, In Progress, Resolved).
   - Interactive analytics charts powered by Chart.js (Category Breakdown & Status Health).
   - Filterable & searchable grievance management table.
   - One-click modal to update status and record official Panchayat Development Officer (PDO) remarks.
   - Printable official administrative summary report.

---

## 🛠️ Technology Stack

- **Backend**: Python 3 & Flask (Lightweight and beginner-friendly)
- **Database**: SQLite3 (Embedded database stored locally in `rural_management.db`, zero setup required)
- **Frontend**: HTML5, CSS3, Bootstrap 5, FontAwesome Icons, and Vanilla JavaScript
- **Visual Analytics**: Chart.js

---

## 🚀 How to Run the Application

### 1. Open Terminal / Command Prompt
Navigate to the project folder:
```powershell
cd c:\Users\harsh\OneDrive\Desktop\Rural_Grievance_Management_System
```

### 2. Install Required Dependencies
```powershell
pip install -r requirements.txt
```

### 3. Initialize the Database (Optional - Runs automatically)
This pre-seeds demo citizens, officer accounts, and sample rural complaints:
```powershell
python database.py
```

### 4. Start the Flask Server
```powershell
python app.py
```

### 5. Open Your Browser
Visit:
```text
http://127.0.0.1:5000
```

---

## 🔑 Demo Credentials for College Mini-Project Presentation

| Role | Username | Password | Purpose |
| :--- | :--- | :--- | :--- |
| **Panchayat Officer (Admin)** | `admin` | `admin123` | Access admin dashboard, update complaint statuses, view charts, and print reports. |
| **Demo Citizen 1** | `CITIZEN-80124` | `citizen123` | View dashboard, lodge grievances, and track existing complaints. |
| **Demo Citizen 2** | `CITIZEN-80125` | `citizen123` | Test multi-citizen functionality. |

---

## 📁 Project Directory Structure

```text
Rural_Grievance_Management_System/
│
├── app.py                      # Main Flask application with routes and controllers
├── database.py                 # SQLite database schema initialization and seed data
├── requirements.txt            # Python dependencies (Flask, Werkzeug)
├── rural_management.db         # SQLite database file (auto-created)
├── test_app.py                 # Automated test suite (9 comprehensive test cases)
├── README.md                   # Project documentation and setup guide
│
├── static/
│   ├── css/
│   │   └── style.css           # Professional navy blue & white theme, fixed sidebar
│   ├── data/
│   │   └── karnataka_lgd.json  # Official GoI LGD dataset (31 districts, 238 taluks, 5,946 GPs)
│   └── js/
│       ├── main.js             # Mobile OTP simulation, 3-tier LGD dropdowns, modals
│       └── admin-charts.js     # Chart.js analytics charts for admin dashboard
│
└── templates/
    ├── base.html               # Master layout with fixed left sidebar navigation
    ├── index.html              # Rural-themed welcome homepage with statistics
    ├── register.html           # 2-step registration with mobile verification
    ├── login.html              # Tabbed login for citizens and admin officers
    ├── citizen_dashboard.html  # Citizen panel: submit grievance & my complaints
    ├── track_status.html       # Public/citizen complaint status tracking by ID
    ├── admin_dashboard.html    # Admin panel: statistics, charts, status update modal
    └── admin_reports.html      # Printable official administrative reports
```

---

## 🧪 Running the Automated Test Suite

To verify all features, routes, and database operations:
```powershell
python test_app.py
```
Expected output: `Ran 9 tests in ... OK`.
