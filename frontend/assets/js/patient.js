/**
 * AI Smart Healthcare System - Patient Module JavaScript
 * Handles Dashboard, AI Symptom Checker, Appointment Booking, Queue Ticker, and Appointment Management.
 */

let currentUser = null;

document.addEventListener('DOMContentLoaded', async () => {
    // Auth Check
    currentUser = await API.checkSession('patient');
    if (!currentUser) return;

    // Update Header / Sidebar Info
    updateUserHeader();

    // Page-specific initialization based on active DOM elements
    if (document.getElementById('patient-dashboard-view')) {
        initPatientDashboard();
    }
    if (document.getElementById('symptom-checker-view')) {
        initSymptomChecker();
    }
    if (document.getElementById('book-appointment-view')) {
        initBookAppointment();
    }
    if (document.getElementById('my-appointments-view')) {
        initMyAppointments();
    }
});

function updateUserHeader() {
    const nameEls = document.querySelectorAll('.user-name');
    const roleEls = document.querySelectorAll('.user-role');
    const avatarEls = document.querySelectorAll('.user-avatar');

    nameEls.forEach(el => el.textContent = currentUser.name);
    roleEls.forEach(el => el.textContent = currentUser.role);
    avatarEls.forEach(el => {
        el.textContent = currentUser.name.charAt(0).toUpperCase();
    });
}

// --------------------------------------------------------------------------
// 1. PATIENT DASHBOARD
// --------------------------------------------------------------------------
async function initPatientDashboard() {
    try {
        // Fetch stats & upcoming appointments
        const stats = await API.request('/api/patient/dashboard-stats');
        
        document.getElementById('stat-total-appts').textContent = stats.total || 0;
        document.getElementById('stat-upcoming-appts').textContent = stats.upcoming || 0;
        document.getElementById('stat-completed-appts').textContent = stats.completed || 0;
        document.getElementById('stat-queue-pos').textContent = stats.unread_notifications || 0;

        // Load Queue Ticker
        loadLiveQueueStatus();

        // Load Recent Appointments Widget
        loadRecentAppointmentsWidget();

        // Load AI Health Reminders
        loadAIHealthReminders();
    } catch (err) {
        showToast('Failed to load dashboard data: ' + err.message, 'error');
    }
}

async function loadLiveQueueStatus() {
    const tickerContainer = document.getElementById('queue-ticker-card');
    if (!tickerContainer) return;

    try {
        // First find an active appointment for this patient
        const appts = await API.request('/api/patient/appointments');
        const active = appts.find(a => ['Booked', 'Confirmed'].includes(a.status) && a.token_number);

        if (!active) {
            tickerContainer.innerHTML = `
                <div style="display: flex; align-items: center; gap: 14px; color: var(--slate-500);">
                    <i class="fa-solid fa-circle-check" style="font-size: 24px; color: var(--success-text);"></i>
                    <div>
                        <strong style="color: var(--slate-800);">No active clinic queue right now</strong>
                        <p style="font-size: 0.85rem;">You are all clear! Book an appointment anytime.</p>
                    </div>
                </div>
            `;
            return;
        }

        const queue = await API.request(`/api/queue/status/${active.id}`);
        tickerContainer.innerHTML = `
            <div style="display: flex; align-items: center; justify-content: space-between;">
                <div>
                    <span class="badge badge-warning" style="font-size: 0.8rem;">LIVE QUEUE ACTIVE</span>
                    <h3 style="font-size: 1.25rem; font-weight: 800; margin-top: 6px; color: var(--slate-900);">
                        Token #${queue.token_number} &bull; Position: <span style="color: var(--primary-600);">${queue.queue_position}</span> in line
                    </h3>
                    <p style="font-size: 0.85rem; color: var(--slate-500); margin-top: 4px;">
                        Doctor: ${formatDocName(queue.doctor_name || 'Assigned')} | Est. Wait: <strong>~${queue.estimated_minutes} mins</strong>
                    </p>
                </div>
                <button class="btn btn-outline btn-sm" onclick="location.href='/pages/patient/appointments.html'">
                    View Details
                </button>
            </div>
        `;
    } catch (err) {
        tickerContainer.innerHTML = `<p style="color: var(--slate-400); font-size: 0.85rem;">Queue details unavailable</p>`;
    }
}

async function loadRecentAppointmentsWidget() {
    const listBody = document.getElementById('recent-appts-tbody');
    if (!listBody) return;

    try {
        const appts = await API.request('/api/patient/appointments');
        const recent = appts.slice(0, 5);

        if (recent.length === 0) {
            listBody.innerHTML = `<tr><td colspan="5" style="text-align: center; color: var(--slate-400); padding: 24px;">No appointments found.</td></tr>`;
            return;
        }

        listBody.innerHTML = recent.map(a => `
            <tr>
                <td>
                    <strong style="color: var(--slate-900);">${formatDocName(a.doctor_name)}</strong>
                    <div style="font-size: 0.75rem; color: var(--slate-500);">${a.department || ''}</div>
                </td>
                <td>${formatDate(a.appointment_date)}</td>
                <td>${formatTime(a.slot_time || a.time_slot)}</td>
                <td>
                    <span class="badge badge-${getStatusBadgeClass(a.status)}">${a.status}</span>
                </td>
                <td>
                    <button class="btn btn-secondary btn-sm" onclick="openDoctorDetailModal(${a.doctor_id})">
                        Doctor Profile
                    </button>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        listBody.innerHTML = `<tr><td colspan="5" style="color: var(--danger-text); padding: 16px;">Failed to load appointments</td></tr>`;
    }
}

async function loadAIHealthReminders() {
    const remindersContainer = document.getElementById('ai-reminders-list');
    if (!remindersContainer) return;

    try {
        const notifs = await API.request('/api/ai/notifications');
        if (!notifs || notifs.length === 0) {
            remindersContainer.innerHTML = `
                <div style="padding: 16px; text-align: center; color: var(--slate-500); font-size: 0.875rem;">
                    No pending AI health notifications.
                </div>
            `;
            return;
        }

        remindersContainer.innerHTML = notifs.slice(0, 4).map(n => `
            <div style="display: flex; gap: 12px; padding: 12px; border-bottom: 1px solid var(--slate-100);">
                <div style="width: 32px; height: 32px; border-radius: 50%; background: var(--primary-50); color: var(--primary-600); display: flex; align-items: center; justify-content: center; flex-shrink: 0;">
                    <i class="fa-solid fa-bell"></i>
                </div>
                <div>
                    <h5 style="font-weight: 700; font-size: 0.875rem; color: var(--slate-900);">${n.title}</h5>
                    <p style="font-size: 0.8rem; color: var(--slate-600); margin-top: 2px;">${n.message}</p>
                </div>
            </div>
        `).join('');
    } catch (err) {
        console.error(err);
    }
}

// Helper for status badges
function getStatusBadgeClass(status) {
    switch ((status || '').toLowerCase()) {
        case 'confirmed': case 'completed': case 'approved': return 'success';
        case 'pending': case 'scheduled': return 'warning';
        case 'cancelled': case 'rejected': return 'danger';
        default: return 'info';
    }
}

// --------------------------------------------------------------------------
// 2. AI SYMPTOM CHECKER WIZARD
// --------------------------------------------------------------------------
function initSymptomChecker() {
    const form = document.getElementById('symptom-form');
    const resultCard = document.getElementById('symptom-result-card');

    if (!form) return;

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const symptoms = document.getElementById('sym-description').value.trim();
        const duration = document.getElementById('sym-duration').value;
        const severity = document.getElementById('sym-severity').value;
        const medicalHistory = document.getElementById('sym-history').value.trim();

        if (!symptoms) {
            showToast('Please describe your symptoms in detail', 'warning');
            return;
        }

        const submitBtn = form.querySelector('button[type="submit"]');

        try {
            submitBtn.disabled = true;
            submitBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Analyzing Symptoms with AI...`;

            const res = await API.request('/api/ai/symptom-check', {
                method: 'POST',
                body: JSON.stringify({
                    symptoms,
                    duration_days: parseInt(duration || 1, 10),
                    severity_scale: parseInt(severity || 5, 10),
                    medical_history: medicalHistory
                })
            });

            // Display Results
            displaySymptomResults(res);
            if (resultCard) {
                resultCard.style.display = 'block';
                resultCard.scrollIntoView({ behavior: 'smooth' });
            }
            showToast('AI Triage Analysis Complete', 'success');
        } catch (err) {
            showToast('Symptom check failed: ' + err.message, 'error');
        } finally {
            submitBtn.disabled = false;
            submitBtn.innerHTML = `<i class="fa-solid fa-wand-magic-sparkles"></i> Analyze Symptoms Now`;
        }
    });
}

function displaySymptomResults(data) {
    const triageBadge = document.getElementById('res-triage-badge');
    const conditionEl = document.getElementById('res-condition');
    const adviceEl = document.getElementById('res-advice');
    const warningBox = document.getElementById('res-warning-box');
    const deptEl = document.getElementById('res-dept');
    const doctorsGrid = document.getElementById('res-doctors-grid');

    const triage = (data.triage_level || 'Medium Risk').toUpperCase();
    if (triageBadge) {
        triageBadge.textContent = triage;
        if (triage.includes('HIGH') || triage.includes('EMERGENCY')) {
            triageBadge.className = 'badge badge-danger';
        } else if (triage.includes('LOW')) {
            triageBadge.className = 'badge badge-success';
        } else {
            triageBadge.className = 'badge badge-warning';
        }
    }

    if (conditionEl) conditionEl.textContent = data.primary_condition || 'General Consultation Recommended';
    if (adviceEl) adviceEl.textContent = data.advice || data.recommendations || 'Consult with a specialist for formal diagnosis.';
    if (deptEl) deptEl.textContent = data.recommended_department || 'General Physician';

    // Emergency Warning box
    if (warningBox) {
        if (data.emergency_warning || triage.includes('HIGH')) {
            warningBox.style.display = 'block';
            warningBox.innerHTML = `
                <div style="display: flex; gap: 12px; align-items: flex-start; color: var(--danger-text);">
                    <i class="fa-solid fa-triangle-exclamation" style="font-size: 22px; flex-shrink: 0; margin-top: 2px;"></i>
                    <div>
                        <strong style="font-size: 0.95rem;">Emergency Red Flags Detected</strong>
                        <p style="font-size: 0.85rem; margin-top: 4px;">${data.emergency_warning || 'If you experience severe chest pain, shortness of breath, or sudden weakness, seek emergency hospital care immediately.'}</p>
                    </div>
                </div>
            `;
        } else {
            warningBox.style.display = 'none';
        }
    }

    // Render Recommended Doctors
    if (doctorsGrid && data.recommended_doctors) {
        if (data.recommended_doctors.length === 0) {
            doctorsGrid.innerHTML = `<p style="color: var(--slate-500); font-size: 0.9rem;">No specific doctors matched. You can browse all specialists in appointment booking.</p>`;
        } else {
            doctorsGrid.innerHTML = data.recommended_doctors.map(d => `
                <div style="background: var(--white); border: 1px solid var(--slate-200); border-radius: var(--radius-md); padding: 16px; display: flex; justify-content: space-between; align-items: center; gap: 14px;">
                    <div>
                        <strong style="font-size: 1rem; color: var(--slate-900); display: block;">${formatDocName(d.name)}</strong>
                        <div class="spec-tag" style="margin-top: 4px;">${d.specialization}</div>
                        <div style="font-size: 0.8rem; color: var(--slate-500); margin-top: 4px;">Hospital: ${d.hospital_name || 'General Hospital'}</div>
                    </div>
                    <div style="display: flex; gap: 6px; flex-shrink: 0;">
                        <button class="btn btn-outline btn-sm" onclick="openDoctorDetailModal(${d.id})">
                            <i class="fa-solid fa-circle-info"></i> Details
                        </button>
                        <button class="btn btn-primary btn-sm" onclick="redirectToBooking(${d.id})">
                            Book Slot <i class="fa-solid fa-calendar-check"></i>
                        </button>
                    </div>
                </div>
            `).join('');
        }
    }
}

function redirectToBooking(doctorId) {
    const sym = document.getElementById('sym-description')?.value?.trim();
    if (sym) {
        sessionStorage.setItem('symptom_checker_input', sym);
    }
    window.location.href = `/pages/patient/book_appointment.html?doctor_id=${doctorId}`;
}


// --------------------------------------------------------------------------
// 3. INSTANT BOOKING POP-UP MODAL FLOW
// --------------------------------------------------------------------------
let selectedModalDoctorId = null;
let selectedModalSlotTime = null;

async function initBookAppointment() {
    const urlParams = new URLSearchParams(window.location.search);
    const preselectedDocId = urlParams.get('doctor_id');

    // Load Department filter dropdown & Doctors list
    await loadDepartmentsAndDoctors(preselectedDocId);

    // If doctor_id is passed in URL (e.g. from symptom checker or doctor profile), pop up booking modal immediately!
    if (preselectedDocId) {
        setTimeout(() => {
            openBookingModal(preselectedDocId);
        }, 150);
    }
}

async function openBookingModal(doctorId) {
    selectedModalDoctorId = doctorId;
    selectedModalSlotTime = null;

    let modalEl = document.getElementById('booking-modal');
    if (!modalEl) {
        modalEl = document.createElement('div');
        modalEl.id = 'booking-modal';
        modalEl.className = 'modal-backdrop';
        modalEl.innerHTML = `
            <div class="modal-dialog" style="max-width: 680px;">
                <div class="modal-header" style="background: linear-gradient(135deg, var(--slate-900), #1e293b); color: var(--white); border-radius: var(--radius-lg) var(--radius-lg) 0 0; padding: 20px 24px;">
                    <div>
                        <h3 class="modal-title" style="color: var(--white); font-size: 1.2rem;" id="bm-doc-title">Book Specialist Appointment</h3>
                        <p style="font-size: 0.825rem; color: var(--slate-400); margin-top: 2px;">Pick date, time slot, and specify reason for consultation</p>
                    </div>
                    <button class="modal-close" style="color: var(--slate-400);" onclick="closeModal('booking-modal')">&times;</button>
                </div>
                <div class="modal-body" style="padding: 24px;">
                    <!-- Doctor Summary Header Card -->
                    <div id="bm-doctor-header" style="display: flex; gap: 16px; align-items: center; background: var(--slate-50); border: 1px solid var(--slate-200); border-radius: var(--radius-md); padding: 16px; margin-bottom: 20px;">
                        <div style="font-size: 0.85rem; color: var(--slate-500);"><i class="fa-solid fa-spinner fa-spin"></i> Loading doctor info...</div>
                    </div>

                    <!-- Step 1: Date Selection -->
                    <div style="margin-bottom: 20px;">
                        <label class="form-label" for="bm-date" style="font-weight: 700; color: var(--slate-800);">1. Select Appointment Date</label>
                        <input type="date" id="bm-date" class="form-control" style="max-width: 280px; font-weight: 600;" required>
                    </div>

                    <!-- Step 2: Time Slots Grid -->
                    <div style="margin-bottom: 20px;">
                        <label class="form-label" style="font-weight: 700; color: var(--slate-800);">2. Select Available Time Slot <span style="color: var(--danger-text);">*</span></label>
                        <div id="bm-slots-container">
                            <p style="color: var(--slate-400); font-size: 0.85rem;"><i class="fa-solid fa-spinner fa-spin"></i> Fetching available slots...</p>
                        </div>
                    </div>

                    <!-- Step 3: Symptoms / Reason -->
                    <div>
                        <label class="form-label" for="bm-symptoms" style="font-weight: 700; color: var(--slate-800);">3. Reason for Visit / Symptoms <span style="color: var(--danger-text);">*</span></label>
                        <textarea id="bm-symptoms" class="form-control" rows="3" placeholder="Describe symptoms or reason for visit..." required></textarea>
                    </div>
                </div>
                <div class="modal-footer" style="padding: 16px 24px; background: var(--slate-50); display: flex; justify-content: space-between; align-items: center;">
                    <button class="btn btn-secondary" onclick="closeModal('booking-modal')">Cancel</button>
                    <button class="btn btn-primary btn-lg" id="bm-confirm-btn" onclick="submitModalBooking()">
                        Confirm & Book Appointment <i class="fa-solid fa-check"></i>
                    </button>
                </div>
            </div>
        `;
        document.body.appendChild(modalEl);
    }

    // Set date input constraints
    const dateInput = document.getElementById('bm-date');
    const today = new Date().toISOString().split('T')[0];
    dateInput.min = today;
    if (!dateInput.value) dateInput.value = today;

    // Check for symptoms passed from AI symptom checker or URL
    const symptomsInput = document.getElementById('bm-symptoms');
    const urlParams = new URLSearchParams(window.location.search);
    const urlSym = urlParams.get('symptoms');
    const savedSym = sessionStorage.getItem('symptom_checker_input');
    if (symptomsInput) {
        if (urlSym) {
            symptomsInput.value = urlSym;
        } else if (savedSym) {
            symptomsInput.value = savedSym;
            sessionStorage.removeItem('symptom_checker_input');
        }
    }

    // Date change listener inside modal
    dateInput.onchange = () => {
        selectedModalSlotTime = null;
        loadModalAvailableSlots(selectedModalDoctorId, dateInput.value);
    };

    // Load Doctor details into modal header
    const docHeader = document.getElementById('bm-doctor-header');
    try {
        const doc = await API.getDoctorDetails(doctorId);
        document.getElementById('bm-doc-title').textContent = `Book Appointment with ${formatDocName(doc.name)}`;
        docHeader.innerHTML = `
            <div class="user-avatar" style="width: 52px; height: 52px; font-size: 1.25rem; background: var(--primary-50); color: var(--primary-600); flex-shrink: 0;">
                ${doc.name.replace('Dr. ', '').charAt(0)}
            </div>
            <div style="flex: 1;">
                <strong style="font-size: 1.05rem; color: var(--slate-900); display: block;">${formatDocName(doc.name)}</strong>
                <div style="font-size: 0.85rem; color: var(--teal-600); font-weight: 600; margin-top: 2px;">
                    ${doc.specialization || 'Specialist'} &bull; ${doc.department || 'General Medicine'}
                </div>
                <div style="font-size: 0.8rem; color: var(--slate-500); margin-top: 2px;">
                    Hospital: ${doc.hospital_name || 'Central Hospital'}
                </div>
            </div>
            <div style="text-align: right;">
                <span class="badge badge-info" style="font-size: 0.9rem; padding: 6px 12px;">Fee: ${formatCurrency(doc.fee)}</span>
            </div>
        `;
    } catch (err) {
        docHeader.innerHTML = `<div style="color: var(--slate-700); font-size: 0.9rem;">Doctor ID #${doctorId}</div>`;
    }

    // Load Available Slots
    loadModalAvailableSlots(doctorId, dateInput.value);

    // Open Modal
    openModal('booking-modal');
}
window.openBookingModal = openBookingModal;

async function loadModalAvailableSlots(docId, dateStr) {
    const slotsContainer = document.getElementById('bm-slots-container');
    if (!slotsContainer) return;

    try {
        slotsContainer.innerHTML = `<div style="color: var(--slate-500); font-size: 0.85rem;"><i class="fa-solid fa-spinner fa-spin"></i> Checking available timeslots for ${formatDate(dateStr)}...</div>`;

        const res = await API.request(`/api/appointments/available-slots?doctor_id=${docId}&date=${dateStr}`);
        const freeSlots = res.slots || [];
        const bookedSlots = res.booked || [];
        const recommended = res.recommended;

        const defaultSlotTimes = ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30", "14:00", "14:30", "15:00", "15:30", "16:00", "16:30"];
        let allTimesToDisplay = defaultSlotTimes;
        if (freeSlots.length > 0) {
            allTimesToDisplay = Array.from(new Set([...freeSlots, ...bookedSlots, ...defaultSlotTimes])).sort();
        }

        if (res.message && freeSlots.length === 0) {
            slotsContainer.innerHTML = `
                <div style="background: var(--warning-bg); border: 1px solid var(--warning-border); border-radius: var(--radius-md); padding: 14px 16px; color: var(--warning-text); font-size: 0.875rem;">
                    <i class="fa-solid fa-calendar-xmark" style="font-size: 16px; margin-right: 6px;"></i>
                    <strong>${res.message}</strong>. Please pick another date.
                </div>
            `;
            selectedModalSlotTime = null;
            return;
        }

        let html = '';
        if (res.recommended) {
            html += `
                <div class="ai-summary-box" style="padding: 10px 14px; margin-bottom: 12px; font-size: 0.85rem;">
                    <i class="fa-solid fa-wand-magic-sparkles" style="color: var(--teal-600); font-size: 16px;"></i>
                    <div>
                        <strong>AI Slot Recommendation:</strong> Best recommended slot for shortest wait time is 
                        <span class="badge badge-info">${formatTime(res.recommended)}</span>
                        ${res.recommendation_reason ? `(${res.recommendation_reason})` : ''}
                    </div>
                </div>
            `;
        }

        html += `<div class="slot-picker-grid">`;
        allTimesToDisplay.forEach(timeStr => {
            const isBooked = bookedSlots.includes(timeStr);
            const isFree = freeSlots.includes(timeStr);
            const isRecommended = (timeStr === recommended);

            if (isFree) {
                html += `
                    <div class="slot-chip ${isRecommended ? 'recommended' : ''}" 
                         onclick="selectModalSlot('${timeStr}', this)">
                        ${formatTime(timeStr)}
                        ${isRecommended ? '<span style="display:block; font-size: 0.65rem; color: var(--teal-600); font-weight: 700;">★ Recommended</span>' : ''}
                    </div>
                `;
            } else if (isBooked) {
                html += `
                    <div class="slot-chip booked" title="Already booked by another patient">
                        ${formatTime(timeStr)}
                    </div>
                `;
            }
        });
        html += `</div>`;
        slotsContainer.innerHTML = html;

    } catch (err) {
        slotsContainer.innerHTML = `<p style="color: var(--danger-text); font-size: 0.85rem;">Failed to load slots: ${err.message}</p>`;
    }
}

function selectModalSlot(timeStr, chipEl) {
    const container = document.getElementById('bm-slots-container');
    if (container) {
        container.querySelectorAll('.slot-chip').forEach(c => c.classList.remove('selected'));
    }
    chipEl.classList.add('selected');
    selectedModalSlotTime = timeStr;
}

async function submitModalBooking() {
    if (!selectedModalDoctorId) {
        showToast('Doctor not selected', 'warning');
        return;
    }
    const appointmentDate = document.getElementById('bm-date').value;
    if (!appointmentDate) {
        showToast('Please select an appointment date', 'warning');
        return;
    }
    if (!selectedModalSlotTime) {
        showToast('Please click to select an available time slot', 'warning');
        return;
    }
    const symptoms = document.getElementById('bm-symptoms').value.trim();
    if (!symptoms) {
        showToast('Please enter your symptoms or reason for visit before confirming', 'warning');
        document.getElementById('bm-symptoms').focus();
        return;
    }

    const confirmBtn = document.getElementById('bm-confirm-btn');
    try {
        confirmBtn.disabled = true;
        confirmBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Confirming...`;

        const res = await API.request('/api/appointments/book', {
            method: 'POST',
            body: JSON.stringify({
                doctor_id: selectedModalDoctorId,
                date: appointmentDate,
                time_slot: selectedModalSlotTime,
                symptoms: symptoms
            })
        });

        closeModal('booking-modal');
        showToast('Appointment request sent! Status: ' + (res.status || 'Pending'), 'success', 5000);
        setTimeout(() => {
            window.location.href = '/pages/patient/appointments.html';
        }, 1200);
    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        confirmBtn.disabled = false;
        confirmBtn.innerHTML = `Confirm & Book Appointment <i class="fa-solid fa-check"></i>`;
    }
}

async function loadDepartmentsAndDoctors(preselectedDocId = null) {
    const deptSelect = document.getElementById('filter-dept');

    try {
        // Fetch departments
        const depts = await API.request('/api/ai/departments');
        if (deptSelect) {
            deptSelect.innerHTML = `<option value="">All Departments</option>` +
                depts.map(d => `<option value="${d.id}">${d.name}</option>`).join('');

            deptSelect.addEventListener('change', () => {
                fetchDoctorsList(deptSelect.value);
            });
        }

        // Fetch doctors
        await fetchDoctorsList('', preselectedDocId);
    } catch (err) {
        showToast('Failed to fetch doctor catalog: ' + err.message, 'error');
    }
}

async function fetchDoctorsList(deptId = '', preselectedDocId = null) {
    const doctorGrid = document.getElementById('doctor-selection-grid');
    if (!doctorGrid) return;

    try {
        let endpoint = '/api/doctor/list';
        if (deptId) endpoint += `?department_id=${deptId}`;
        
        const doctors = await API.request(endpoint);

        if (!doctors || doctors.length === 0) {
            doctorGrid.innerHTML = `<div style="grid-column: 1/-1; padding: 24px; text-align: center; color: var(--slate-400);">No doctors available in this category.</div>`;
            return;
        }

        doctorGrid.innerHTML = doctors.map(d => `
            <div class="doctor-select-card" 
                 data-id="${d.id}"
                 onclick="openBookingModal(${d.id})">
                <div style="display: flex; gap: 14px; align-items: flex-start;">
                    <div class="user-avatar" style="width: 48px; height: 48px; font-size: 1.15rem; background: var(--primary-50); color: var(--primary-600); flex-shrink: 0; margin-top: 2px;">
                        ${d.name.replace('Dr. ', '').charAt(0)}
                    </div>
                    <div style="flex: 1; min-width: 0;">
                        <strong style="font-size: 1rem; color: var(--slate-900); display: block; line-height: 1.3;">${formatDocName(d.name)}</strong>
                        <div class="spec-tag" style="margin-top: 4px;">
                            ${d.specialization}
                        </div>
                        <div style="font-size: 0.8rem; color: var(--slate-500); margin-top: 6px;">
                            ${d.hospital_name ? d.hospital_name + ' &bull; ' : ''}Fee: <strong style="color: var(--slate-800);">${formatCurrency(d.fee)}</strong>
                        </div>
                    </div>
                </div>
                <div style="display: flex; gap: 8px; margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--slate-100);">
                    <button class="btn btn-primary btn-sm" style="flex: 1;" onclick="event.stopPropagation(); openBookingModal(${d.id})">
                        <i class="fa-solid fa-calendar-plus"></i> Book Now
                    </button>
                    <button class="btn btn-outline btn-sm" onclick="event.stopPropagation(); openDoctorDetailModal(${d.id})">
                        <i class="fa-solid fa-user"></i> Profile
                    </button>
                </div>
            </div>
        `).join('');

    } catch (err) {
        doctorGrid.innerHTML = `<div style="color: var(--danger-text); padding: 16px;">Error loading doctors</div>`;
    }
}

function selectDoctorForBooking(docId, cardEl) {
    document.querySelectorAll('.doctor-select-card').forEach(c => c.classList.remove('active'));
    cardEl.classList.add('active');
    selectedDoctorId = docId;
    selectedSlotTime = null;

    const dateVal = document.getElementById('book-date').value || new Date().toISOString().split('T')[0];
    loadAvailableSlots(docId, dateVal);
}

async function loadAvailableSlots(docId, dateStr) {
    const slotsContainer = document.getElementById('slots-picker-container');
    if (!slotsContainer) return;

    try {
        slotsContainer.innerHTML = `<div style="color: var(--slate-500); font-size: 0.85rem;"><i class="fa-solid fa-spinner fa-spin"></i> Fetching available timeslots for ${formatDate(dateStr)}...</div>`;

        const res = await API.request(`/api/appointments/available-slots?doctor_id=${docId}&date=${dateStr}`);
        const freeSlots = res.slots || [];
        const bookedSlots = res.booked || [];
        const recommended = res.recommended;

        const defaultSlotTimes = ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30", "14:00", "14:30", "15:00", "15:30", "16:00", "16:30"];
        
        let allTimesToDisplay = defaultSlotTimes;
        if (freeSlots.length > 0) {
            allTimesToDisplay = Array.from(new Set([...freeSlots, ...bookedSlots, ...defaultSlotTimes])).sort();
        }

        if (res.message && freeSlots.length === 0) {
            slotsContainer.innerHTML = `
                <div style="background: var(--warning-bg); border: 1px solid var(--warning-border); border-radius: var(--radius-md); padding: 16px; color: var(--warning-text);">
                    <i class="fa-solid fa-calendar-xmark" style="font-size: 18px; margin-right: 8px;"></i>
                    <strong>${res.message}</strong>
                    <p style="font-size: 0.85rem; margin-top: 4px; color: var(--slate-600);">
                        ${formatDocName(res.doctor_name || '')} may not be scheduled on this day. Please try picking another date (e.g. Monday - Friday).
                    </p>
                </div>
            `;
            selectedSlotTime = null;
            return;
        }

        let html = '';
        if (res.recommended) {
            html += `
                <div class="ai-summary-box" style="padding: 12px 16px; margin-bottom: 14px;">
                    <i class="fa-solid fa-wand-magic-sparkles" style="color: var(--teal-600); font-size: 18px;"></i>
                    <div style="font-size: 0.85rem;">
                        <strong>AI Slot Recommendation:</strong> Best recommended slot for shortest wait time is 
                        <span class="badge badge-info">${formatTime(res.recommended)}</span> 
                        ${res.recommendation_reason ? `(${res.recommendation_reason})` : ''}
                    </div>
                </div>
            `;
        }

        html += `<div class="slot-picker-grid">`;

        allTimesToDisplay.forEach(timeStr => {
            const isBooked = bookedSlots.includes(timeStr);
            const isFree = freeSlots.includes(timeStr);
            const isRecommended = (timeStr === recommended);

            if (isFree) {
                html += `
                    <div class="slot-chip ${isRecommended ? 'recommended' : ''}" 
                         onclick="selectSlot('${timeStr}', this)">
                        ${formatTime(timeStr)}
                        ${isRecommended ? '<span style="display:block; font-size: 0.65rem; color: var(--teal-600); font-weight: 700;">★ Recommended</span>' : ''}
                    </div>
                `;
            } else if (isBooked) {
                html += `
                    <div class="slot-chip booked" title="Already booked by another patient">
                        ${formatTime(timeStr)}
                    </div>
                `;
            }
        });

        html += `</div>`;
        slotsContainer.innerHTML = html;

        // Slots displayed — patient explicitly selects slot


    } catch (err) {
        slotsContainer.innerHTML = `<p style="color: var(--danger-text); padding: 12px;">Failed to load slots: ${err.message}</p>`;
    }
}

function selectSlot(timeStr, chipEl) {
    document.querySelectorAll('.slot-chip').forEach(c => c.classList.remove('selected'));
    chipEl.classList.add('selected');
    selectedSlotTime = timeStr;
}

// --------------------------------------------------------------------------
// 4. MY APPOINTMENTS PAGE
// --------------------------------------------------------------------------
async function initMyAppointments() {
    await loadPatientAppointmentsTable();
}

async function loadPatientAppointmentsTable() {
    const tbody = document.getElementById('my-appts-tbody');
    if (!tbody) return;

    try {
        tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; padding: 24px;"><i class="fa-solid fa-spinner fa-spin"></i> Loading your appointment records...</td></tr>`;

        const appts = await API.request('/api/patient/appointments');

        if (!appts || appts.length === 0) {
            tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; color: var(--slate-400); padding: 32px;">No appointments found. Click 'Book Appointment' to schedule one.</td></tr>`;
            return;
        }

        tbody.innerHTML = appts.map(a => `
            <tr>
                <td>
                    <strong style="color: var(--slate-900);">${formatDocName(a.doctor_name)}</strong>
                    <div style="font-size: 0.75rem; color: var(--slate-500);">${a.specialization || a.department || ''}</div>
                </td>
                <td>
                    <div>${formatDate(a.appointment_date)}</div>
                    <div style="font-size: 0.8rem; color: var(--slate-500);">${formatTime(a.slot_time || a.time_slot)}</div>
                </td>
                <td><strong style="color: var(--primary-600);">#${a.token_number || a.id}</strong></td>
                <td><span class="badge badge-${getStatusBadgeClass(a.status)}">${a.status}</span></td>
                <td>${a.symptoms ? a.symptoms.substring(0, 30) + '...' : '<span style="color: var(--slate-400);">None</span>'}</td>
                <td>
                    <div style="display: flex; gap: 6px;">
                        <button class="btn btn-outline btn-sm" onclick="openDoctorDetailModal(${a.doctor_id})">
                            <i class="fa-solid fa-user"></i> Doctor
                        </button>
                        ${a.status !== 'Cancelled' && a.status !== 'Completed' ? `
                            <button class="btn btn-secondary btn-sm" onclick="openRescheduleModal(${a.id})">
                                Reschedule
                            </button>
                            <button class="btn btn-danger btn-sm" onclick="cancelAppointment(${a.id})">
                                Cancel
                            </button>
                        ` : ''}
                        ${a.status === 'Completed' ? `
                            <button class="btn btn-secondary btn-sm" onclick="viewPrescriptionModal(${a.id})">
                                <i class="fa-solid fa-file-medical"></i> Review
                            </button>
                        ` : ''}
                    </div>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="6" style="color: var(--danger-text); padding: 16px;">Failed to load appointments: ${err.message}</td></tr>`;
    }
}

async function cancelAppointment(apptId) {
    if (!confirm('Are you sure you want to cancel this appointment?')) return;

    try {
        await API.request(`/api/appointments/${apptId}/cancel`, { method: 'PUT' });
        showToast('Appointment cancelled successfully', 'info');
        loadPatientAppointmentsTable();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

async function openRescheduleModal(apptId) {
    document.getElementById('reschedule-appt-id').value = apptId;

    // Reset slot picker
    const slotSelect = document.getElementById('reschedule-time');
    const slotsInfo  = document.getElementById('reschedule-slots-info');
    if (slotSelect) { slotSelect.innerHTML = '<option value="">— pick a date first —</option>'; slotSelect.disabled = true; }
    if (slotsInfo)  { slotsInfo.textContent = ''; }

    // Prefill tomorrow (today's slots are likely already passed / unavailable)
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    const dateStr = tomorrow.toISOString().split('T')[0];
    const dateInput = document.getElementById('reschedule-date');
    if (dateInput) {
        dateInput.value = dateStr;
        dateInput.min   = dateStr;
    }

    // Fetch appointment to get doctor_id
    try {
        const appt = await API.request(`/api/appointments/${apptId}`);
        document.getElementById('reschedule-doctor-id').value = appt.doctor_id || '';
        // Auto-load slots for the prefilled date
        await loadRescheduleSlots(appt.doctor_id, dateStr);
    } catch (err) {
        console.warn('Could not pre-load doctor info:', err.message);
    }

    openModal('reschedule-modal');
}

async function loadRescheduleSlots(doctorId, date) {
    const slotSelect = document.getElementById('reschedule-time');
    const slotsInfo  = document.getElementById('reschedule-slots-info');
    if (!slotSelect || !doctorId || !date) return;

    slotSelect.innerHTML = '<option value="">Loading slots…</option>';
    slotSelect.disabled = true;
    if (slotsInfo) slotsInfo.textContent = '';

    try {
        const data = await API.request(
            `/api/appointments/available-slots?doctor_id=${doctorId}&date=${date}`
        );

        if (!data.slots || data.slots.length === 0) {
            // Show why (doctor not working that day, all booked, etc.)
            const reason = data.message || 'No slots available for this date.';
            slotSelect.innerHTML = '<option value="">No slots available</option>';
            if (slotsInfo) {
                slotsInfo.textContent = reason;
                slotsInfo.style.color = 'var(--danger-text, #b91c1c)';
                slotsInfo.style.fontSize = '0.8rem';
            }
            return;
        }

        slotSelect.innerHTML = '<option value="">Select a time slot</option>';
        data.slots.forEach(slot => {
            const opt = document.createElement('option');
            opt.value = slot;
            opt.textContent = slot + (slot === data.recommended ? ' ⭐ Recommended' : '');
            if (slot === data.recommended) opt.selected = true;
            slotSelect.appendChild(opt);
        });
        slotSelect.disabled = false;

        if (slotsInfo && data.recommendation_reason) {
            slotsInfo.textContent = `💡 ${data.recommendation_reason}`;
            slotsInfo.style.color = 'var(--primary-600, #2563eb)';
            slotsInfo.style.fontSize = '0.8rem';
        }
    } catch (err) {
        slotSelect.innerHTML = '<option value="">Error loading slots</option>';
        if (slotsInfo) {
            slotsInfo.textContent = err.message;
            slotsInfo.style.color = 'var(--danger-text, #b91c1c)';
        }
    }
}

async function handleRescheduleSubmit(e) {
    e.preventDefault();
    const apptId   = document.getElementById('reschedule-appt-id').value;
    const newDate  = document.getElementById('reschedule-date').value;
    const newTime  = document.getElementById('reschedule-time').value;

    if (!newDate || !newTime) {
        showToast('Please select both a date and a time slot', 'warning');
        return;
    }

    try {
        await API.request(`/api/appointments/${apptId}/reschedule`, {
            method: 'PUT',
            body: JSON.stringify({ date: newDate, time_slot: newTime })
        });

        showToast('Appointment rescheduled successfully!', 'success');
        closeModal('reschedule-modal');
        loadPatientAppointmentsTable();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

async function viewPrescriptionModal(apptId) {
    try {
        const data = await API.request(`/api/appointments/${apptId}/review`);
        // Backend returns { review: { ... } } — unwrap the nested object
        const review = data.review;
        const contentEl = document.getElementById('prescription-modal-content');

        if (!review) {
            showToast('No consultation review available yet for this appointment.', 'info');
            return;
        }

        if (contentEl) {
            contentEl.innerHTML = `
                <div style="line-height: 1.6;">
                    <div style="border-bottom: 1px solid var(--slate-200); padding-bottom: 12px; margin-bottom: 12px;">
                        <h4 style="font-weight: 700; color: var(--slate-900);">Clinical Review Record</h4>
                        <p style="font-size: 0.85rem; color: var(--slate-500);">Doctor: ${formatDocName(review.doctor_name || 'Physician')}</p>
                    </div>

                    <div style="margin-bottom: 14px;">
                        <strong style="color: var(--slate-700); font-size: 0.85rem; text-transform: uppercase;">Diagnosis / Findings:</strong>
                        <div style="background: var(--slate-50); padding: 12px; border-radius: var(--radius-md); margin-top: 4px; border: 1px solid var(--slate-200);">
                            ${review.diagnosis || 'No formal diagnosis recorded.'}
                        </div>
                    </div>

                    <div style="margin-bottom: 14px;">
                        <strong style="color: var(--slate-700); font-size: 0.85rem; text-transform: uppercase;">Prescription & Medication:</strong>
                        <div style="background: var(--slate-50); padding: 12px; border-radius: var(--radius-md); margin-top: 4px; border: 1px solid var(--slate-200);">
                            ${review.prescription || 'No medications prescribed.'}
                        </div>
                    </div>

                    <div>
                        <strong style="color: var(--slate-700); font-size: 0.85rem; text-transform: uppercase;">Doctor's Advice & Clinical Notes:</strong>
                        <p style="color: var(--slate-600); margin-top: 4px;">${review.general_notes || review.follow_up_notes || 'None provided.'}</p>
                    </div>
                </div>
            `;
        }

        openModal('prescription-modal');
    } catch (err) {
        showToast('Failed to load consultation review: ' + err.message, 'error');
    }
}
