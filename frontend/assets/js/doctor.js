/**
 * AI Smart Healthcare System - Doctor Module JavaScript
 * Handles Doctor Dashboard, Consultation Requests, Patient Queue, Complete Appointment modal, AI Summaries.
 */

let currentUser = null;

document.addEventListener('DOMContentLoaded', async () => {
    // Auth Check
    currentUser = await API.checkSession('doctor');
    if (!currentUser) return;

    updateDoctorUserHeader();

    if (document.getElementById('doctor-dashboard-view')) {
        initDoctorDashboard();
    }
    if (document.getElementById('doctor-history-view')) {
        initDoctorHistory();
    }
    if (document.getElementById('doctor-schedule-view')) {
        initDoctorSchedule();
    }
});

function updateDoctorUserHeader() {
    document.querySelectorAll('.user-name').forEach(el => el.textContent = currentUser.name);
    document.querySelectorAll('.user-role').forEach(el => el.textContent = 'Specialist Doctor');
    document.querySelectorAll('.user-avatar').forEach(el => {
        el.textContent = currentUser.name.replace('Dr. ', '').charAt(0).toUpperCase();
    });
}

// --------------------------------------------------------------------------
// 1. DOCTOR DASHBOARD
// --------------------------------------------------------------------------
async function initDoctorDashboard() {
    try {
        const stats = await API.request('/api/doctor/dashboard-stats');

        document.getElementById('doc-stat-today').textContent = stats.today_total || 0;
        document.getElementById('doc-stat-pending').textContent = stats.pending_requests || 0;
        document.getElementById('doc-stat-completed').textContent = stats.today_completed || 0;
        document.getElementById('doc-stat-queue').textContent = stats.today_waiting || 0;

        loadAIDoctorSummary();
        loadPendingRequestsWidget();
        loadDoctorTodayAppointments();
    } catch (err) {
        showToast('Failed to load doctor statistics: ' + err.message, 'error');
    }
}

async function loadAIDoctorSummary() {
    const box = document.getElementById('ai-doctor-summary-box');
    if (!box) return;

    try {
        const res = await API.request('/api/ai/doctor-summary');
        box.innerHTML = `
            <div class="ai-icon-pulse">
                <i class="fa-solid fa-stethoscope"></i>
            </div>
            <div>
                <h4 style="font-weight: 700; color: var(--slate-900);">AI Morning Schedule Briefing</h4>
                <p style="font-size: 0.9rem; color: var(--slate-600); margin-top: 4px;">${res.summary || res.message || 'You have scheduled consultations today. AI triage recommends reviewing pending patient notes.'}</p>
            </div>
        `;
    } catch (err) {
        box.style.display = 'none';
    }
}

async function loadPendingRequestsWidget() {
    const tbody = document.getElementById('pending-requests-tbody');
    if (!tbody) return;

    try {
        const requests = await API.request('/api/doctor/appointments/pending');

        if (!requests || requests.length === 0) {
            tbody.innerHTML = `<tr><td colspan="5" style="text-align: center; color: var(--slate-400); padding: 20px;">No pending appointment requests.</td></tr>`;
            return;
        }

        tbody.innerHTML = requests.map(r => `
            <tr>
                <td>
                    <strong style="color: var(--slate-900);">${r.patient_name}</strong>
                    <div style="font-size: 0.75rem; color: var(--slate-500);">Age: ${r.age || 'N/A'} | Blood: ${r.blood_group || 'N/A'}</div>
                </td>
                <td>
                    <div>${formatDate(r.appointment_date)}</div>
                    <div style="font-size: 0.8rem; color: var(--slate-500);">${formatTime(r.time_slot)}</div>
                </td>
                <td>${r.symptoms ? r.symptoms.substring(0, 30) + '...' : 'General Checkup'}</td>
                <td>
                    <button class="btn btn-outline btn-sm" onclick="viewAIPatientSummary(${r.patient_id})">
                        <i class="fa-solid fa-brain"></i> AI History
                    </button>
                </td>
                <td>
                    <div style="display: flex; gap: 6px;">
                        <button class="btn btn-success btn-sm" onclick="acceptAppointment(${r.id})">
                            <i class="fa-solid fa-check"></i> Accept
                        </button>
                        <button class="btn btn-danger btn-sm" onclick="rejectAppointment(${r.id})">
                            <i class="fa-solid fa-xmark"></i> Reject
                        </button>
                    </div>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="5" style="color: var(--danger-text); padding: 16px;">Failed to load requests</td></tr>`;
    }
}

async function loadDoctorTodayAppointments() {
    const tbody = document.getElementById('today-appts-tbody');
    if (!tbody) return;

    // Show today's date in the queue header
    const dateLabel = document.getElementById('queue-date-label');
    const todayStr = new Date().toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });
    if (dateLabel) dateLabel.textContent = `— ${todayStr}`;

    try {
        // Backend now auto-filters to today and excludes Completed/Cancelled
        const appts = await API.request('/api/doctor/appointments');

        if (!appts || appts.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" style="text-align:center; padding:32px;">
                        <div style="color:var(--slate-400); margin-bottom:10px;">
                            <i class="fa-solid fa-calendar-check" style="font-size:28px; opacity:0.4;"></i>
                        </div>
                        <div style="color:var(--slate-500); font-weight:600;">No active appointments in today's queue.</div>
                        <div style="margin-top:8px; font-size:0.85rem; color:var(--slate-400);">
                            Completed consultations are in
                            <a href="/pages/doctor/consultations.html" style="color:var(--primary-600); text-decoration:underline;">Completed Consultations</a>
                            or
                            <a href="/pages/doctor/history.html" style="color:var(--primary-600); text-decoration:underline;">Appointment History</a>.
                        </div>
                    </td>
                </tr>`;
            return;
        }

        tbody.innerHTML = appts.map(a => `
            <tr data-appt-id="${a.id}">
                <td><strong style="color: var(--primary-600);">#${a.token_number || '—'}</strong></td>
                <td>
                    <strong style="color: var(--slate-900);">${a.patient_name}</strong>
                    <div style="font-size: 0.75rem; color: var(--slate-500);">${a.phone || ''}</div>
                </td>
                <td>${formatTime(a.time_slot)}</td>
                <td><span class="badge badge-${getStatusBadgeClass(a.status)}">${a.status}</span></td>
                <td style="max-width:180px; white-space:normal;">
                    ${a.symptoms ? a.symptoms.substring(0, 40) + (a.symptoms.length > 40 ? '…' : '') : '<span style="color:var(--slate-400)">N/A</span>'}
                </td>
                <td>
                    <div style="display: flex; gap: 6px;">
                        <button class="btn btn-outline btn-sm" onclick="viewAIPatientSummary(${a.patient_id})">
                            <i class="fa-solid fa-brain"></i>
                        </button>
                        ${a.status === 'Pending' ? `
                            <button class="btn btn-success btn-sm" onclick="acceptAppointment(${a.id})" title="Accept appointment request first">
                                <i class="fa-solid fa-check"></i> Accept First
                            </button>
                        ` : `
                            <button class="btn btn-primary btn-sm" onclick="openConsultationCompleteModal(${a.id}, '${a.patient_name.replace(/'/g, "\\'")}')">
                                <i class="fa-solid fa-user-check"></i> Complete
                            </button>
                        `}
                    </div>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="6" style="color: var(--danger-text); padding: 16px;">Error loading queue: ${err.message}</td></tr>`;
    }
}

async function acceptAppointment(apptId) {
    try {
        await API.request(`/api/doctor/appointments/${apptId}/accept`, { method: 'PUT' });
        showToast('Appointment request accepted', 'success');
        initDoctorDashboard();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

async function rejectAppointment(apptId) {
    if (!confirm('Reject this appointment request?')) return;
    try {
        await API.request(`/api/doctor/appointments/${apptId}/reject`, { method: 'PUT' });
        showToast('Appointment request rejected', 'info');
        initDoctorDashboard();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

async function viewAIPatientSummary(patientId) {
    try {
        const summary = await API.request(`/api/ai/patient-summary/${patientId}`);
        const modalContent = document.getElementById('patient-summary-modal-body');
        if (modalContent) {
            modalContent.innerHTML = `
                <div style="line-height: 1.6;">
                    <div style="border-bottom: 1px solid var(--slate-200); padding-bottom: 12px; margin-bottom: 12px;">
                        <h4 style="font-weight: 700; color: var(--slate-900);">${summary.patient_name || 'Patient Summary'}</h4>
                        <p style="font-size: 0.85rem; color: var(--slate-500);">Age: ${summary.age || 'N/A'} | Gender/Blood: ${summary.blood_group || 'N/A'}</p>
                    </div>
                    <div>
                        <strong style="color: var(--primary-600); font-size: 0.85rem; text-transform: uppercase;">AI Medical Synopsis:</strong>
                        <div style="background: var(--slate-50); border: 1px solid var(--slate-200); border-radius: var(--radius-md); padding: 14px; margin-top: 6px;">
                            ${summary.summary || 'No prior medical history flagged for this patient.'}
                        </div>
                    </div>
                </div>
            `;
        }
        openModal('patient-summary-modal');
    } catch (err) {
        showToast('Failed to fetch patient AI summary', 'error');
    }
}

function openConsultationCompleteModal(apptId, patientName) {
    // Clear previous values
    document.getElementById('complete-appt-id').value = apptId;
    document.getElementById('complete-patient-name').textContent = patientName;
    document.getElementById('complete-diagnosis').value    = '';
    document.getElementById('complete-prescription').value = '';
    document.getElementById('complete-follow-up').value   = '';
    document.getElementById('complete-notes').value       = '';
    openModal('complete-consult-modal');
}

async function handleCompleteConsultationSubmit(e) {
    e.preventDefault();
    const apptId       = document.getElementById('complete-appt-id').value;
    const diagnosis    = document.getElementById('complete-diagnosis').value.trim();
    const prescription = document.getElementById('complete-prescription').value.trim();
    const follow_up    = document.getElementById('complete-follow-up').value.trim();
    const notes        = document.getElementById('complete-notes').value.trim();
    const btn          = e.target.querySelector('button[type="submit"]');

    if (!diagnosis) {
        showToast('Please provide a clinical diagnosis before saving.', 'warning');
        return;
    }

    try {
        btn.disabled = true;
        btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Saving…`;

        await API.request(`/api/doctor/appointments/${apptId}/complete`, {
            method: 'PUT',
            body: JSON.stringify({
                diagnosis,
                prescription,
                follow_up_date: follow_up,
                general_notes:  notes
            })
        });

        showToast('Consultation saved & completed successfully!', 'success');
        closeModal('complete-consult-modal');

        // Remove this row from the queue table immediately — no full reload needed
        const row = document.querySelector(`tr[data-appt-id="${apptId}"]`);
        if (row) {
            row.style.transition = 'opacity 0.35s';
            row.style.opacity = '0';
            setTimeout(() => row.remove(), 380);
        } else {
            // Fallback: refresh just the queue table
            loadDoctorTodayAppointments();
        }

        // Refresh the stat counters quietly
        try {
            const stats = await API.request('/api/doctor/dashboard-stats');
            document.getElementById('doc-stat-completed').textContent = stats.today_completed || 0;
            document.getElementById('doc-stat-queue').textContent     = stats.today_waiting   || 0;
        } catch (_) {}

    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = `<i class="fa-solid fa-check"></i> Complete & Save Consultation`;
    }
}

// Helper badge status function
function getStatusBadgeClass(status) {
    switch ((status || '').toLowerCase()) {
        case 'confirmed': case 'completed': case 'approved': return 'success';
        case 'pending': case 'scheduled': return 'warning';
        case 'cancelled': case 'rejected': return 'danger';
        default: return 'info';
    }
}

// --------------------------------------------------------------------------
// 2. DOCTOR SCHEDULE MANAGER
// --------------------------------------------------------------------------
async function initDoctorSchedule() {
    loadDoctorSchedules();

    const form = document.getElementById('schedule-form');
    if (form) {
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            const day_of_week = document.getElementById('sch-day').value;
            const start_time = document.getElementById('sch-start').value;
            const end_time = document.getElementById('sch-end').value;

            try {
                await API.request('/api/doctor/schedules', {
                    method: 'POST',
                    body: JSON.stringify({ day_of_week, start_time, end_time })
                });

                showToast('Schedule window updated', 'success');
                loadDoctorSchedules();
            } catch (err) {
                showToast(err.message, 'error');
            }
        });
    }
}

async function loadDoctorSchedules() {
    const listBody = document.getElementById('schedule-list-tbody');
    if (!listBody) return;

    try {
        const schedules = await API.request('/api/doctor/schedules');
        if (!schedules || schedules.length === 0) {
            listBody.innerHTML = `<tr><td colspan="3" style="text-align: center; color: var(--slate-400); padding: 16px;">No schedule windows set.</td></tr>`;
            return;
        }

        listBody.innerHTML = schedules.map(s => `
            <tr>
                <td><strong style="color: var(--slate-900);">${s.day_of_week}</strong></td>
                <td>${formatTime(s.start_time)} - ${formatTime(s.end_time)}</td>
                <td><span class="badge badge-success">Active</span></td>
            </tr>
        `).join('');
    } catch (err) {
        listBody.innerHTML = `<tr><td colspan="3" style="color: var(--danger-text);">Failed to load schedule</td></tr>`;
    }
}

// --------------------------------------------------------------------------
// 3. APPOINTMENT HISTORY PAGE
// --------------------------------------------------------------------------
async function initDoctorHistory() {
    // Default date filter = today
    const dateInput = document.getElementById('history-date-filter');
    if (dateInput && !dateInput.value) {
        dateInput.value = new Date().toISOString().split('T')[0];
    }
    await loadAppointmentHistory();
}

async function loadAppointmentHistory() {
    const tbody  = document.getElementById('history-tbody');
    const summary = document.getElementById('history-summary');
    if (!tbody) return;

    const date   = (document.getElementById('history-date-filter')?.value || '').trim();
    const search = (document.getElementById('history-search')?.value || '').trim();

    // Build query string
    const params = new URLSearchParams();
    if (date)   params.set('date', date);
    if (search) params.set('search', search);

    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:24px; color:var(--slate-400);">
        <i class="fa-solid fa-spinner fa-spin"></i> Loading history…
    </td></tr>`;

    try {
        const records = await API.request(`/api/doctor/appointments/history?${params.toString()}`);

        // Update summary bar
        if (summary) {
            const label = date ? `on ${formatDate(date)}` : 'all time';
            summary.textContent = `${records.length} completed consultation${records.length !== 1 ? 's' : ''} ${label}${search ? ` matching "${search}"` : ''}`;
        }

        if (!records || records.length === 0) {
            const dateMsg = date ? ` for ${formatDate(date)}` : '';
            const searchMsg = search ? ` matching "${search}"` : '';
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" style="text-align:center; padding:40px;">
                        <div style="color:var(--slate-400); margin-bottom:8px;">
                            <i class="fa-solid fa-folder-open" style="font-size:32px; opacity:0.4;"></i>
                        </div>
                        <div style="color:var(--slate-500); font-weight:600;">No completed appointments found${dateMsg}${searchMsg}.</div>
                        <div style="margin-top:6px; font-size:0.85rem; color:var(--slate-400);">
                            Try a different date or clear the search filter.
                        </div>
                    </td>
                </tr>`;
            return;
        }

        tbody.innerHTML = records.map(r => `
            <tr>
                <td>
                    <strong style="color:var(--slate-900);">${formatDate(r.appointment_date)}</strong>
                    <div style="font-size:0.75rem; color:var(--slate-500);">${formatTime(r.time_slot)}</div>
                </td>
                <td>
                    <strong style="color:var(--primary-700);">#${r.token_number || '—'}</strong>
                </td>
                <td>
                    <strong style="color:var(--slate-900);">${r.patient_name}</strong>
                    <div style="font-size:0.75rem; color:var(--slate-500);">
                        Age: ${r.age || 'N/A'} · ${r.blood_group || 'N/A'}
                    </div>
                </td>
                <td style="max-width:160px; white-space:normal; font-size:0.85rem;">
                    ${r.symptoms ? r.symptoms.substring(0, 60) + (r.symptoms.length > 60 ? '…' : '') : '<span style="color:var(--slate-400)">—</span>'}
                </td>
                <td style="max-width:180px; white-space:normal; font-size:0.85rem;">
                    ${r.diagnosis
                        ? `<span style="color:var(--slate-800);">${r.diagnosis}</span>`
                        : `<span style="color:var(--slate-400); font-style:italic;">No review recorded</span>`}
                </td>
                <td>
                    ${r.follow_up_date
                        ? `<span class="badge badge-warning"><i class="fa-solid fa-calendar-plus"></i> ${formatDate(r.follow_up_date)}</span>`
                        : `<span style="color:var(--slate-400); font-size:0.8rem;">—</span>`}
                </td>
                <td>
                    <button class="btn btn-outline btn-sm" onclick="openHistoryDetailModal(${JSON.stringify(r).replace(/'/g, '&#39;').replace(/"/g, '&quot;')})">
                        <i class="fa-solid fa-eye"></i> View
                    </button>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="7" style="color:var(--danger-text); padding:16px;">
            Error loading history: ${err.message}
        </td></tr>`;
    }
}

function openHistoryDetailModal(record) {
    const modal = document.getElementById('history-detail-modal');
    const body  = document.getElementById('history-detail-body');
    if (!modal || !body) return;

    const rx = record.prescription || 'No medications prescribed.';
    const notes = record.general_notes || record.follow_up_notes || 'No additional notes.';
    const followUp = record.follow_up_date ? formatDate(record.follow_up_date) : null;

    body.innerHTML = `
        <div style="line-height:1.65;">
            <!-- Patient & Appointment Info -->
            <div style="display:grid; grid-template-columns:1fr 1fr; gap:12px; padding:16px; background:var(--slate-50); border-radius:var(--radius-md); border:1px solid var(--slate-200); margin-bottom:16px;">
                <div>
                    <div style="font-size:0.72rem; text-transform:uppercase; color:var(--slate-500); font-weight:600; letter-spacing:.04em;">Patient</div>
                    <div style="font-weight:700; color:var(--slate-900); margin-top:2px;">${record.patient_name}</div>
                    <div style="font-size:0.8rem; color:var(--slate-500);">Age: ${record.age || 'N/A'} · Blood: ${record.blood_group || 'N/A'}</div>
                </div>
                <div>
                    <div style="font-size:0.72rem; text-transform:uppercase; color:var(--slate-500); font-weight:600; letter-spacing:.04em;">Appointment</div>
                    <div style="font-weight:700; color:var(--slate-900); margin-top:2px;">${formatDate(record.appointment_date)}</div>
                    <div style="font-size:0.8rem; color:var(--slate-500);">${formatTime(record.time_slot)} · Token #${record.token_number || '—'}</div>
                </div>
            </div>

            <!-- Chief Complaint -->
            <div style="margin-bottom:14px;">
                <div style="font-size:0.78rem; text-transform:uppercase; color:var(--slate-500); font-weight:600; margin-bottom:4px;">Chief Complaint / Symptoms</div>
                <div style="background:var(--slate-50); border:1px solid var(--slate-200); border-radius:var(--radius-md); padding:12px; font-size:0.9rem; color:var(--slate-700);">
                    ${record.symptoms || '<span style="color:var(--slate-400); font-style:italic;">Not recorded</span>'}
                </div>
            </div>

            <!-- Diagnosis -->
            <div style="margin-bottom:14px;">
                <div style="font-size:0.78rem; text-transform:uppercase; color:var(--slate-500); font-weight:600; margin-bottom:4px;">Clinical Diagnosis</div>
                <div style="background:var(--slate-50); border:1px solid var(--slate-200); border-radius:var(--radius-md); padding:12px; font-size:0.9rem; color:var(--slate-800); font-weight:500;">
                    ${record.diagnosis || '<span style="color:var(--slate-400); font-style:italic;">No diagnosis recorded</span>'}
                </div>
            </div>

            <!-- Prescription -->
            <div style="margin-bottom:14px;">
                <div style="font-size:0.78rem; text-transform:uppercase; color:var(--slate-500); font-weight:600; margin-bottom:4px;">Prescription & Medications</div>
                <div style="background:var(--slate-50); border:1px solid var(--slate-200); border-radius:var(--radius-md); padding:12px; font-size:0.9rem; color:var(--slate-700); white-space:pre-wrap;">
                    ${rx}
                </div>
            </div>

            <!-- Doctor Notes -->
            <div style="margin-bottom:${followUp ? '14px' : '0'};">
                <div style="font-size:0.78rem; text-transform:uppercase; color:var(--slate-500); font-weight:600; margin-bottom:4px;">Clinical Notes & Advice</div>
                <div style="background:var(--slate-50); border:1px solid var(--slate-200); border-radius:var(--radius-md); padding:12px; font-size:0.9rem; color:var(--slate-700);">
                    ${notes}
                </div>
            </div>

            ${followUp ? `
            <!-- Follow-up -->
            <div style="margin-top:14px; padding:12px 14px; background:var(--warning-bg, #fef9c3); border:1px solid var(--warning-border, #fde68a); border-radius:var(--radius-md); display:flex; align-items:center; gap:10px;">
                <i class="fa-solid fa-calendar-plus" style="color:var(--warning-text, #92400e);"></i>
                <div>
                    <strong style="color:var(--warning-text, #92400e);">Follow-up scheduled: ${followUp}</strong>
                    ${record.follow_up_notes ? `<div style="font-size:0.83rem; color:var(--warning-text, #92400e); margin-top:2px;">${record.follow_up_notes}</div>` : ''}
                </div>
            </div>` : ''}
        </div>
    `;

    document.getElementById('history-modal-patient-name').textContent = record.patient_name;
    openModal('history-detail-modal');
}

// Utility: clear filters and reload
function clearHistoryFilters() {
    const dateInput   = document.getElementById('history-date-filter');
    const searchInput = document.getElementById('history-search');
    if (dateInput)   dateInput.value = '';
    if (searchInput) searchInput.value = '';
    loadAppointmentHistory();
}


