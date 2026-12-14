import sqlite3
import os
from werkzeug.security import generate_password_hash

DATABASE_PATH = os.path.join(os.path.dirname(__file__), 'rural_management.db')

def get_db_connection():
    """Establishes and returns a connection to the SQLite database."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row  # Allows accessing columns by name like dict
    return conn

def init_db():
    """Initializes database schema and populates demo seed data."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Citizens Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS citizens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            mobile TEXT UNIQUE NOT NULL,
            email TEXT DEFAULT '',
            password_hash TEXT NOT NULL,
            district TEXT NOT NULL,
            taluk TEXT NOT NULL,
            gram_panchayat TEXT NOT NULL,
            village TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Safely add email column to existing citizens table if missing (preserves all records)
    cursor.execute("PRAGMA table_info(citizens)")
    citizen_columns = [col[1] for col in cursor.fetchall()]
    if 'email' not in citizen_columns:
        cursor.execute("ALTER TABLE citizens ADD COLUMN email TEXT DEFAULT ''")

    # 2. Admins Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT DEFAULT 'Panchayat Development Officer (PDO)',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 2b. Authorities Table (Separate Authority / Officer Portal accounts)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS authorities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            designation TEXT DEFAULT 'Taluk & District Grievance Authority',
            district TEXT DEFAULT '',
            email TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Safely add email column to existing authorities table if missing (preserves all records)
    cursor.execute("PRAGMA table_info(authorities)")
    authority_columns = [col[1] for col in cursor.fetchall()]
    if 'email' not in authority_columns:
        cursor.execute("ALTER TABLE authorities ADD COLUMN email TEXT DEFAULT ''")

    # 3. Grievances Table
    # NOTE: Strictly capturing only District, Taluk, Gram Panchayat, Village (NO house number/street address)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS grievances (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id TEXT UNIQUE NOT NULL,
            citizen_id INTEGER,
            citizen_name TEXT NOT NULL,
            mobile TEXT NOT NULL,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            urgency TEXT DEFAULT 'Normal',
            district TEXT NOT NULL,
            taluk TEXT NOT NULL,
            gram_panchayat TEXT NOT NULL,
            village TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            admin_remarks TEXT DEFAULT '',
            photo_path TEXT DEFAULT '',
            resolved_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (citizen_id) REFERENCES citizens (id)
        )
    ''')

    # Safely add photo_path column to existing grievances table if missing (preserves all records)
    cursor.execute("PRAGMA table_info(grievances)")
    grievance_columns = [col[1] for col in cursor.fetchall()]
    if 'photo_path' not in grievance_columns:
        cursor.execute("ALTER TABLE grievances ADD COLUMN photo_path TEXT DEFAULT ''")

    # 4. Grievance History / Tracking Logs Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS grievance_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            grievance_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            remarks TEXT NOT NULL,
            updated_by TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (grievance_id) REFERENCES grievances (id)
        )
    ''')

    # 5. Authority Email Tracking & Acknowledgement Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS email_tracking (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            grievance_id INTEGER NOT NULL,
            authority_id INTEGER NOT NULL,
            authority_email TEXT NOT NULL,
            email_subject TEXT NOT NULL,
            email_status TEXT NOT NULL DEFAULT 'Failed',
            error_message TEXT DEFAULT '',
            sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            ack_token TEXT UNIQUE NOT NULL,
            ack_status TEXT NOT NULL DEFAULT 'Pending Acknowledgement',
            acknowledged_at TIMESTAMP,
            acknowledged_by INTEGER,
            FOREIGN KEY (grievance_id) REFERENCES grievances (id),
            FOREIGN KEY (authority_id) REFERENCES authorities (id),
            FOREIGN KEY (acknowledged_by) REFERENCES authorities (id),
            UNIQUE (grievance_id, authority_id)
        )
    ''')

    conn.commit()

    # Pre-seed default Admin if not exists
    cursor.execute("SELECT id FROM admins WHERE username = ?", ('admin',))
    if not cursor.fetchone():
        admin_pass = generate_password_hash('admin123')
        cursor.execute('''
            INSERT INTO admins (username, password_hash, full_name, role)
            VALUES (?, ?, ?, ?)
        ''', ('admin', admin_pass, 'Dr. Rajesh Rao', 'Chief Rural Development Officer'))
        print("Default admin created: username='admin', password='admin123'")

    # Pre-seed default Authority Officer if not exists
    cursor.execute("SELECT id FROM authorities WHERE username = ?", ('authority',))
    if not cursor.fetchone():
        authority_pass = generate_password_hash('authority123')
        cursor.execute('''
            INSERT INTO authorities (username, password_hash, full_name, designation, district, email)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', ('authority', authority_pass, 'Smt. Lakshmi Narayana', 'Taluk & District Grievance Authority', 'All Districts', 'authority@example.com'))
        print("Default authority created: username='authority', password='authority123'")
    else:
        cursor.execute(
            "UPDATE authorities SET email = ? WHERE username = ? AND (email IS NULL OR email = '')",
            ('authority@example.com', 'authority')
        )

    # Pre-seed demo Citizens if not exists
    cursor.execute("SELECT id FROM citizens WHERE username = ?", ('CITIZEN-80124',))
    if not cursor.fetchone():
        citizen_pass = generate_password_hash('citizen123')
        cursor.execute('''
            INSERT INTO citizens (username, full_name, mobile, email, password_hash, district, taluk, gram_panchayat, village)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', ('CITIZEN-80124', 'Ramesh Chandra Patel', '9876543210', 'ramesh.patel@example.com', citizen_pass, 
              'Bengaluru Rural', 'Devanahalli', 'Vijayapura Gram Panchayat', 'Avathi Village'))
        
        cursor.execute('''
            INSERT INTO citizens (username, full_name, mobile, email, password_hash, district, taluk, gram_panchayat, village)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', ('CITIZEN-80125', 'Sunita Devi Sharma', '9812345678', 'sunita.sharma@example.com', citizen_pass, 
              'Mysuru', 'Nanjangud', 'Hullahalli Gram Panchayat', 'Suttur Village'))
        print("Demo citizens seeded: 'CITIZEN-80124' and 'CITIZEN-80125' (password: citizen123)")
    else:
        cursor.execute(
            "UPDATE citizens SET email = ? WHERE username = ? AND (email IS NULL OR email = '')",
            ('ramesh.patel@example.com', 'CITIZEN-80124')
        )
        cursor.execute(
            "UPDATE citizens SET email = ? WHERE username = ? AND (email IS NULL OR email = '')",
            ('sunita.sharma@example.com', 'CITIZEN-80125')
        )

    # Pre-seed realistic complaints for demonstration
    cursor.execute("SELECT COUNT(*) as count FROM grievances")
    count = cursor.fetchone()['count']
    if count == 0:
        demo_grievances = [
            (
                'GRV-2026-1001', 1, 'Ramesh Chandra Patel', '9876543210',
                'Drinking Water & Borewell',
                'Community Borewell Pump Damaged Near Village School',
                'The main community hand-pump motor near the government primary school has been burnt out for 4 days. Around 65 households currently lack drinking water access.',
                'Urgent',
                'Bengaluru Rural', 'Devanahalli', 'Vijayapura Gram Panchayat', 'Avathi Village',
                'In Progress',
                'Technician team dispatched. New motor replacement requisition approved by Taluk engineer.',
                '2026-11-20 09:30:00'
            ),
            (
                'GRV-2026-1002', 1, 'Ramesh Chandra Patel', '9876543210',
                'Electricity & Streetlights',
                'Streetlights non-functional on Temple Road',
                'Four consecutive streetlight poles on the main approach to the temple have faulty wiring, causing safety issues after sunset.',
                'Normal',
                'Bengaluru Rural', 'Devanahalli', 'Vijayapura Gram Panchayat', 'Avathi Village',
                'Pending',
                'Grievance registered and forwarded to Gram Panchayat Electrical Lineman.',
                '2026-11-22 14:15:00'
            ),
            (
                'GRV-2026-1003', 2, 'Sunita Devi Sharma', '9812345678',
                'Roads & Drainage',
                'Heavy Monsoon Sludge Blockage in Open Drainage Canal',
                'Monsoon silt has blocked the concrete canal near the milk dairy center, creating foul odor and stagnant water pools.',
                'Urgent',
                'Mysuru', 'Nanjangud', 'Hullahalli Gram Panchayat', 'Suttur Village',
                'Resolved',
                'Sanitation squad deployed with JCB machine. Canal cleared and chlorinated on Nov 21.',
                '2026-11-18 11:00:00'
            ),
            (
                'GRV-2026-1004', 2, 'Sunita Devi Sharma', '9812345678',
                'Sanitation & Solid Waste',
                'Waste Collection Tractor Missed Schedule for Two Weeks',
                'The Gram Panchayat solid waste collection tractor has not serviced West Sector for 14 days.',
                'Normal',
                'Mysuru', 'Nanjangud', 'Hullahalli Gram Panchayat', 'Suttur Village',
                'Under Review',
                'Inspecting vehicle roster with Panchayat supervisor.',
                '2026-11-23 08:45:00'
            ),
            (
                'GRV-2026-1005', 1, 'Ramesh Chandra Patel', '9876543210',
                'Agriculture & Irrigation',
                'Irrigation Canal Sluice Gate Leakage',
                'Water is leaking from the secondary feeder canal gate, causing localized waterlogging in lower paddy fields.',
                'Emergency',
                'Bengaluru Rural', 'Devanahalli', 'Vijayapura Gram Panchayat', 'Avathi Village',
                'In Progress',
                'Irrigation department assistant executive engineer alerted. Temporary sandbag barrier placed.',
                '2026-11-21 16:20:00'
            )
        ]

        for g in demo_grievances:
            cursor.execute('''
                INSERT INTO grievances (
                    complaint_id, citizen_id, citizen_name, mobile, category,
                    title, description, urgency, district, taluk,
                    gram_panchayat, village, status, admin_remarks, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (g[0], g[1], g[2], g[3], g[4], g[5], g[6], g[7], g[8], g[9], g[10], g[11], g[12], g[13], g[14], g[14]))

            # Insert initial log
            g_id = cursor.lastrowid
            cursor.execute('''
                INSERT INTO grievance_logs (grievance_id, status, remarks, updated_by, created_at)
                VALUES (?, ?, ?, ?, ?)
            ''', (g_id, g[12], g[13], 'PDO Officer', g[14]))

        print("Demo grievances seeded successfully!")

    conn.commit()
    conn.close()

if __name__ == '__main__':
    init_db()
    print("Database initialized successfully at:", DATABASE_PATH)
