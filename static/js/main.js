/**
 * Rural Management System - Main Interactive JavaScript
 */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Mobile Sidebar Toggle for small screens
    const sidebar = document.querySelector('.app-sidebar');
    const toggleBtn = document.querySelector('.mobile-menu-toggle');

    if (toggleBtn && sidebar) {
        toggleBtn.addEventListener('click', function () {
            sidebar.classList.toggle('sidebar-open');
        });

        // Close sidebar if clicked outside on mobile
        document.addEventListener('click', function (e) {
            if (window.innerWidth <= 992) {
                if (!sidebar.contains(e.target) && !toggleBtn.contains(e.target) && sidebar.classList.contains('sidebar-open')) {
                    sidebar.classList.remove('sidebar-open');
                }
            }
        });
    }

    // 2. Official Karnataka Local Government Directory (LGD) Hierarchy Handler
    let karnatakaLGD = null;

    function setupDependentLocationDropdowns(districtEl, talukEl, gpEl, defaultDist, defaultTaluk, defaultGP) {
        if (!districtEl || !talukEl || !gpEl || !karnatakaLGD) return;

        // Reset and populate all Karnataka Districts
        districtEl.innerHTML = '<option value="">-- Select District --</option>';
        talukEl.innerHTML = '<option value="">-- Select Taluk --</option>';
        talukEl.disabled = true;
        gpEl.innerHTML = '<option value="">-- Select Gram Panchayat --</option>';
        gpEl.disabled = true;

        const districts = Object.keys(karnatakaLGD).sort();
        districts.forEach(dist => {
            const opt = document.createElement('option');
            opt.value = dist;
            opt.textContent = dist;
            districtEl.appendChild(opt);
        });

        function populateTaluks(distVal, selectedTalukVal) {
            talukEl.innerHTML = '<option value="">-- Select Taluk --</option>';
            gpEl.innerHTML = '<option value="">-- Select Gram Panchayat --</option>';
            gpEl.disabled = true;

            if (distVal && karnatakaLGD[distVal]) {
                talukEl.disabled = false;
                const taluks = Object.keys(karnatakaLGD[distVal]).sort();
                taluks.forEach(taluk => {
                    const opt = document.createElement('option');
                    opt.value = taluk;
                    opt.textContent = taluk;
                    talukEl.appendChild(opt);
                });

                if (selectedTalukVal && karnatakaLGD[distVal][selectedTalukVal]) {
                    talukEl.value = selectedTalukVal;
                    populateGPs(distVal, selectedTalukVal, defaultGP);
                }
            } else {
                talukEl.disabled = true;
            }
        }

        function populateGPs(distVal, talukVal, selectedGPVal) {
            gpEl.innerHTML = '<option value="">-- Select Gram Panchayat --</option>';

            if (distVal && talukVal && karnatakaLGD[distVal] && karnatakaLGD[distVal][talukVal]) {
                gpEl.disabled = false;
                const gps = karnatakaLGD[distVal][talukVal];
                gps.forEach(gp => {
                    const opt = document.createElement('option');
                    opt.value = gp;
                    opt.textContent = gp;
                    gpEl.appendChild(opt);
                });

                if (selectedGPVal && gps.includes(selectedGPVal)) {
                    gpEl.value = selectedGPVal;
                }
            } else {
                gpEl.disabled = true;
            }
        }

        // Event listener: Reset Taluk and Gram Panchayat when District changes
        districtEl.addEventListener('change', function () {
            populateTaluks(this.value, null);
        });

        // Event listener: Reset Gram Panchayat when Taluk changes
        talukEl.addEventListener('change', function () {
            populateGPs(districtEl.value, this.value, null);
        });

        // Initialize with default values if provided
        if (defaultDist && karnatakaLGD[defaultDist]) {
            districtEl.value = defaultDist;
            populateTaluks(defaultDist, defaultTaluk);
        }
    }

    // Load official Karnataka LGD dataset
    fetch('/static/data/karnataka_lgd.json')
        .then(response => {
            if (!response.ok) {
                return fetch('/api/locations').then(r => r.json());
            }
            return response.json();
        })
        .then(data => {
            karnatakaLGD = data;

            // 1. Setup Registration Form Dropdowns
            const regDist = document.getElementById('districtSelect');
            const regTaluk = document.getElementById('talukSelect');
            const regGP = document.getElementById('gpSelect');
            if (regDist && regTaluk && regGP) {
                setupDependentLocationDropdowns(regDist, regTaluk, regGP);
            }

            // 2. Setup Grievance Submission Form Dropdowns (on citizen dashboard)
            const grvDist = document.getElementById('grievanceDistrictSelect');
            const grvTaluk = document.getElementById('grievanceTalukSelect');
            const grvGP = document.getElementById('grievanceGpSelect');
            if (grvDist && grvTaluk && grvGP) {
                const defDist = grvDist.getAttribute('data-default') || '';
                const defTaluk = grvTaluk.getAttribute('data-default') || '';
                const defGP = grvGP.getAttribute('data-default') || '';
                setupDependentLocationDropdowns(grvDist, grvTaluk, grvGP, defDist, defTaluk, defGP);
            }
        })
        .catch(err => {
            console.error('Failed to load official Karnataka LGD data:', err);
        });

    // 3. Mobile Verification & OTP Simulation Logic for Registration
    let generatedOtp = null;
    const sendOtpBtn = document.getElementById('sendOtpBtn');
    const verifyOtpBtn = document.getElementById('verifyOtpBtn');
    const mobileInput = document.getElementById('regMobile');
    const otpInput = document.getElementById('regOtp');
    const otpBox = document.getElementById('otpInputGroup');
    const otpNotice = document.getElementById('otpNotice');
    const step2Fields = document.getElementById('registrationStep2');
    const registerSubmitBtn = document.getElementById('registerSubmitBtn');

    if (sendOtpBtn && mobileInput) {
        sendOtpBtn.addEventListener('click', function () {
            const mobile = mobileInput.value.trim();
            if (!/^[6-9]\d{9}$/.test(mobile)) {
                alert('Please enter a valid 10-digit mobile number starting with 6, 7, 8, or 9.');
                mobileInput.focus();
                return;
            }

            // Generate a simulated 6-digit OTP
            generatedOtp = Math.floor(100000 + Math.random() * 900000).toString();
            
            // Show OTP group
            if (otpBox) otpBox.style.display = 'block';
            if (otpNotice) {
                otpNotice.style.display = 'block';
                otpNotice.innerHTML = `
                    <div style="background: #FEF3C7; color: #92400E; padding: 10px 14px; border-radius: 8px; font-size: 0.88rem; border: 1px solid #FCD34D;">
                        <i class="fas fa-key"></i> <strong>Demo Verification Code:</strong> 
                        Your OTP is <strong style="font-size: 1.1rem; letter-spacing: 2px; color: #B45309;">${generatedOtp}</strong>
                        <div style="font-size: 0.75rem; margin-top: 3px;">(Simulated for college mini-project demonstration. Enter this code below.)</div>
                    </div>
                `;
            }
            sendOtpBtn.textContent = 'Resend OTP';
        });
    }

    if (verifyOtpBtn && otpInput) {
        verifyOtpBtn.addEventListener('click', function () {
            const enteredOtp = otpInput.value.trim();
            if (!generatedOtp) {
                alert('Please click "Send OTP" first.');
                return;
            }
            if (enteredOtp !== generatedOtp) {
                alert('Incorrect OTP. Please enter the 6-digit code shown in the yellow box.');
                return;
            }

            // OTP Verified Successfully!
            alert('Mobile Number Verified Successfully!');
            mobileInput.readOnly = true;
            otpInput.readOnly = true;
            sendOtpBtn.disabled = true;
            verifyOtpBtn.disabled = true;
            verifyOtpBtn.innerHTML = '<i class="fas fa-check-circle"></i> Verified';
            verifyOtpBtn.className = 'btn btn-success';

            // Unlock Step 2 of registration
            if (step2Fields) {
                step2Fields.style.display = 'block';
                step2Fields.scrollIntoView({ behavior: 'smooth' });
            }
            if (registerSubmitBtn) {
                registerSubmitBtn.disabled = false;
            }
        });
    }

    // 4. Modal Helpers for Status Update (Admin)
    window.openStatusModal = function (complaintId, currentStatus, currentRemarks) {
        const modal = document.getElementById('statusModal');
        const modalIdInput = document.getElementById('modalComplaintId');
        const modalIdDisplay = document.getElementById('modalDisplayId');
        const modalStatusSelect = document.getElementById('modalStatusSelect');
        const modalRemarksInput = document.getElementById('modalRemarksInput');

        if (modal && modalIdInput) {
            modalIdInput.value = complaintId;
            if (modalIdDisplay) modalIdDisplay.textContent = complaintId;
            if (modalStatusSelect) modalStatusSelect.value = currentStatus;
            if (modalRemarksInput) modalRemarksInput.value = currentRemarks || '';

            modal.classList.add('show');
        }
    };

    window.closeStatusModal = function () {
        const modal = document.getElementById('statusModal');
        if (modal) {
            modal.classList.remove('show');
        }
    };

    // Close modal on Escape key
    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') {
            window.closeStatusModal();
        }
    });

    // 5. Table Quick Filter in Admin Dashboard
    const searchInput = document.getElementById('adminTableSearch');
    const statusFilter = document.getElementById('adminStatusFilter');
    const categoryFilter = document.getElementById('adminCategoryFilter');
    const tableBody = document.getElementById('grievanceTableBody');

    if (searchInput && tableBody) {
        function filterTable() {
            const query = searchInput.value.toLowerCase();
            const statusVal = statusFilter ? statusFilter.value.toLowerCase() : '';
            const catVal = categoryFilter ? categoryFilter.value.toLowerCase() : '';
            const rows = tableBody.getElementsByTagName('tr');

            for (let row of rows) {
                const text = row.textContent.toLowerCase();
                const statusCell = row.getAttribute('data-status') ? row.getAttribute('data-status').toLowerCase() : '';
                const catCell = row.getAttribute('data-category') ? row.getAttribute('data-category').toLowerCase() : '';

                const matchesQuery = !query || text.includes(query);
                const matchesStatus = !statusVal || statusCell === statusVal;
                const matchesCat = !catVal || catCell === catVal;

                if (matchesQuery && matchesStatus && matchesCat) {
                    row.style.display = '';
                } else {
                    row.style.display = 'none';
                }
            }
        }

        searchInput.addEventListener('input', filterTable);
        if (statusFilter) statusFilter.addEventListener('change', filterTable);
        if (categoryFilter) categoryFilter.addEventListener('change', filterTable);
    }
});
