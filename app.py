import os
import re
import json
import random
import secrets
import smtplib
import ssl
import requests
from dotenv import load_dotenv
load_dotenv()
from email.message import EmailMessage
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_from_directory, abort
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from database import get_db_connection, init_db


def _load_local_env():
    """Loads environment variables from a local .env file if present without overriding existing env vars."""
    env_path = os.path.join(os.path.dirname(__file__), '.env')
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, 'r', encoding='utf-8') as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                key, value = line.split('=', 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except OSError:
        pass


_load_local_env()

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'rural-management-secret-key-2026-college-project')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
ALLOWED_PHOTO_EXTENSIONS = {'jpg', 'jpeg', 'png'}
MAX_PHOTO_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024

# Ensure database is initialized at startup
init_db()


def save_complaint_photo(file_storage, complaint_id):
    """
    Validates and securely saves an optional complaint photo (JPG/JPEG/PNG).
    Returns (relative_path_or_empty, error_message_or_none).
    """
    if not file_storage or not file_storage.filename or not file_storage.filename.strip():
        return '', None

    safe_original = secure_filename(file_storage.filename.strip())
    if not safe_original or '.' not in safe_original:
        return None, 'Invalid photo filename. Please upload a JPG, JPEG, or PNG image.'

    ext = safe_original.rsplit('.', 1)[1].lower()
    if ext not in ALLOWED_PHOTO_EXTENSIONS:
        return None, 'Unsupported photo format. Only JPG, JPEG, and PNG images are allowed.'

    stream = file_storage.stream
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(0)
    if size <= 0:
        return None, 'Uploaded photo file is empty.'
    if size > MAX_PHOTO_SIZE_BYTES:
        return None, 'Photo size exceeds the 5 MB limit.'

    header = stream.read(16)
    stream.seek(0)
    is_jpeg = header.startswith(b'\xff\xd8\xff')
    is_png = header.startswith(b'\x89PNG\r\n\x1a\n')
    if not (is_jpeg or is_png):
        return None, 'Invalid image content. Please upload a valid JPG, JPEG, or PNG image.'

    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    unique_filename = f"{complaint_id}_{secrets.token_hex(4)}_{safe_original}"
    dest_path = os.path.join(UPLOAD_FOLDER, unique_filename)
    file_storage.save(dest_path)
    return f"uploads/{unique_filename}", None


# -------------------------------------------------------------------------
# Authentication Decorators (Simple & Beginner-friendly)
# -------------------------------------------------------------------------
def citizen_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get('user_type') != 'citizen':
            flash('Please log in with your Citizen account to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get('user_type') != 'admin':
            flash('Restricted area: Panchayat Officer login required.', 'danger')
            return redirect(url_for('login', role='admin'))
        return f(*args, **kwargs)
    return decorated_function


def authority_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get('user_type') != 'authority':
            flash('Restricted area: Authority Officer login required.', 'danger')
            next_path = request.path if request.method == 'GET' and request.path.startswith('/authority/') else None
            return redirect(url_for('authority_login', next=next_path) if next_path else url_for('authority_login'))
        return f(*args, **kwargs)
    return decorated_function


@app.context_processor
def inject_authority_notifications():
    """Provides pending authority acknowledgement count for the top-right dashboard icon."""
    if session.get('user_type') != 'authority':
        return {'pending_ack_count': 0}

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM email_tracking WHERE ack_status = 'Pending Acknowledgement'"
        )
        pending_ack_count = cursor.fetchone()[0]
        conn.close()
    except Exception:
        pending_ack_count = 0

    return {'pending_ack_count': pending_ack_count}


# -------------------------------------------------------------------------
# Helper Functions
# -------------------------------------------------------------------------
def generate_unique_username(cursor):
    """Generates a unique citizen username like CITIZEN-84920"""
    while True:
        num = random.randint(10000, 99999)
        uname = f"CITIZEN-{num}"
        cursor.execute("SELECT id FROM citizens WHERE username = ?", (uname,))
        if not cursor.fetchone():
            return uname


def generate_unique_complaint_id(cursor):
    """Generates a unique complaint ID like GRV-2026-4819"""
    year = datetime.now().year
    while True:
        num = random.randint(1000, 9999)
        cid = f"GRV-{year}-{num}"
        cursor.execute("SELECT id FROM grievances WHERE complaint_id = ?", (cid,))
        if not cursor.fetchone():
            return cid


def get_system_stats():
    """Calculates overall complaint metrics for display in headers and cards."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM grievances")
    total = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM grievances WHERE status = 'Pending'")
    pending = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM grievances WHERE status = 'Under Review'")
    under_review = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM grievances WHERE status = 'In Progress'")
    in_progress = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM grievances WHERE status = 'Resolved'")
    resolved = cursor.fetchone()[0]

    conn.close()
    return {
        'total': total,
        'pending': pending,
        'under_review': under_review,
        'in_progress': in_progress,
        'resolved': resolved
    }


EMAIL_REGEX = re.compile(r'^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$')


def is_valid_email(email_address):
    """Validates basic email format and prevents header injection characters."""
    if not isinstance(email_address, str):
        return False
    cleaned = email_address.strip()
    if not cleaned or len(cleaned) > 254:
        return False
    if any(ch in cleaned for ch in ('\r', '\n', ' ')):
        return False
    return bool(EMAIL_REGEX.match(cleaned))


def get_smtp_config():
    """Reads SMTP settings from environment variables and reports any missing required settings."""
    smtp_host = (os.environ.get('SMTP_HOST') or os.environ.get('MAIL_SERVER') or '').strip()
    smtp_port_raw = (os.environ.get('SMTP_PORT') or os.environ.get('MAIL_PORT') or '587').strip()
    smtp_user = (os.environ.get('SMTP_USER') or os.environ.get('MAIL_USERNAME') or '').strip()
    smtp_password = os.environ.get('SMTP_PASSWORD') or os.environ.get('MAIL_PASSWORD') or ''
    smtp_from = (os.environ.get('SMTP_FROM') or os.environ.get('MAIL_DEFAULT_SENDER') or smtp_user).strip()

    missing = []
    if not smtp_host:
        missing.append('SMTP_HOST')
    if not smtp_user:
        missing.append('SMTP_USER')
    if not smtp_password:
        missing.append('SMTP_PASSWORD')

    ssl_env = os.environ.get('SMTP_USE_SSL')
    tls_env = os.environ.get('SMTP_USE_TLS', 'true')

    try:
        smtp_port = int(smtp_port_raw)
    except ValueError:
        smtp_port = None

    if smtp_port == 465:
        use_ssl = True
        use_tls = False
    else:
        use_ssl = (ssl_env or 'false').lower() in ('1', 'true', 'yes')
        use_tls = False if use_ssl else tls_env.lower() in ('1', 'true', 'yes')

    return {
        'host': smtp_host,
        'port': smtp_port,
        'port_raw': smtp_port_raw,
        'user': smtp_user,
        'password': smtp_password,
        'from_addr': smtp_from or smtp_user,
        'use_ssl': use_ssl,
        'use_tls': use_tls,
    }, missing



def send_email(to_email, subject, body, recipient_label='citizen'):
    """
    Sends an email using Brevo HTTPS API.
    Returns (success, status_message).
    """
    recipient = (to_email or '').strip()

    if not is_valid_email(recipient):
        return False, f'Email not sent: {recipient_label} does not have a valid registered email address.'

    clean_subject = (subject or '').replace('\r', ' ').replace('\n', ' ').strip()
    clean_body = (body or '').strip()

    if not clean_subject or not clean_body:
        return False, 'Email not sent: subject and message body are required.'

    api_key = os.getenv('BREVO_API_KEY')
    sender_email = os.getenv('BREVO_SENDER_EMAIL')
    sender_name = os.getenv(
        'BREVO_SENDER_NAME',
        'Rural Grievance Management System'
    )

    missing = []
    if not api_key:
        missing.append('BREVO_API_KEY')
    if not sender_email:
        missing.append('BREVO_SENDER_EMAIL')

    if missing:
        return False, (
            f"Email not sent: missing environment variable(s): "
            f"{', '.join(missing)}."
        )

    if not is_valid_email(sender_email):
        return False, 'Email not sent: BREVO_SENDER_EMAIL is invalid.'

    url = 'https://api.brevo.com/v3/smtp/email'

    headers = {
        'accept': 'application/json',
        'api-key': api_key,
        'content-type': 'application/json'
    }

    payload = {
        'sender': {
            'name': sender_name,
            'email': sender_email
        },
        'to': [
            {'email': recipient}
        ],
        'subject': clean_subject,
        'textContent': clean_body
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=20
        )

        if response.status_code in (200, 201, 202):
            return True, f'Email accepted by Brevo for {recipient}.'

        print(
            f"Brevo API error: HTTP {response.status_code}"
        )

        if response.status_code == 401:
            return False, 'Email delivery failed: Brevo API authentication failed. Check your API key.'

        if response.status_code == 400:
            return False, 'Email delivery failed: Brevo rejected the email details. Check your verified sender and recipient information.'

        return False, (
            f'Email delivery failed: Brevo API returned '
            f'HTTP {response.status_code}.'
        )

    except requests.exceptions.Timeout:
        return False, 'Email delivery failed: Brevo API request timed out.'

    except requests.exceptions.ConnectionError:
        return False, 'Email delivery failed: could not connect to Brevo API.'

    except requests.exceptions.RequestException as exc:
        print(f"Brevo request error: {type(exc).__name__}")
        return False, 'Email delivery failed: Brevo API request error.'

    except Exception as exc:
        print(f"Unexpected email error: {type(exc).__name__}")
        return False, 'Email delivery failed: unexpected application error.'



def send_complaint_acknowledgement_email(to_email, citizen_name, complaint_id, title, category, district, taluk, gram_panchayat):
    """Sends an automatic acknowledgement email after a citizen submits a grievance."""
    subject = f'Complaint Registered ({complaint_id}) - Rural Grievance Management System'
    body = (
        f"Dear {citizen_name},\n\n"
        f"Thank you for submitting your grievance. Your complaint has been registered in the Rural Grievance Management System.\n\n"
        f"Complaint Details:\n"
        f"- Complaint ID: {complaint_id}\n"
        f"- Title: {title}\n"
        f"- Category: {category}\n"
        f"- Jurisdiction: {gram_panchayat}, {taluk}, {district}\n"
        f"- Current Status: Pending\n\n"
        f"You can track real-time updates anytime using your Complaint ID ({complaint_id}).\n\n"
        f"Regards,\n"
        f"Rural Care - Gram Panchayat Portal"
    )
    return send_email(to_email, subject, body)


def send_status_update_email(to_email, citizen_name, complaint_id, title, new_status, remarks, updated_by):
    """Sends a status update or resolution notification email when authority updates a complaint."""
    if new_status == 'Resolved':
        subject = f'Complaint Resolved ({complaint_id}) - Rural Grievance Management System'
        intro = 'Good news! Your rural grievance has been marked as RESOLVED by the Authority.'
    else:
        subject = f'Complaint Status Updated to {new_status} ({complaint_id})'
        intro = f'Your rural grievance status has been updated to "{new_status}".'

    body = (
        f"Dear {citizen_name},\n\n"
        f"{intro}\n\n"
        f"Complaint Details:\n"
        f"- Complaint ID: {complaint_id}\n"
        f"- Title: {title}\n"
        f"- Updated Status: {new_status}\n"
        f"- Official Remarks: {remarks}\n"
        f"- Updated By: {updated_by}\n\n"
        f"You can view the complete timeline on the Grievance Status Tracker.\n\n"
        f"Regards,\n"
        f"Rural Care - Authority Grievance Portal"
    )
    return send_email(to_email, subject, body)


def get_target_authority_for_district(cursor, district):
    """Finds the respective authority officer for a given district (or default all-district authority)."""
    cursor.execute('''
        SELECT * FROM authorities
        WHERE LOWER(TRIM(district)) = LOWER(TRIM(?))
          AND TRIM(COALESCE(email, '')) != ''
        ORDER BY id ASC LIMIT 1
    ''', (district or '',))
    authority = cursor.fetchone()
    if authority:
        return authority

    cursor.execute('''
        SELECT * FROM authorities
        WHERE TRIM(COALESCE(email, '')) != ''
        ORDER BY CASE WHEN LOWER(TRIM(district)) IN ('all districts', 'all', '') THEN 0 ELSE 1 END, id ASC
        LIMIT 1
    ''')
    authority = cursor.fetchone()
    if authority:
        return authority

    cursor.execute("SELECT * FROM authorities ORDER BY id ASC LIMIT 1")
    return cursor.fetchone()


def notify_authority_on_complaint(grievance_id, complaint_id, citizen_name, title, category, urgency, district, taluk, gram_panchayat):
    """
    Sends a complaint notification email with a unique acknowledgement link to the respective authority
    and records the tracking status in email_tracking without creating duplicates.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    authority = get_target_authority_for_district(cursor, district)
    if not authority:
        conn.close()
        return False, 'No authority officer configured for email notification.'

    # Avoid duplicate email tracking records for the same complaint and authority
    cursor.execute(
        "SELECT id FROM email_tracking WHERE grievance_id = ? AND authority_id = ?",
        (grievance_id, authority['id'])
    )
    if cursor.fetchone():
        conn.close()
        return True, 'Authority notification record already exists.'

    ack_token = secrets.token_urlsafe(32)
    ack_link = url_for('authority_acknowledge', token=ack_token, _external=True)
    authority_email = (authority['email'] or '').strip()
    subject = f'New Citizen Complaint ({complaint_id}) - {category}'

    body = (
        f"Dear {authority['full_name']},\n\n"
        f"A new citizen grievance has been submitted and assigned for your review.\n\n"
        f"Complaint Summary:\n"
        f"- Complaint ID: {complaint_id}\n"
        f"- Citizen Name: {citizen_name}\n"
        f"- Title: {title}\n"
        f"- Category: {category}\n"
        f"- Priority: {urgency}\n"
        f"- Jurisdiction: {gram_panchayat}, {taluk}, {district}\n\n"
        f"Please acknowledge receipt of this complaint using the secure link below:\n"
        f"{ack_link}\n\n"
        f"Regards,\n"
        f"Rural Care - Grievance Monitoring System"
    )

    email_ok, email_msg = send_email(authority_email, subject, body, recipient_label='authority')
    email_status = 'Sent' if email_ok else 'Failed'
    error_message = '' if email_ok else email_msg
    sent_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    cursor.execute('''
        INSERT INTO email_tracking (
            grievance_id, authority_id, authority_email, email_subject,
            email_status, error_message, sent_at, ack_token, ack_status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending Acknowledgement')
    ''', (
        grievance_id, authority['id'], authority_email or 'Not Configured',
        subject, email_status, error_message, sent_at, ack_token
    ))

    conn.commit()
    conn.close()
    return email_ok, email_msg


# -------------------------------------------------------------------------
# Routes
# -------------------------------------------------------------------------

@app.route('/')
def index():
    """Homepage with rural-themed welcome section and live statistics."""
    stats = get_system_stats()
    return render_template('index.html', stats=stats)


@app.route('/service-worker.js')
def service_worker():
    """Serves the PWA service worker at root scope '/' with no-cache headers."""
    response = send_from_directory(
        os.path.join(BASE_DIR, 'static'),
        'service-worker.js',
        mimetype='application/javascript'
    )
    response.headers['Cache-Control'] = 'no-cache'
    response.headers['Service-Worker-Allowed'] = '/'
    return response


@app.route('/api/locations')
def api_locations():
    """Returns the official Karnataka LGD hierarchy of Districts, Taluks, and Gram Panchayats."""
    json_path = os.path.join(app.static_folder, 'data', 'karnataka_lgd.json')
    if os.path.exists(json_path):
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return jsonify(data)
    return jsonify({}), 404


@app.route('/register', methods=['GET', 'POST'])
def register():
    """
    Citizen Registration:
    - Step 1: Mobile verification.
    - Step 2: District, Taluk, Gram Panchayat, and Village location details (No house numbers).
    - Generates and returns a unique Username.
    """
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        mobile = request.form.get('mobile', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        # Location Fields (Strictly District, Taluk, Gram Panchayat from official LGD)
        district = request.form.get('district', '').strip()
        taluk = request.form.get('taluk', '').strip()
        gram_panchayat = request.form.get('gram_panchayat', '').strip()
        village = request.form.get('village', '').strip() or gram_panchayat

        # Basic validations
        if not (full_name and mobile and password and district and taluk and gram_panchayat):
            flash('Please fill in all required fields including District, Taluk, and Gram Panchayat.', 'danger')
            return redirect(url_for('register'))

        if email and not is_valid_email(email):
            flash('Please enter a valid email address.', 'danger')
            return redirect(url_for('register'))

        if len(mobile) != 10 or not mobile.isdigit():
            flash('Please enter a valid 10-digit mobile number.', 'danger')
            return redirect(url_for('register'))

        if password != confirm_password:
            flash('Passwords do not match. Please try again.', 'danger')
            return redirect(url_for('register'))

        conn = get_db_connection()
        cursor = conn.cursor()

        # Check if mobile already exists
        cursor.execute("SELECT username FROM citizens WHERE mobile = ?", (mobile,))
        existing = cursor.fetchone()
        if existing:
            conn.close()
            flash(f"Mobile number is already registered with Username: {existing['username']}. Please login.", 'warning')
            return redirect(url_for('login'))

        # Generate unique citizen username
        unique_username = generate_unique_username(cursor)
        password_hash = generate_password_hash(password)

        cursor.execute('''
            INSERT INTO citizens (username, full_name, mobile, email, password_hash, district, taluk, gram_panchayat, village)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (unique_username, full_name, mobile, email, password_hash, district, taluk, gram_panchayat, village))

        conn.commit()
        conn.close()

        flash(f"Registration Successful! Your unique Username is: {unique_username}. Please note this down and log in.", 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login handling for both Citizens (Username + Password) and Admin Officers."""
    role = request.args.get('role', 'citizen')

    if request.method == 'POST':
        login_type = request.form.get('login_type', 'citizen')
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if not (username and password):
            flash('Please provide both username and password.', 'danger')
            return redirect(url_for('login', role=login_type))

        conn = get_db_connection()
        cursor = conn.cursor()

        if login_type == 'admin':
            cursor.execute("SELECT * FROM admins WHERE username = ?", (username,))
            admin = cursor.fetchone()
            conn.close()

            if admin and check_password_hash(admin['password_hash'], password):
                session.clear()
                session['user_id'] = admin['id']
                session['username'] = admin['username']
                session['full_name'] = admin['full_name']
                session['user_type'] = 'admin'
                flash(f"Welcome back, Officer {admin['full_name']}.", 'success')
                return redirect(url_for('admin_dashboard'))
            else:
                flash('Invalid officer credentials. Please check your username and password.', 'danger')
                return redirect(url_for('login', role='admin'))

        else:
            # Citizen Login using Unique Username & Password
            cursor.execute("SELECT * FROM citizens WHERE username = ?", (username,))
            citizen = cursor.fetchone()
            conn.close()

            if citizen and check_password_hash(citizen['password_hash'], password):
                session.clear()
                session['user_id'] = citizen['id']
                session['username'] = citizen['username']
                session['full_name'] = citizen['full_name']
                session['user_type'] = 'citizen'
                flash(f"Welcome back, {citizen['full_name']}!", 'success')
                return redirect(url_for('citizen_dashboard'))
            else:
                flash('Invalid Citizen Username or Password. Please check and retry.', 'danger')
                return redirect(url_for('login'))

    return render_template('login.html', role=role)


@app.route('/logout')
def logout():
    """Logs out user and clears session."""
    session.clear()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('login'))


@app.route('/citizen/dashboard')
@citizen_required
def citizen_dashboard():
    """Citizen Dashboard: view submitted grievances and personal overview."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM citizens WHERE id = ?", (session['user_id'],))
    citizen = cursor.fetchone()

    cursor.execute("SELECT * FROM grievances WHERE citizen_id = ? ORDER BY created_at DESC", (session['user_id'],))
    my_complaints = cursor.fetchall()

    pending_count = sum(1 for c in my_complaints if c['status'] in ['Pending', 'Under Review'])
    in_progress_count = sum(1 for c in my_complaints if c['status'] == 'In Progress')
    resolved_count = sum(1 for c in my_complaints if c['status'] == 'Resolved')

    conn.close()
    return render_template('citizen_dashboard.html',
                           citizen=citizen,
                           my_complaints=my_complaints,
                           pending_count=pending_count,
                           in_progress_count=in_progress_count,
                           resolved_count=resolved_count)


@app.route('/citizen/submit', methods=['GET', 'POST'])
@citizen_required
def submit_grievance():
    """Submit a new grievance with unique Complaint ID and village-level location."""
    if request.method == 'POST':
        category = request.form.get('category', '').strip()
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        urgency = request.form.get('urgency', 'Normal')

        # Location details (Strictly District, Taluk, Gram Panchayat)
        district = request.form.get('district', '').strip()
        taluk = request.form.get('taluk', '').strip()
        gram_panchayat = request.form.get('gram_panchayat', '').strip()
        village = request.form.get('village', '').strip() or gram_panchayat

        if not (category and title and description and district and taluk and gram_panchayat):
            flash('Please complete all grievance details including District, Taluk, and Gram Panchayat.', 'danger')
            return redirect(url_for('citizen_dashboard'))

        conn = get_db_connection()
        cursor = conn.cursor()

        # Fetch citizen details
        cursor.execute("SELECT full_name, mobile, email FROM citizens WHERE id = ?", (session['user_id'],))
        citizen = cursor.fetchone()

        complaint_id = generate_unique_complaint_id(cursor)

        photo_file = request.files.get('complaint_photo')
        photo_path, photo_error = save_complaint_photo(photo_file, complaint_id)
        if photo_error:
            conn.close()
            flash(photo_error, 'danger')
            return redirect(url_for('citizen_dashboard'))

        try:
            cursor.execute('''
                INSERT INTO grievances (
                    complaint_id, citizen_id, citizen_name, mobile, category,
                    title, description, urgency, district, taluk,
                    gram_panchayat, village, status, admin_remarks, photo_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', 'Grievance submitted. Awaiting Gram Panchayat inspection.', ?)
            ''', (
                complaint_id, session['user_id'], citizen['full_name'], citizen['mobile'], category,
                title, description, urgency, district, taluk,
                gram_panchayat, village, photo_path
            ))

            grievance_id = cursor.lastrowid

            # Insert audit trail log
            cursor.execute('''
                INSERT INTO grievance_logs (grievance_id, status, remarks, updated_by)
                VALUES (?, 'Pending', 'Grievance registered in Gram Panchayat system.', ?)
            ''', (grievance_id, citizen['full_name']))

            conn.commit()
        except Exception:
            conn.rollback()
            if photo_path:
                saved_abs = os.path.join(BASE_DIR, photo_path)
                if os.path.exists(saved_abs):
                    os.remove(saved_abs)
            conn.close()
            raise
        conn.close()

        flash(f"Grievance submitted successfully! Your Complaint ID is: {complaint_id}. You can track it anytime.", 'success')

        email_ok, email_msg = send_complaint_acknowledgement_email(
            citizen['email'],
            citizen['full_name'],
            complaint_id,
            title,
            category,
            district,
            taluk,
            gram_panchayat
        )
        flash(email_msg, 'info' if email_ok else 'warning')

        try:
            auth_ok, auth_msg = notify_authority_on_complaint(
                grievance_id,
                complaint_id,
                citizen['full_name'],
                title,
                category,
                urgency,
                district,
                taluk,
                gram_panchayat
            )
            if not auth_ok:
                flash(f'Authority notification: {auth_msg}', 'warning')
        except Exception as exc:
            flash(f'Authority notification could not be sent: {exc}', 'warning')

        return redirect(url_for('track_status', complaint_id=complaint_id))

    return redirect(url_for('citizen_dashboard'))


@app.route('/track')
def track_status():
    """Public & Citizen Grievance Tracking by Complaint ID or Mobile number."""
    search_id = request.args.get('complaint_id', '').strip()
    complaint = None
    logs = []

    if search_id:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Look up by Complaint ID or Mobile
        cursor.execute('''
            SELECT * FROM grievances
            WHERE complaint_id = ? OR mobile = ?
            ORDER BY created_at DESC LIMIT 1
        ''', (search_id, search_id))
        complaint = cursor.fetchone()

        if complaint:
            cursor.execute('''
                SELECT * FROM grievance_logs
                WHERE grievance_id = ?
                ORDER BY created_at ASC
            ''', (complaint['id'],))
            logs = cursor.fetchall()

        conn.close()

    return render_template('track_status.html', search_id=search_id, complaint=complaint, logs=logs)


@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    """Admin Dashboard: statistics, Chart.js breakdown, and grievance management roster."""
    conn = get_db_connection()
    cursor = conn.cursor()

    stats = get_system_stats()

    # Category Breakdown for Chart.js
    cursor.execute("SELECT category, COUNT(*) as count FROM grievances GROUP BY category")
    category_counts = {row['category']: row['count'] for row in cursor.fetchall()}

    # Status Breakdown for Chart.js
    cursor.execute("SELECT status, COUNT(*) as count FROM grievances GROUP BY status")
    status_counts = {row['status']: row['count'] for row in cursor.fetchall()}

    # All Grievances
    cursor.execute("SELECT * FROM grievances ORDER BY created_at DESC")
    grievances = cursor.fetchall()

    conn.close()
    return render_template('admin_dashboard.html',
                           stats=stats,
                           category_counts=category_counts,
                           status_counts=status_counts,
                           grievances=grievances)


@app.route('/admin/update-status', methods=['POST'])
@admin_required
def admin_update_status():
    """Admin updates status and remarks for a grievance."""
    complaint_id = request.form.get('complaint_id', '').strip()
    status = request.form.get('status', '').strip()
    admin_remarks = request.form.get('admin_remarks', '').strip()

    if not (complaint_id and status and admin_remarks):
        flash('Complaint ID, Status, and Remarks are required to update.', 'danger')
        return redirect(url_for('admin_dashboard'))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM grievances WHERE complaint_id = ?", (complaint_id,))
    g = cursor.fetchone()

    if not g:
        conn.close()
        flash('Complaint not found.', 'danger')
        return redirect(url_for('admin_dashboard'))

    resolved_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S') if status == 'Resolved' else None

    cursor.execute('''
        UPDATE grievances
        SET status = ?, admin_remarks = ?, resolved_at = COALESCE(?, resolved_at), updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    ''', (status, admin_remarks, resolved_at, g['id']))

    # Append to grievance logs
    cursor.execute('''
        INSERT INTO grievance_logs (grievance_id, status, remarks, updated_by)
        VALUES (?, ?, ?, ?)
    ''', (g['id'], status, admin_remarks, session.get('full_name', 'Panchayat Officer')))

    conn.commit()
    conn.close()

    flash(f"Complaint {complaint_id} status updated to {status} successfully.", 'success')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/reports')
@admin_required
def admin_reports():
    """Printable administrative reports and grievance analytics."""
    conn = get_db_connection()
    cursor = conn.cursor()

    stats = get_system_stats()

    cursor.execute("SELECT category, COUNT(*) as count FROM grievances GROUP BY category")
    category_counts = {row['category']: row['count'] for row in cursor.fetchall()}

    cursor.execute("SELECT category, COUNT(*) as count FROM grievances WHERE status = 'Resolved' GROUP BY category")
    resolved_by_cat = {row['category']: row['count'] for row in cursor.fetchall()}

    cursor.execute("SELECT * FROM grievances ORDER BY created_at DESC")
    grievances = cursor.fetchall()

    conn.close()
    return render_template('admin_reports.html',
                           stats=stats,
                           category_counts=category_counts,
                           resolved_by_cat=resolved_by_cat,
                           grievances=grievances,
                           current_date=datetime.now().strftime('%d %B %Y'))


# -------------------------------------------------------------------------
# Authority Module Routes (Separate Officer Portal & Dashboard)
# -------------------------------------------------------------------------
AUTHORITY_CATEGORIES = [
    'Drinking Water & Borewell',
    'Electricity & Streetlights',
    'Roads & Drainage',
    'Sanitation & Solid Waste',
    'Agriculture & Irrigation',
    'Public Distribution (Ration)',
    'Health & Primary Centre',
    'Other Rural Amenities'
]

ALLOWED_STATUSES = ['Pending', 'Under Review', 'In Progress', 'Resolved', 'Rejected']


@app.route('/authority/login', methods=['GET', 'POST'])
def authority_login():
    """Dedicated login page and session authentication for Authority Officers."""
    next_url = (request.args.get('next') or request.form.get('next') or '').strip()
    safe_next = next_url if (next_url.startswith('/authority/') and not next_url.startswith('//')) else ''

    if session.get('user_type') == 'authority' and request.method == 'GET':
        return redirect(safe_next or url_for('authority_dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if not (username and password):
            flash('Please provide both Authority username and password.', 'danger')
            return redirect(url_for('authority_login', next=safe_next) if safe_next else url_for('authority_login'))

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM authorities WHERE username = ?", (username,))
        authority = cursor.fetchone()
        conn.close()

        if authority and check_password_hash(authority['password_hash'], password):
            session.clear()
            session['user_id'] = authority['id']
            session['username'] = authority['username']
            session['full_name'] = authority['full_name']
            session['designation'] = authority['designation']
            session['user_type'] = 'authority'
            flash(f"Welcome back, {authority['full_name']}.", 'success')
            return redirect(safe_next or url_for('authority_dashboard'))

        flash('Invalid Authority Officer credentials. Please check your username and password.', 'danger')
        return redirect(url_for('authority_login', next=safe_next) if safe_next else url_for('authority_login'))

    return render_template('authority_login.html', next_url=safe_next)


@app.route('/authority/logout')
def authority_logout():
    """Separate logout endpoint for Authority Officers."""
    session.clear()
    flash('You have been logged out from the Authority Portal.', 'info')
    return redirect(url_for('authority_login'))


@app.route('/authority/dashboard')
@authority_required
def authority_dashboard():
    """Authority Dashboard: overview metrics and filtered citizen complaints."""
    district_filter = request.args.get('district', '').strip()
    taluk_filter = request.args.get('taluk', '').strip()
    gp_filter = request.args.get('gram_panchayat', '').strip()
    category_filter = request.args.get('category', '').strip()

    stats = get_system_stats()

    query = """
        SELECT g.*, COALESCE(c.email, '') AS citizen_email
        FROM grievances g
        LEFT JOIN citizens c ON g.citizen_id = c.id
        WHERE 1=1
    """
    params = []

    if district_filter:
        query += " AND g.district = ?"
        params.append(district_filter)
    if taluk_filter:
        query += " AND g.taluk = ?"
        params.append(taluk_filter)
    if gp_filter:
        query += " AND g.gram_panchayat = ?"
        params.append(gp_filter)
    if category_filter:
        query += " AND g.category = ?"
        params.append(category_filter)

    query += " ORDER BY g.created_at DESC"

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(query, params)
    grievances = cursor.fetchall()

    cursor.execute("SELECT DISTINCT category FROM grievances ORDER BY category ASC")
    db_categories = [row['category'] for row in cursor.fetchall()]

    cursor.execute('''
        SELECT DISTINCT district, taluk, gram_panchayat
        FROM grievances
        ORDER BY district ASC, taluk ASC, gram_panchayat ASC
    ''')
    db_locations = [dict(row) for row in cursor.fetchall()]
    conn.close()

    categories = list(dict.fromkeys(AUTHORITY_CATEGORIES + db_categories))

    return render_template(
        'authority_dashboard.html',
        stats=stats,
        grievances=grievances,
        categories=categories,
        db_locations=db_locations,
        filters={
            'district': district_filter,
            'taluk': taluk_filter,
            'gram_panchayat': gp_filter,
            'category': category_filter
        }
    )


@app.route('/authority/complaint/<complaint_id>')
@authority_required
def authority_complaint_detail(complaint_id):
    """View full citizen complaint details, timeline logs, and update form."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT g.*, COALESCE(c.email, '') AS citizen_email
        FROM grievances g
        LEFT JOIN citizens c ON g.citizen_id = c.id
        WHERE g.complaint_id = ?
    """, (complaint_id,))
    complaint = cursor.fetchone()

    if not complaint:
        conn.close()
        flash('Complaint not found.', 'danger')
        return redirect(url_for('authority_dashboard'))

    cursor.execute('''
        SELECT * FROM grievance_logs
        WHERE grievance_id = ?
        ORDER BY created_at ASC, id ASC
    ''', (complaint['id'],))
    logs = cursor.fetchall()
    conn.close()

    return render_template(
        'authority_complaint_detail.html',
        complaint=complaint,
        logs=logs,
        allowed_statuses=ALLOWED_STATUSES
    )


@app.route('/authority/complaint/<complaint_id>/update', methods=['POST'])
@authority_required
def authority_update_complaint(complaint_id):
    """Update complaint status and add resolution remarks to the existing database."""
    status = request.form.get('status', '').strip()
    remarks = request.form.get('remarks', '').strip()

    if status not in ALLOWED_STATUSES or not remarks:
        flash('Please select a valid status and enter resolution remarks.', 'danger')
        return redirect(url_for('authority_complaint_detail', complaint_id=complaint_id))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT g.id, g.citizen_name, g.title, COALESCE(c.email, '') AS citizen_email
        FROM grievances g
        LEFT JOIN citizens c ON g.citizen_id = c.id
        WHERE g.complaint_id = ?
    """, (complaint_id,))
    grievance = cursor.fetchone()

    if not grievance:
        conn.close()
        flash('Complaint not found.', 'danger')
        return redirect(url_for('authority_dashboard'))

    resolved_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S') if status == 'Resolved' else None

    cursor.execute('''
        UPDATE grievances
        SET status = ?, admin_remarks = ?, resolved_at = COALESCE(?, resolved_at), updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    ''', (status, remarks, resolved_at, grievance['id']))

    updated_by = session.get('full_name', 'Authority Officer')
    designation = session.get('designation')
    if designation:
        updated_by = f"{updated_by} ({designation})"

    cursor.execute('''
        INSERT INTO grievance_logs (grievance_id, status, remarks, updated_by)
        VALUES (?, ?, ?, ?)
    ''', (grievance['id'], status, remarks, updated_by))

    conn.commit()
    conn.close()

    flash(f"Complaint {complaint_id} updated to {status} successfully.", 'success')

    email_ok, email_msg = send_status_update_email(
        grievance['citizen_email'],
        grievance['citizen_name'],
        complaint_id,
        grievance['title'],
        status,
        remarks,
        updated_by
    )
    flash(email_msg, 'info' if email_ok else 'warning')

    return redirect(url_for('authority_complaint_detail', complaint_id=complaint_id))


@app.route('/authority/complaint/<complaint_id>/send-email', methods=['POST'])
@authority_required
def authority_send_email(complaint_id):
    """Send a custom email from the Authority Officer directly to the citizen."""
    subject = request.form.get('subject', '').strip()
    message = request.form.get('message', '').strip()
    redirect_to = request.form.get('redirect_to', 'dashboard').strip()

    def redirect_target():
        if redirect_to == 'detail':
            return redirect(url_for('authority_complaint_detail', complaint_id=complaint_id))
        return redirect(url_for('authority_dashboard'))

    if not subject or not message:
        flash('Email subject and message are required.', 'danger')
        return redirect_target()

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT g.complaint_id, g.citizen_name, g.title, COALESCE(c.email, '') AS citizen_email
        FROM grievances g
        LEFT JOIN citizens c ON g.citizen_id = c.id
        WHERE g.complaint_id = ?
    """, (complaint_id,))
    grievance = cursor.fetchone()
    conn.close()

    if not grievance:
        flash('Complaint not found.', 'danger')
        return redirect(url_for('authority_dashboard'))

    officer_name = session.get('full_name', 'Authority Officer')
    designation = session.get('designation', 'Authority Portal')
    full_body = (
        f"Dear {grievance['citizen_name']},\n\n"
        f"{message}\n\n"
        f"Reference Complaint ID: {grievance['complaint_id']} ({grievance['title']})\n"
        f"Sent by: {officer_name} ({designation})"
    )

    email_ok, email_msg = send_email(grievance['citizen_email'], subject, full_body)
    flash(email_msg, 'success' if email_ok else 'danger')
    return redirect_target()


@app.route('/authority/email-tracking')
@authority_required
def authority_email_tracking():
    """Email Tracking view showing sent/failed authority emails and acknowledgement status."""
    status_filter = request.args.get('status', '').strip()

    query = """
        SELECT
            et.*,
            g.complaint_id,
            g.citizen_name,
            g.title AS complaint_title,
            g.district,
            g.taluk,
            g.gram_panchayat,
            a.full_name AS authority_name,
            a.designation AS authority_designation
        FROM email_tracking et
        JOIN grievances g ON et.grievance_id = g.id
        JOIN authorities a ON et.authority_id = a.id
        WHERE 1=1
    """
    params = []

    if status_filter in ('Sent', 'Failed'):
        query += " AND et.email_status = ?"
        params.append(status_filter)
    elif status_filter in ('Acknowledged', 'Pending Acknowledgement'):
        query += " AND et.ack_status = ?"
        params.append(status_filter)

    query += " ORDER BY et.sent_at DESC, et.id DESC"

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(query, params)
    records = cursor.fetchall()

    cursor.execute("SELECT COUNT(*) FROM email_tracking")
    total_emails = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM email_tracking WHERE email_status = 'Sent'")
    sent_count = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM email_tracking WHERE email_status = 'Failed'")
    failed_count = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM email_tracking WHERE ack_status = 'Acknowledged'")
    acknowledged_count = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM email_tracking WHERE ack_status = 'Pending Acknowledgement'")
    pending_count = cursor.fetchone()[0]
    conn.close()

    brevo_missing = []

    if not os.getenv('BREVO_API_KEY'):
        brevo_missing.append('BREVO_API_KEY')

    if not os.getenv('BREVO_SENDER_EMAIL'):
        brevo_missing.append('BREVO_SENDER_EMAIL')

    return render_template(
        'authority_email_tracking.html',
        records=records,
        status_filter=status_filter,
        brevo_missing=brevo_missing,
        summary={
            'total': total_emails,
            'sent': sent_count,
            'failed': failed_count,
            'acknowledged': acknowledged_count,
            'pending': pending_count
        }
    )


@app.route('/authority/email-tracking/<int:tracking_id>/resend', methods=['POST'])
@authority_required
def authority_resend_email(tracking_id):
    """Retries sending a failed authority complaint notification email without duplicating records."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            et.*,
            g.complaint_id,
            g.citizen_name,
            g.title,
            g.category,
            g.urgency,
            g.district,
            g.taluk,
            g.gram_panchayat,
            a.full_name AS authority_name,
            a.email AS current_authority_email
        FROM email_tracking et
        JOIN grievances g ON et.grievance_id = g.id
        JOIN authorities a ON et.authority_id = a.id
        WHERE et.id = ?
    """, (tracking_id,))
    tracking = cursor.fetchone()

    if not tracking:
        conn.close()
        flash('Email tracking record not found.', 'danger')
        return redirect(url_for('authority_email_tracking'))

    if tracking['email_status'] == 'Sent':
        conn.close()
        flash('This email has already been sent.', 'info')
        return redirect(url_for('authority_email_tracking'))

    target_email = (tracking['current_authority_email'] or tracking['authority_email'] or '').strip()
    ack_link = url_for('authority_acknowledge', token=tracking['ack_token'], _external=True)

    body = (
        f"Dear {tracking['authority_name']},\n\n"
        f"A citizen grievance has been submitted and assigned for your review.\n\n"
        f"Complaint Summary:\n"
        f"- Complaint ID: {tracking['complaint_id']}\n"
        f"- Citizen Name: {tracking['citizen_name']}\n"
        f"- Title: {tracking['title']}\n"
        f"- Category: {tracking['category']}\n"
        f"- Priority: {tracking['urgency']}\n"
        f"- Jurisdiction: {tracking['gram_panchayat']}, {tracking['taluk']}, {tracking['district']}\n\n"
        f"Please acknowledge receipt of this complaint using the secure link below:\n"
        f"{ack_link}\n\n"
        f"Regards,\n"
        f"Rural Care - Grievance Monitoring System"
    )

    email_ok, email_msg = send_email(target_email, tracking['email_subject'], body, recipient_label='authority')
    sent_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    new_status = 'Sent' if email_ok else 'Failed'
    error_message = '' if email_ok else email_msg

    cursor.execute('''
        UPDATE email_tracking
        SET authority_email = ?,
            email_status = ?,
            error_message = ?,
            sent_at = ?
        WHERE id = ?
    ''', (target_email or 'Not Configured', new_status, error_message, sent_at, tracking['id']))

    conn.commit()
    conn.close()

    flash(email_msg, 'success' if email_ok else 'danger')
    return redirect(url_for('authority_email_tracking'))


@app.route('/authority/acknowledge/<token>', methods=['GET', 'POST'])
@authority_required
def authority_acknowledge(token):
    """Secure acknowledgement page accessed via unique link in authority complaint email."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            et.*,
            g.complaint_id,
            g.citizen_name,
            g.mobile,
            g.category,
            g.title,
            g.description,
            g.urgency,
            g.district,
            g.taluk,
            g.gram_panchayat,
            g.village,
            g.status AS complaint_status,
            g.created_at AS complaint_created_at,
            a.full_name AS authority_name,
            a.designation AS authority_designation
        FROM email_tracking et
        JOIN grievances g ON et.grievance_id = g.id
        JOIN authorities a ON et.authority_id = a.id
        WHERE et.ack_token = ?
    """, (token,))
    tracking = cursor.fetchone()

    if not tracking:
        conn.close()
        flash('Invalid or expired acknowledgement link.', 'danger')
        return redirect(url_for('authority_dashboard'))

    # Prevent unauthorized acknowledgement by a different authority officer
    if tracking['authority_id'] != session.get('user_id'):
        conn.close()
        flash('Unauthorized: This acknowledgement link belongs to another authority officer.', 'danger')
        return redirect(url_for('authority_dashboard'))

    if request.method == 'POST':
        if tracking['email_status'] != 'Sent':
            conn.close()
            flash('Cannot acknowledge: this notification email failed to send. Please resend the email first.', 'danger')
            return redirect(url_for('authority_acknowledge', token=token))

        if tracking['ack_status'] == 'Acknowledged':
            conn.close()
            flash('This complaint has already been acknowledged.', 'warning')
            return redirect(url_for('authority_acknowledge', token=token))

        ack_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        cursor.execute('''
            UPDATE email_tracking
            SET ack_status = 'Acknowledged',
                acknowledged_at = ?,
                acknowledged_by = ?
            WHERE id = ? AND email_status = 'Sent' AND ack_status = 'Pending Acknowledgement'
        ''', (ack_time, session.get('user_id'), tracking['id']))

        if cursor.rowcount == 0:
            conn.close()
            flash('This complaint has already been acknowledged.', 'warning')
            return redirect(url_for('authority_acknowledge', token=token))

        updated_by = session.get('full_name', 'Authority Officer')
        designation = session.get('designation')
        if designation:
            updated_by = f"{updated_by} ({designation})"

        cursor.execute('''
            INSERT INTO grievance_logs (grievance_id, status, remarks, updated_by)
            VALUES (?, ?, ?, ?)
        ''', (
            tracking['grievance_id'],
            tracking['complaint_status'],
            'Authority acknowledged complaint receipt via email acknowledgement link.',
            updated_by
        ))

        conn.commit()
        conn.close()
        flash(f"Complaint {tracking['complaint_id']} acknowledged successfully at {ack_time}.", 'success')
        return redirect(url_for('authority_acknowledge', token=token))

    conn.close()
    return render_template('authority_acknowledge.html', tracking=tracking)


@app.route('/uploads/<path:filename>')
def serve_uploaded_photo(filename):
    """Securely serves uploaded complaint photos to authorized Admin, Authority, or owning Citizen."""
    user_type = session.get('user_type')
    if user_type not in ('admin', 'authority', 'citizen'):
        abort(403)

    safe_name = os.path.basename(filename)
    if safe_name != filename or '.' not in safe_name:
        abort(404)
    ext = safe_name.rsplit('.', 1)[1].lower()
    if ext not in ALLOWED_PHOTO_EXTENSIONS:
        abort(404)

    if user_type == 'citizen':
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM grievances WHERE citizen_id = ? AND photo_path = ?",
            (session.get('user_id'), f"uploads/{safe_name}")
        )
        owned = cursor.fetchone()
        conn.close()
        if not owned:
            abort(403)

    return send_from_directory(UPLOAD_FOLDER, safe_name)


@app.errorhandler(413)
def handle_file_too_large(error):
    flash('Uploaded file is too large. Maximum allowed photo size is 5 MB.', 'danger')
    if session.get('user_type') == 'citizen':
        return redirect(url_for('citizen_dashboard'))
    return redirect(url_for('index'))


if __name__ == '__main__':
    # Running locally on http://127.0.0.1:5000
    app.run(host='127.0.0.1', port=5000, debug=True)
