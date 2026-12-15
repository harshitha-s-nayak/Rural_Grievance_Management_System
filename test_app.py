import unittest
from app import app
from database import init_db, get_db_connection

class TestRuralManagementSystem(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        self.client = app.test_client()

    def test_01_homepage(self):
        """Test home page loads with navy blue theme and stats"""
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Rural Care', response.data)
        self.assertIn(b'Gram Panchayat Portal', response.data)

    def test_02_register_page(self):
        """Test registration page loads"""
        response = self.client.get('/register')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Mobile Number Verification', response.data)
        self.assertIn(b'Citizen Enrolment Form', response.data)

    def test_03_citizen_registration_and_username_generation(self):
        """Test registering a new citizen and verifying generated username"""
        import random
        random_mobile = f"99{random.randint(10000000, 99999999)}"
        data = {
            'full_name': 'Anil Gowda',
            'mobile': random_mobile,
            'password': 'password123',
            'confirm_password': 'password123',
            'district': 'Bengaluru Rural',
            'taluk': 'Devanahalli',
            'gram_panchayat': 'Vijayapura Gram Panchayat',
            'village': 'Avathi Village'
        }
        response = self.client.post('/register', data=data, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Registration Successful! Your unique Username is: CITIZEN-', response.data)

        # Verify in database
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT username, full_name FROM citizens WHERE mobile = ?", (random_mobile,))
        row = c.fetchone()
        conn.close()
        self.assertIsNotNone(row)
        self.assertTrue(row['username'].startswith('CITIZEN-'))

    def test_04_citizen_login_and_dashboard(self):
        """Test logging in with citizen credentials and viewing dashboard"""
        response = self.client.post('/login', data={
            'login_type': 'citizen',
            'username': 'CITIZEN-80124',
            'password': 'citizen123'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Citizen Portal', response.data)
        self.assertIn(b'Ramesh Chandra Patel', response.data)

    def test_05_submit_grievance_and_generate_id(self):
        """Test submitting a new grievance and getting unique Complaint ID"""
        # First log in as citizen
        self.client.post('/login', data={
            'login_type': 'citizen',
            'username': 'CITIZEN-80124',
            'password': 'citizen123'
        })

        # Submit grievance
        g_data = {
            'category': 'Drinking Water & Borewell',
            'title': 'Overhead Tank Pipeline Leakage',
            'description': 'Main delivery pipeline from overhead tank has burst, spilling water into the street.',
            'urgency': 'Urgent',
            'district': 'Bengaluru Rural',
            'taluk': 'Devanahalli',
            'gram_panchayat': 'Vijayapura Gram Panchayat',
            'village': 'Avathi Village'
        }
        response = self.client.post('/citizen/submit', data=g_data, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Grievance submitted successfully!', response.data)
        self.assertIn(b'GRV-2026-', response.data)

    def test_06_track_status(self):
        """Test public grievance tracking by Complaint ID"""
        response = self.client.get('/track?complaint_id=GRV-2026-1001')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'GRV-2026-1001', response.data)
        self.assertIn(b'In Progress', response.data)
        self.assertIn(b'Official Panchayat Development Officer (PDO) Remarks', response.data)

    def test_07_admin_login_and_dashboard(self):
        """Test admin login, statistics, and charts"""
        response = self.client.post('/login', data={
            'login_type': 'admin',
            'username': 'admin',
            'password': 'admin123'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Panchayat Officer Console', response.data)
        self.assertIn(b'Grievance Management Roster', response.data)

    def test_08_admin_update_status(self):
        """Test admin updating complaint status and remarks"""
        # Admin login
        self.client.post('/login', data={
            'login_type': 'admin',
            'username': 'admin',
            'password': 'admin123'
        })

        # Update status
        update_data = {
            'complaint_id': 'GRV-2026-1002',
            'status': 'Resolved',
            'admin_remarks': 'Lineman replaced faulty lamp and repaired connection box.'
        }
        response = self.client.post('/admin/update-status', data=update_data, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'status updated to Resolved successfully', response.data)

    def test_09_admin_reports(self):
        """Test printable administrative reports"""
        self.client.post('/login', data={
            'login_type': 'admin',
            'username': 'admin',
            'password': 'admin123'
        })
        response = self.client.get('/admin/reports')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Gram Panchayat Redressal Report', response.data)
        self.assertIn(b'Resolution Efficiency', response.data)

    def test_10_api_locations_karnataka_lgd(self):
        """Test official Karnataka LGD dataset API returns all 31 districts, taluks, and GPs"""
        response = self.client.get('/api/locations')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIsInstance(data, dict)
        self.assertEqual(len(data), 31)  # All 31 Karnataka Districts

        # Verify specific districts
        self.assertIn('Bengaluru Rural', data)
        self.assertIn('Mysuru', data)
        self.assertIn('Belagavi', data)
        self.assertIn('Davangere', data)
        self.assertIn('Vijayanagara', data)

        # Verify taluks and GPs
        self.assertIn('Devanhalli', data['Bengaluru Rural'])
        self.assertIn('Avathi', data['Bengaluru Rural']['Devanhalli'])

        # Verify total Gram Panchayats is greater than 5,900
        total_gps = sum(sum(len(gps) for gps in taluks.values()) for taluks in data.values())
        self.assertGreaterEqual(total_gps, 5900)

    def test_11_grievance_saved_with_lgd_locations(self):
        """Test grievance submission saves District, Taluk, and Gram Panchayat"""
        import random
        random_mobile = f"98{random.randint(10000000, 99999999)}"
        # Register citizen
        reg_data = {
            'full_name': 'Kavita Hegde',
            'mobile': random_mobile,
            'password': 'password123',
            'confirm_password': 'password123',
            'district': 'Uttara Kannada',
            'taluk': 'Sirsi',
            'gram_panchayat': 'Banavasi'
        }
        reg_resp = self.client.post('/register', data=reg_data, follow_redirects=True)
        self.assertEqual(reg_resp.status_code, 200)

        # Query username from DB
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT username, id FROM citizens WHERE mobile = ?", (random_mobile,))
        citizen = c.fetchone()
        conn.close()

        # Login
        self.client.post('/login', data={
            'login_type': 'citizen',
            'username': citizen['username'],
            'password': 'password123'
        })

        # Submit grievance
        g_data = {
            'category': 'Roads & Drainage',
            'title': 'Pothole on Main Temple Approach Road',
            'description': 'Several deep potholes on the main approach to the Banavasi Madhukeshwara temple.',
            'urgency': 'Normal',
            'district': 'Uttara Kannada',
            'taluk': 'Sirsi',
            'gram_panchayat': 'Banavasi'
        }
        g_resp = self.client.post('/citizen/submit', data=g_data, follow_redirects=True)
        self.assertEqual(g_resp.status_code, 200)

        # Verify in database that District, Taluk, and Gram Panchayat are properly saved
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT district, taluk, gram_panchayat FROM grievances WHERE citizen_id = ? ORDER BY id DESC LIMIT 1", (citizen['id'],))
        row = c.fetchone()
        conn.close()
        self.assertIsNotNone(row)
        self.assertEqual(row['district'], 'Uttara Kannada')
        self.assertEqual(row['taluk'], 'Sirsi')
        self.assertEqual(row['gram_panchayat'], 'Banavasi')

    def test_12_officer_portal_link_and_authority_login_page(self):
        """Test Officer Portal sidebar link points to /authority/login and page loads"""
        home_resp = self.client.get('/')
        self.assertEqual(home_resp.status_code, 200)
        self.assertIn(b'href="/authority/login"', home_resp.data)
        self.assertIn(b'Officer Portal', home_resp.data)

        login_resp = self.client.get('/authority/login')
        self.assertEqual(login_resp.status_code, 200)
        self.assertIn(b'Authority Officer Sign In', login_resp.data)

    def test_13_authority_login_invalid_credentials(self):
        """Test invalid credentials show proper error message on authority login"""
        resp = self.client.post('/authority/login', data={
            'username': 'authority',
            'password': 'wrongpassword'
        }, follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Invalid Authority Officer credentials', resp.data)
        self.assertIn(b'Authority Officer Sign In', resp.data)

    def test_14_authority_rbac_blocks_unauthenticated_and_citizens(self):
        """Test unauthenticated users and citizens cannot access authority pages"""
        # Unauthenticated
        unauth_resp = self.client.get('/authority/dashboard', follow_redirects=True)
        self.assertEqual(unauth_resp.status_code, 200)
        self.assertIn(b'Authority Officer login required', unauth_resp.data)

        # Log in as citizen
        self.client.post('/login', data={
            'login_type': 'citizen',
            'username': 'CITIZEN-80124',
            'password': 'citizen123'
        })
        citizen_resp = self.client.get('/authority/dashboard', follow_redirects=True)
        self.assertEqual(citizen_resp.status_code, 200)
        self.assertIn(b'Authority Officer login required', citizen_resp.data)
        self.assertNotIn(b'Filter Citizen Complaints', citizen_resp.data)

    def test_15_authority_login_dashboard_filters_update_and_logout(self):
        """Test authority login, dashboard stats/filters, complaint detail/update, and logout"""
        # Login with valid authority credentials
        login_resp = self.client.post('/authority/login', data={
            'username': 'authority',
            'password': 'authority123'
        }, follow_redirects=True)
        self.assertEqual(login_resp.status_code, 200)
        self.assertIn(b'Authority Grievance Dashboard', login_resp.data)
        self.assertIn(b'GRV-2026-1001', login_resp.data)

        # Filter by district, taluk, gram_panchayat, category
        filter_resp = self.client.get(
            '/authority/dashboard?district=Bengaluru+Rural&taluk=Devanahalli&gram_panchayat=Vijayapura+Gram+Panchayat&category=Drinking+Water+%26+Borewell'
        )
        self.assertEqual(filter_resp.status_code, 200)
        self.assertIn(b'GRV-2026-1001', filter_resp.data)
        self.assertNotIn(b'GRV-2026-1003', filter_resp.data)

        # View complaint detail
        detail_resp = self.client.get('/authority/complaint/GRV-2026-1004')
        self.assertEqual(detail_resp.status_code, 200)
        self.assertIn(b'Complete Complaint Details', detail_resp.data)
        self.assertIn(b'Waste Collection Tractor Missed Schedule for Two Weeks', detail_resp.data)

        # Update complaint status & resolution remarks
        update_resp = self.client.post('/authority/complaint/GRV-2026-1004/update', data={
            'status': 'In Progress',
            'remarks': 'Authority officer dispatched backup collection vehicle.'
        }, follow_redirects=True)
        self.assertEqual(update_resp.status_code, 200)
        self.assertIn(b'updated to In Progress successfully', update_resp.data)
        self.assertIn(b'Authority officer dispatched backup collection vehicle.', update_resp.data)

        # Verify persisted in DB
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT status, admin_remarks FROM grievances WHERE complaint_id = ?", ('GRV-2026-1004',))
        g_row = c.fetchone()
        conn.close()
        self.assertEqual(g_row['status'], 'In Progress')
        self.assertEqual(g_row['admin_remarks'], 'Authority officer dispatched backup collection vehicle.')

        # Separate authority logout
        logout_resp = self.client.get('/authority/logout', follow_redirects=True)
        self.assertEqual(logout_resp.status_code, 200)
        self.assertIn(b'logged out from the Authority Portal', logout_resp.data)

        # Verify session is cleared
        after_logout = self.client.get('/authority/dashboard', follow_redirects=True)
        self.assertIn(b'Authority Officer login required', after_logout.data)

    def test_16_email_validation_and_registration_with_email(self):
        """Test email validation during registration and invalid email rejection"""
        import random
        from app import is_valid_email

        self.assertTrue(is_valid_email('citizen.rural@example.com'))
        self.assertFalse(is_valid_email('invalid-email'))
        self.assertFalse(is_valid_email('bad\nheader@example.com'))
        self.assertFalse(is_valid_email(''))

        bad_mobile = f"97{random.randint(10000000, 99999999)}"
        bad_resp = self.client.post('/register', data={
            'full_name': 'Bad Email User',
            'mobile': bad_mobile,
            'email': 'not-an-email',
            'password': 'password123',
            'confirm_password': 'password123',
            'district': 'Bengaluru Rural',
            'taluk': 'Devanahalli',
            'gram_panchayat': 'Vijayapura Gram Panchayat'
        }, follow_redirects=True)
        self.assertEqual(bad_resp.status_code, 200)
        self.assertIn(b'Please enter a valid email address', bad_resp.data)

        good_mobile = f"96{random.randint(10000000, 99999999)}"
        good_resp = self.client.post('/register', data={
            'full_name': 'Meena Kumari',
            'mobile': good_mobile,
            'email': 'meena.kumari@example.com',
            'password': 'password123',
            'confirm_password': 'password123',
            'district': 'Bengaluru Rural',
            'taluk': 'Devanahalli',
            'gram_panchayat': 'Vijayapura Gram Panchayat'
        }, follow_redirects=True)
        self.assertEqual(good_resp.status_code, 200)
        self.assertIn(b'Registration Successful!', good_resp.data)

        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT email FROM citizens WHERE mobile = ?", (good_mobile,))
        row = c.fetchone()
        conn.close()
        self.assertIsNotNone(row)
        self.assertEqual(row['email'], 'meena.kumari@example.com')

    def test_17_auto_acknowledgement_email_on_submission_success_and_error(self):
        """Test automatic acknowledgement email on submission and data preservation if SMTP fails"""
        import os
        import smtplib
        from unittest.mock import patch, MagicMock

        # Log in as seeded citizen CITIZEN-80124 (email: ramesh.patel@example.com)
        self.client.post('/login', data={
            'login_type': 'citizen',
            'username': 'CITIZEN-80124',
            'password': 'citizen123'
        })

        smtp_env = {
            'SMTP_HOST': 'smtp.example.com',
            'SMTP_PORT': '587',
            'SMTP_USER': 'noreply@example.com',
            'SMTP_PASSWORD': 'test-smtp-password',
            'SMTP_FROM': 'noreply@example.com',
            'SMTP_USE_TLS': 'true'
        }

        with patch.dict(os.environ, smtp_env, clear=False):
            with patch('app.smtplib.SMTP') as mock_smtp:
                mock_server = MagicMock()
                mock_smtp.return_value.__enter__.return_value = mock_server

                resp = self.client.post('/citizen/submit', data={
                    'category': 'Drinking Water & Borewell',
                    'title': 'Check Valve Replacement Required',
                    'description': 'Water pressure drops in evening supply line.',
                    'urgency': 'Normal',
                    'district': 'Bengaluru Rural',
                    'taluk': 'Devanahalli',
                    'gram_panchayat': 'Vijayapura Gram Panchayat'
                }, follow_redirects=True)

                self.assertEqual(resp.status_code, 200)
                self.assertIn(b'Grievance submitted successfully!', resp.data)
                self.assertIn(b'Email notification sent to ramesh.patel@example.com', resp.data)
                self.assertEqual(mock_server.starttls.call_count, 2)
                mock_server.login.assert_called_with('noreply@example.com', 'test-smtp-password')
                sent_msg = mock_server.send_message.call_args_list[0][0][0]
                self.assertEqual(sent_msg['To'], 'ramesh.patel@example.com')
                self.assertIn('Complaint Registered', sent_msg['Subject'])

            # Simulate SMTP failure — complaint must STILL be saved
            with patch('app.smtplib.SMTP', side_effect=smtplib.SMTPException('SMTP connection refused')):
                fail_resp = self.client.post('/citizen/submit', data={
                    'category': 'Electricity & Streetlights',
                    'title': 'Pole Fuse Blown Near Bus Stand',
                    'description': 'Streetlight pole fuse burnt out yesterday.',
                    'urgency': 'Urgent',
                    'district': 'Bengaluru Rural',
                    'taluk': 'Devanahalli',
                    'gram_panchayat': 'Vijayapura Gram Panchayat'
                }, follow_redirects=True)

                self.assertEqual(fail_resp.status_code, 200)
                self.assertIn(b'Grievance submitted successfully!', fail_resp.data)
                self.assertIn(b'Email delivery failed', fail_resp.data)

    def test_18_authority_dashboard_send_email_and_validation(self):
        """Test Send Email button, email display, manual email sending, and validation"""
        import os
        from unittest.mock import patch, MagicMock

        self.client.post('/authority/login', data={
            'username': 'authority',
            'password': 'authority123'
        })

        dash_resp = self.client.get('/authority/dashboard')
        self.assertEqual(dash_resp.status_code, 200)
        self.assertIn(b'Send Email', dash_resp.data)
        self.assertIn(b'ramesh.patel@example.com', dash_resp.data)

        smtp_env = {
            'SMTP_HOST': 'smtp.example.com',
            'SMTP_PORT': '587',
            'SMTP_USER': 'noreply@example.com',
            'SMTP_PASSWORD': 'test-smtp-password'
        }

        with patch.dict(os.environ, smtp_env, clear=False):
            with patch('app.smtplib.SMTP') as mock_smtp:
                mock_server = MagicMock()
                mock_smtp.return_value.__enter__.return_value = mock_server

                send_resp = self.client.post('/authority/complaint/GRV-2026-1001/send-email', data={
                    'subject': 'Site Inspection Scheduled',
                    'message': 'Our engineer will inspect the borewell tomorrow at 10 AM.',
                    'redirect_to': 'dashboard'
                }, follow_redirects=True)

                self.assertEqual(send_resp.status_code, 200)
                self.assertIn(b'Email notification sent to ramesh.patel@example.com', send_resp.data)
                sent_msg = mock_server.send_message.call_args[0][0]
                self.assertEqual(sent_msg['To'], 'ramesh.patel@example.com')
                self.assertEqual(sent_msg['Subject'], 'Site Inspection Scheduled')
                self.assertIn('tomorrow at 10 AM', sent_msg.get_content())

            # Missing subject/message validation
            empty_resp = self.client.post('/authority/complaint/GRV-2026-1001/send-email', data={
                'subject': '',
                'message': 'Missing subject',
                'redirect_to': 'dashboard'
            }, follow_redirects=True)
            self.assertIn(b'Email subject and message are required', empty_resp.data)

    def test_19_authority_status_update_and_resolution_emails(self):
        """Test status update email and resolution notification email when status changes"""
        import os
        import smtplib
        from unittest.mock import patch, MagicMock

        self.client.post('/authority/login', data={
            'username': 'authority',
            'password': 'authority123'
        })

        smtp_env = {
            'SMTP_HOST': 'smtp.example.com',
            'SMTP_PORT': '587',
            'SMTP_USER': 'noreply@example.com',
            'SMTP_PASSWORD': 'test-smtp-password'
        }

        with patch.dict(os.environ, smtp_env, clear=False):
            with patch('app.smtplib.SMTP') as mock_smtp:
                mock_server = MagicMock()
                mock_smtp.return_value.__enter__.return_value = mock_server

                # 1. Status update email (Under Review)
                upd_resp = self.client.post('/authority/complaint/GRV-2026-1004/update', data={
                    'status': 'Under Review',
                    'remarks': 'Sanitation supervisor verifying collection log.'
                }, follow_redirects=True)
                self.assertEqual(upd_resp.status_code, 200)
                self.assertIn(b'Email notification sent to sunita.sharma@example.com', upd_resp.data)
                msg1 = mock_server.send_message.call_args[0][0]
                self.assertEqual(msg1['To'], 'sunita.sharma@example.com')
                self.assertIn('Status Updated to Under Review', msg1['Subject'])

                # 2. Resolution notification email (Resolved)
                res_resp = self.client.post('/authority/complaint/GRV-2026-1004/update', data={
                    'status': 'Resolved',
                    'remarks': 'Solid waste tractor resumed regular schedule.'
                }, follow_redirects=True)
                self.assertEqual(res_resp.status_code, 200)
                self.assertIn(b'updated to Resolved successfully', res_resp.data)
                self.assertIn(b'Email notification sent to sunita.sharma@example.com', res_resp.data)
                msg2 = mock_server.send_message.call_args[0][0]
                self.assertEqual(msg2['To'], 'sunita.sharma@example.com')
                self.assertIn('Complaint Resolved', msg2['Subject'])
                self.assertIn('RESOLVED', msg2.get_content())

            # 3. SMTP failure must not prevent DB update
            with patch('app.smtplib.SMTP', side_effect=smtplib.SMTPException('Timeout')):
                fail_upd = self.client.post('/authority/complaint/GRV-2026-1004/update', data={
                    'status': 'In Progress',
                    'remarks': 'Follow-up monitoring active.'
                }, follow_redirects=True)
                self.assertIn(b'updated to In Progress successfully', fail_upd.data)
                self.assertIn(b'Email delivery failed', fail_upd.data)

        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT status FROM grievances WHERE complaint_id = ?", ('GRV-2026-1004',))
        row = c.fetchone()
        conn.close()
        self.assertEqual(row['status'], 'In Progress')

    def test_20_authority_email_rbac_and_missing_recipient_email(self):
        """Test citizens cannot call authority send-email and missing email is handled gracefully"""
        import random

        # Citizen blocked from sending authority emails
        self.client.post('/login', data={
            'login_type': 'citizen',
            'username': 'CITIZEN-80124',
            'password': 'citizen123'
        })
        rb_resp = self.client.post('/authority/complaint/GRV-2026-1001/send-email', data={
            'subject': 'Unauthorized',
            'message': 'Should be blocked'
        }, follow_redirects=True)
        self.assertIn(b'Authority Officer login required', rb_resp.data)

        # Register citizen without email (legacy flow) and submit grievance
        no_email_mobile = f"95{random.randint(10000000, 99999999)}"
        self.client.post('/register', data={
            'full_name': 'No Email Citizen',
            'mobile': no_email_mobile,
            'password': 'password123',
            'confirm_password': 'password123',
            'district': 'Bengaluru Rural',
            'taluk': 'Devanahalli',
            'gram_panchayat': 'Vijayapura Gram Panchayat'
        })
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT username FROM citizens WHERE mobile = ?", (no_email_mobile,))
        uname = c.fetchone()['username']
        conn.close()

        self.client.post('/login', data={
            'login_type': 'citizen',
            'username': uname,
            'password': 'password123'
        })
        self.client.post('/citizen/submit', data={
            'category': 'Roads & Drainage',
            'title': 'Culvert Cleaning Needed',
            'description': 'Culvert blocked near village pond.',
            'urgency': 'Normal',
            'district': 'Bengaluru Rural',
            'taluk': 'Devanahalli',
            'gram_panchayat': 'Vijayapura Gram Panchayat'
        })
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT complaint_id FROM grievances WHERE mobile = ? ORDER BY id DESC LIMIT 1", (no_email_mobile,))
        cid = c.fetchone()['complaint_id']
        conn.close()

        # Authority attempts to send email to citizen with no registered email
        self.client.post('/authority/login', data={
            'username': 'authority',
            'password': 'authority123'
        })
        no_mail_resp = self.client.post(f'/authority/complaint/{cid}/send-email', data={
            'subject': 'Test',
            'message': 'Hello'
        }, follow_redirects=True)
        self.assertIn(b'does not have a valid registered email address', no_mail_resp.data)

    def test_21_complete_email_tracking_and_acknowledgement_workflow(self):
        """Test workflow: submission -> authority email w/ link -> top-right icon -> ack -> dashboard update"""
        import os
        import re
        from unittest.mock import patch, MagicMock

        # 1. Citizen logs in and submits complaint under mocked SMTP
        self.client.post('/login', data={
            'login_type': 'citizen',
            'username': 'CITIZEN-80124',
            'password': 'citizen123'
        })

        smtp_env = {
            'SMTP_HOST': 'smtp.example.com',
            'SMTP_PORT': '587',
            'SMTP_USER': 'noreply@example.com',
            'SMTP_PASSWORD': 'test-smtp-password'
        }

        with patch.dict(os.environ, smtp_env, clear=False):
            with patch('app.smtplib.SMTP') as mock_smtp:
                mock_server = MagicMock()
                mock_smtp.return_value.__enter__.return_value = mock_server

                sub_resp = self.client.post('/citizen/submit', data={
                    'category': 'Drinking Water & Borewell',
                    'title': 'Solar Pump Controller Fault',
                    'description': 'Solar borewell controller tripped and requires reset.',
                    'urgency': 'Urgent',
                    'district': 'Bengaluru Rural',
                    'taluk': 'Devanahalli',
                    'gram_panchayat': 'Vijayapura Gram Panchayat'
                }, follow_redirects=True)
                self.assertEqual(sub_resp.status_code, 200)
                self.assertIn(b'Grievance submitted successfully!', sub_resp.data)

                # Two emails sent: citizen acknowledgement + authority notification
                self.assertEqual(mock_server.send_message.call_count, 2)
                auth_msg = mock_server.send_message.call_args_list[1][0][0]
                self.assertEqual(auth_msg['To'], 'authority@example.com')
                auth_body = auth_msg.get_content()
                self.assertIn('/authority/acknowledge/', auth_body)

        match = re.search(r'(/authority/acknowledge/[A-Za-z0-9_-]+)', auth_body)
        self.assertIsNotNone(match)
        ack_path = match.group(1)

        # 2. Citizen cannot acknowledge (RBAC redirects to authority login)
        citizen_ack = self.client.get(ack_path, follow_redirects=True)
        self.assertIn(b'Authority Officer login required', citizen_ack.data)

        # Logout citizen, verify unauthenticated access redirects to login with ?next= and completes flow
        self.client.get('/logout')
        unauth_ack = self.client.get(ack_path, follow_redirects=False)
        self.assertEqual(unauth_ack.status_code, 302)
        self.assertIn('/authority/login', unauth_ack.location)

        # 3. Authority logs in and sees top-right email icon + pending acknowledgement badge
        self.client.post('/authority/login', data={
            'username': 'authority',
            'password': 'authority123'
        })

        dash_resp = self.client.get('/authority/dashboard')
        self.assertEqual(dash_resp.status_code, 200)
        self.assertIn(b'id="authorityEmailTrackingBtn"', dash_resp.data)
        self.assertIn(b'id="pendingAckBadge"', dash_resp.data)

        # Citizen dashboard must NOT show authority email tracking icon
        self.client.post('/login', data={
            'login_type': 'citizen',
            'username': 'CITIZEN-80124',
            'password': 'citizen123'
        })
        cit_dash = self.client.get('/citizen/dashboard')
        self.assertNotIn(b'id="authorityEmailTrackingBtn"', cit_dash.data)

        # Log back in as Authority and inspect Email Tracking table
        self.client.post('/authority/login', data={
            'username': 'authority',
            'password': 'authority123'
        })
        track_resp = self.client.get('/authority/email-tracking')
        self.assertEqual(track_resp.status_code, 200)
        self.assertIn(b'Authority Email Tracking Log', track_resp.data)
        self.assertIn(b'authority@example.com', track_resp.data)
        self.assertIn(b'Pending Acknowledgement', track_resp.data)
        self.assertIn(b'Sent', track_resp.data)

        # 4. Open acknowledgement link and click Acknowledge Complaint
        ack_get = self.client.get(ack_path)
        self.assertEqual(ack_get.status_code, 200)
        self.assertIn(b'Solar Pump Controller Fault', ack_get.data)
        self.assertIn(b'Acknowledge Complaint', ack_get.data)

        ack_post = self.client.post(ack_path, follow_redirects=True)
        self.assertEqual(ack_post.status_code, 200)
        self.assertIn(b'acknowledged successfully', ack_post.data)
        self.assertIn(b'Already Acknowledged:', ack_post.data)
        self.assertNotIn(b'Acknowledge Complaint</button>', ack_post.data)

        # 5. Repeated acknowledgement attempt is blocked
        repeat_post = self.client.post(ack_path, follow_redirects=True)
        self.assertIn(b'already been acknowledged', repeat_post.data)

        # 6. Verify Email Tracking table now reflects Acknowledged status and timestamp
        track_after = self.client.get('/authority/email-tracking?status=Acknowledged')
        self.assertEqual(track_after.status_code, 200)
        self.assertIn(b'Acknowledged', track_after.data)
        self.assertIn(b'New Citizen Complaint', track_after.data)
        self.assertIn(b'authority@example.com', track_after.data)

    def test_22_failed_authority_email_recorded_without_marking_sent_or_losing_complaint(self):
        """Test failed SMTP records email_status=Failed and never marks Sent while preserving complaint"""
        import os
        import smtplib
        from unittest.mock import patch

        self.client.post('/login', data={
            'login_type': 'citizen',
            'username': 'CITIZEN-80125',
            'password': 'citizen123'
        })

        smtp_env = {
            'SMTP_HOST': 'smtp.example.com',
            'SMTP_PORT': '587',
            'SMTP_USER': 'noreply@example.com',
            'SMTP_PASSWORD': 'test-smtp-password'
        }

        with patch.dict(os.environ, smtp_env, clear=False):
            with patch('app.smtplib.SMTP', side_effect=smtplib.SMTPException('SMTP unavailable')):
                resp = self.client.post('/citizen/submit', data={
                    'category': 'Roads & Drainage',
                    'title': 'Drain Slab Broken Near Dairy',
                    'description': 'Concrete slab collapsed near village dairy.',
                    'urgency': 'Urgent',
                    'district': 'Mysuru',
                    'taluk': 'Nanjangud',
                    'gram_panchayat': 'Hullahalli Gram Panchayat'
                }, follow_redirects=True)
                self.assertEqual(resp.status_code, 200)
                self.assertIn(b'Grievance submitted successfully!', resp.data)

        conn = get_db_connection()
        c = conn.cursor()
        c.execute('''
            SELECT et.id, et.email_status, et.ack_status, et.ack_token, et.error_message, g.complaint_id
            FROM email_tracking et
            JOIN grievances g ON et.grievance_id = g.id
            WHERE g.title = ?
            ORDER BY et.id DESC LIMIT 1
        ''', ('Drain Slab Broken Near Dairy',))
        row = c.fetchone()
        conn.close()

        self.assertIsNotNone(row)
        self.assertEqual(row['email_status'], 'Failed')
        self.assertEqual(row['ack_status'], 'Pending Acknowledgement')
        self.assertIn('SMTP unavailable', row['error_message'])

        # Failed email must NOT be acknowledgeable
        self.client.post('/authority/login', data={
            'username': 'authority',
            'password': 'authority123'
        })
        ack_fail_get = self.client.get(f"/authority/acknowledge/{row['ack_token']}")
        self.assertIn(b'Email Delivery Failed:', ack_fail_get.data)
        ack_fail_post = self.client.post(f"/authority/acknowledge/{row['ack_token']}", follow_redirects=True)
        self.assertIn(b'Cannot acknowledge: this notification email failed to send', ack_fail_post.data)

        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT email_status, ack_status FROM email_tracking WHERE id = ?", (row['id'],))
        after_row = c.fetchone()
        conn.close()
        self.assertEqual(after_row['email_status'], 'Failed')
        self.assertEqual(after_row['ack_status'], 'Pending Acknowledgement')

    def test_23_smtp_config_errors_ssl_resend_and_cross_authority_block(self):
        """Test missing SMTP env warning, SSL on port 465, resending failed email, and cross-authority RBAC"""
        import os
        from unittest.mock import patch, MagicMock
        from werkzeug.security import generate_password_hash

        # 1. Missing SMTP env variables show clear banner on /authority/email-tracking
        clean_env = {k: v for k, v in os.environ.items() if not k.startswith(('SMTP_', 'MAIL_'))}
        with patch.dict(os.environ, clean_env, clear=True):
            self.client.post('/authority/login', data={
                'username': 'authority',
                'password': 'authority123'
            })
            track_resp = self.client.get('/authority/email-tracking')
            self.assertEqual(track_resp.status_code, 200)
            self.assertIn(b'SMTP Not Configured:', track_resp.data)
            self.assertIn(b'SMTP_HOST, SMTP_USER, SMTP_PASSWORD', track_resp.data)

        # Find a failed tracking row from test_22
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT id, ack_token FROM email_tracking WHERE email_status = 'Failed' ORDER BY id DESC LIMIT 1")
        failed_row = c.fetchone()
        conn.close()
        self.assertIsNotNone(failed_row)

        # 2. Resend failed email using port 465 (auto-SSL)
        ssl_env = {
            'SMTP_HOST': 'smtp.example.com',
            'SMTP_PORT': '465',
            'SMTP_USER': 'noreply@example.com',
            'SMTP_PASSWORD': 'test-smtp-password'
        }
        with patch.dict(os.environ, ssl_env, clear=False):
            with patch('app.smtplib.SMTP_SSL') as mock_ssl:
                mock_server = MagicMock()
                mock_ssl.return_value.__enter__.return_value = mock_server

                resend_resp = self.client.post(f"/authority/email-tracking/{failed_row['id']}/resend", follow_redirects=True)
                self.assertEqual(resend_resp.status_code, 200)
                self.assertIn(b'Email notification sent to authority@example.com', resend_resp.data)
                mock_ssl.assert_called_once()
                mock_server.send_message.assert_called_once()

        # Verify updated in place (no duplicate record)
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT email_status, error_message FROM email_tracking WHERE id = ?", (failed_row['id'],))
        updated_row = c.fetchone()
        conn.close()
        self.assertEqual(updated_row['email_status'], 'Sent')
        self.assertEqual(updated_row['error_message'], '')

        # 3. Second authority cannot acknowledge another authority's token
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT id FROM authorities WHERE username = ?", ('authority_other',))
        if not c.fetchone():
            c.execute('''
                INSERT INTO authorities (username, password_hash, full_name, designation, district, email)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', ('authority_other', generate_password_hash('other123'), 'Other Officer', 'Taluk Officer', 'Udupi', 'other@example.com'))
            conn.commit()
        conn.close()

        try:
            self.client.post('/authority/login', data={
                'username': 'authority_other',
                'password': 'other123'
            })
            unauth_other = self.client.post(f"/authority/acknowledge/{failed_row['ack_token']}", follow_redirects=True)
            self.assertIn(b'belongs to another authority officer', unauth_other.data)
        finally:
            conn = get_db_connection()
            conn.execute("DELETE FROM authorities WHERE username = ?", ('authority_other',))
            conn.commit()
            conn.close()

    def test_24_optional_photo_upload_form_and_submission_without_photo(self):
        """Test form has optional photo field and complaints submit cleanly without photo"""
        self.client.post('/login', data={
            'login_type': 'citizen',
            'username': 'CITIZEN-80124',
            'password': 'citizen123'
        })

        dash_resp = self.client.get('/citizen/dashboard')
        self.assertEqual(dash_resp.status_code, 200)
        self.assertIn(b'enctype="multipart/form-data"', dash_resp.data)
        self.assertIn(b'Upload Complaint Photo (Optional)', dash_resp.data)
        self.assertIn(b'name="complaint_photo"', dash_resp.data)

        # Submit without photo
        sub_resp = self.client.post('/citizen/submit', data={
            'category': 'Roads & Drainage',
            'title': 'Road Shoulder Eroded Near School',
            'description': 'Rainwater washed away the road edge near the school gate.',
            'urgency': 'Normal',
            'district': 'Bengaluru Rural',
            'taluk': 'Devanahalli',
            'gram_panchayat': 'Vijayapura Gram Panchayat'
        }, content_type='multipart/form-data', follow_redirects=True)
        self.assertEqual(sub_resp.status_code, 200)
        self.assertIn(b'Grievance submitted successfully!', sub_resp.data)

        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT complaint_id, photo_path FROM grievances WHERE title = ? ORDER BY id DESC LIMIT 1", ('Road Shoulder Eroded Near School',))
        row = c.fetchone()
        conn.close()
        self.assertIsNotNone(row)
        self.assertEqual(row['photo_path'], '')
        cid = row['complaint_id']

        # Authority complaint detail shows "No photo attached"
        self.client.post('/authority/login', data={'username': 'authority', 'password': 'authority123'})
        auth_detail = self.client.get(f'/authority/complaint/{cid}')
        self.assertEqual(auth_detail.status_code, 200)
        self.assertIn(b'No photo attached', auth_detail.data)

        # Admin dashboard has detail modal with "No photo attached"
        self.client.post('/login', data={'login_type': 'admin', 'username': 'admin', 'password': 'admin123'})
        admin_dash = self.client.get('/admin/dashboard')
        self.assertEqual(admin_dash.status_code, 200)
        self.assertIn(b'No photo attached', admin_dash.data)

    def test_25_valid_photo_upload_validation_storage_and_display(self):
        """Test JPG/PNG upload validation, secure storage, DB link, RBAC serving, and dashboard display"""
        import io
        import os

        self.client.post('/login', data={
            'login_type': 'citizen',
            'username': 'CITIZEN-80124',
            'password': 'citizen123'
        })

        # 1. Reject unsupported extension (.txt)
        bad_ext = self.client.post('/citizen/submit', data={
            'category': 'Drinking Water & Borewell',
            'title': 'Invalid File Test',
            'description': 'Testing invalid extension rejection.',
            'urgency': 'Normal',
            'district': 'Bengaluru Rural',
            'taluk': 'Devanahalli',
            'gram_panchayat': 'Vijayapura Gram Panchayat',
            'complaint_photo': (io.BytesIO(b'not an image'), 'notes.txt')
        }, content_type='multipart/form-data', follow_redirects=True)
        self.assertEqual(bad_ext.status_code, 200)
        self.assertIn(b'Unsupported photo format', bad_ext.data)

        # 2. Reject spoofed .png with invalid magic bytes
        spoofed = self.client.post('/citizen/submit', data={
            'category': 'Drinking Water & Borewell',
            'title': 'Spoofed PNG Test',
            'description': 'Testing magic bytes validation.',
            'urgency': 'Normal',
            'district': 'Bengaluru Rural',
            'taluk': 'Devanahalli',
            'gram_panchayat': 'Vijayapura Gram Panchayat',
            'complaint_photo': (io.BytesIO(b'<html>evil</html>'), 'fake.png')
        }, content_type='multipart/form-data', follow_redirects=True)
        self.assertEqual(spoofed.status_code, 200)
        self.assertIn(b'Invalid image content', spoofed.data)

        # 3. Upload valid PNG with unsafe filename (path traversal stripped)
        valid_png = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde'
        saved_abs = None
        try:
            ok_resp = self.client.post('/citizen/submit', data={
                'category': 'Drinking Water & Borewell',
                'title': 'Leakage Photo Attached',
                'description': 'Main pipe leaking near bus shelter.',
                'urgency': 'Urgent',
                'district': 'Bengaluru Rural',
                'taluk': 'Devanahalli',
                'gram_panchayat': 'Vijayapura Gram Panchayat',
                'complaint_photo': (io.BytesIO(valid_png), '../../pipe leak.PNG')
            }, content_type='multipart/form-data', follow_redirects=True)
            self.assertEqual(ok_resp.status_code, 200)
            self.assertIn(b'Grievance submitted successfully!', ok_resp.data)

            conn = get_db_connection()
            c = conn.cursor()
            c.execute("SELECT complaint_id, photo_path FROM grievances WHERE title = ? ORDER BY id DESC LIMIT 1", ('Leakage Photo Attached',))
            row = c.fetchone()
            conn.close()
            self.assertIsNotNone(row)
            photo_path = row['photo_path']
            cid = row['complaint_id']
            self.assertTrue(photo_path.startswith('uploads/'))
            self.assertIn(cid, photo_path)
            self.assertNotIn('..', photo_path)

            saved_abs = os.path.join(os.path.dirname(__file__), photo_path)
            self.assertTrue(os.path.exists(saved_abs))

            photo_url = '/' + photo_path

            # Unauthenticated blocked
            self.client.get('/logout')
            self.assertEqual(self.client.get(photo_url).status_code, 403)

            # Another citizen blocked
            self.client.post('/login', data={'login_type': 'citizen', 'username': 'CITIZEN-80125', 'password': 'citizen123'})
            self.assertEqual(self.client.get(photo_url).status_code, 403)

            # Authority can view detail & photo
            self.client.post('/authority/login', data={'username': 'authority', 'password': 'authority123'})
            auth_detail = self.client.get(f'/authority/complaint/{cid}')
            self.assertEqual(auth_detail.status_code, 200)
            self.assertIn(photo_url.encode(), auth_detail.data)
            photo_fetch_auth = self.client.get(photo_url)
            self.assertEqual(photo_fetch_auth.status_code, 200)
            self.assertTrue(photo_fetch_auth.data.startswith(b'\x89PNG'))
            photo_fetch_auth.close()

            # Admin can view dashboard photo attribute & photo
            self.client.post('/login', data={'login_type': 'admin', 'username': 'admin', 'password': 'admin123'})
            admin_dash = self.client.get('/admin/dashboard')
            self.assertEqual(admin_dash.status_code, 200)
            self.assertIn(photo_url.encode(), admin_dash.data)
            photo_fetch_admin = self.client.get(photo_url)
            self.assertEqual(photo_fetch_admin.status_code, 200)
            photo_fetch_admin.close()
        finally:
            if saved_abs and os.path.exists(saved_abs):
                os.remove(saved_abs)

    def test_26_pwa_manifest_icons_service_worker_and_html_meta(self):
        """Test PWA manifest, 192/512 PNG icons, root service worker, and base.html PWA tags"""
        import struct

        # 1. Verify HTML head & service worker registration in base.html
        home_resp = self.client.get('/')
        self.assertEqual(home_resp.status_code, 200)
        self.assertIn(b'<link rel="manifest" href="/static/manifest.json">', home_resp.data)
        self.assertIn(b'<meta name="theme-color" content="#123b6d">', home_resp.data)
        self.assertIn(b'navigator.serviceWorker.getRegistration("/")', home_resp.data)
        self.assertIn(b'navigator.serviceWorker.register("/service-worker.js"', home_resp.data)

        # 2. Verify manifest.json
        manifest_resp = self.client.get('/static/manifest.json')
        self.assertEqual(manifest_resp.status_code, 200)
        manifest = manifest_resp.get_json()
        self.assertEqual(manifest['name'], 'Rural Grievance Management System')
        self.assertEqual(manifest['short_name'], 'Rural Grievance')
        self.assertEqual(manifest['start_url'], '/')
        self.assertEqual(manifest['display'], 'standalone')
        self.assertEqual(manifest['theme_color'], '#123b6d')
        self.assertEqual(manifest['background_color'], '#ffffff')
        self.assertEqual(manifest['orientation'], 'portrait')
        icon_map = {icon['sizes']: icon['src'] for icon in manifest['icons']}
        self.assertEqual(icon_map.get('192x192'), '/static/icons/icon-192.png')
        self.assertEqual(icon_map.get('512x512'), '/static/icons/icon-512.png')
        manifest_resp.close()

        # 3. Verify PNG icons exist, load over HTTP, and have exact PNG IHDR dimensions
        for expected_size, url in [(192, '/static/icons/icon-192.png'), (512, '/static/icons/icon-512.png')]:
            icon_resp = self.client.get(url)
            self.assertEqual(icon_resp.status_code, 200)
            self.assertEqual(icon_resp.mimetype, 'image/png')
            data = icon_resp.data
            icon_resp.close()
            self.assertTrue(data.startswith(b'\x89PNG\r\n\x1a\n'))
            width, height = struct.unpack('>II', data[16:24])
            self.assertEqual((width, height), (expected_size, expected_size))

        # 4. Verify root service-worker.js route & safe static-only caching rules
        sw_resp = self.client.get('/service-worker.js')
        self.assertEqual(sw_resp.status_code, 200)
        self.assertIn('javascript', sw_resp.mimetype)
        self.assertEqual(sw_resp.headers.get('Cache-Control'), 'no-cache')
        self.assertEqual(sw_resp.headers.get('Service-Worker-Allowed'), '/')
        sw_text = sw_resp.data.decode('utf-8')
        sw_resp.close()
        self.assertIn('CACHE_NAME', sw_text)
        self.assertIn('event.request.method !== "GET"', sw_text)
        self.assertIn('event.request.mode === "navigate"', sw_text)
        self.assertIn('!requestUrl.pathname.startsWith("/static/")', sw_text)

if __name__ == '__main__':
    unittest.main()
