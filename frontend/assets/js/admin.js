/**
 * AI Smart Healthcare System - Admin Module JavaScript
 * Complete Control Center: Tabbed Views, Doctor CRUD, Patient Management, Master Appointments Log, Department Controls, Detail Modals.
 */

let currentUser = null;

document.addEventListener('DOMContentLoaded', async () => {
    // Auth Check
    currentUser = await API.checkSession('admin');
    if (!currentUser) return;

    updateAdminUserHeader();
    initAdminSidebarTabs();

    if (document.getElementById('admin-dashboard-view')) {
        initAdminDashboard();
    }
});

function updateAdminUserHeader() {
    document.querySelectorAll('.user-name').forEach(el => el.textContent = currentUser.name);
    document.querySelectorAll('.user-role').forEach(el => el.textContent = 'System Administrator');
}

// --------------------------------------------------------------------------
// SIDEBAR TAB SWITCHING
// --------------------------------------------------------------------------
function initAdminSidebarTabs() {
    const navItems = document.querySelectorAll('.sidebar-nav .nav-item[data-target]');
    const tabPages = document.querySelectorAll('.admin-tab-page');

    const titles = {
        'tab-overview': { title: 'Administrator Control Center', desc: 'System metrics, doctor credential verifications & clinical unit controls' },
        'tab-doctors': { title: 'Registered Doctors Directory', desc: 'Manage medical specialist accounts, register new doctors, and view profile history' },
        'tab-patients': { title: 'Registered Patients Directory', desc: 'Inspect patient medical records, contact profiles, and appointment statistics' },
        'tab-appointments': { title: 'Master Appointments Log', desc: 'System-wide consultation records, queue token statuses, and symptom notes' },
        'tab-departments': { title: 'Clinical Departments', desc: 'Configure hospital units, medical specialties, and specialist allocations' }
    };

    navItems.forEach(item => {
        item.addEventListener('click', () => {
            navItems.forEach(i => i.classList.remove('active'));
            tabPages.forEach(p => p.style.display = 'none');

            item.classList.add('active');
            const targetId = item.dataset.target;
            const targetPage = document.getElementById(targetId);

            if (targetPage) {
                targetPage.style.display = 'block';
            }

            if (titles[targetId]) {
                const titleEl = document.getElementById('admin-page-title');
                const descEl = document.getElementById('admin-page-desc');
                if (titleEl) titleEl.textContent = titles[targetId].title;
                if (descEl) descEl.textContent = titles[targetId].desc;
            }
        });
    });
}

// --------------------------------------------------------------------------
// ADMIN CONTROLS INITIALIZATION
// --------------------------------------------------------------------------
async function initAdminDashboard() {
    try {
        const stats = await API.request('/api/admin/dashboard-stats');

        document.getElementById('admin-stat-patients').textContent = stats.total_patients || 0;
        document.getElementById('admin-stat-doctors').textContent = stats.total_doctors || 0;
        document.getElementById('admin-stat-appts').textContent = stats.total_appointments || 0;
        document.getElementById('admin-stat-pending-docs').textContent = stats.pending_registrations || 0;

        loadPendingDoctorRegistrations();
        loadDoctorsManagementTable();
        loadPatientsManagementTable();
        loadAdminAppointmentsLog();
        loadDepartmentsTable();
    } catch (err) {
        showToast('Failed to load admin stats: ' + err.message, 'error');
    }
}

// 1. PENDING DOCTOR REGISTRATIONS QUEUE
async function loadPendingDoctorRegistrations() {
    const tbody = document.getElementById('pending-doctors-tbody');
    if (!tbody) return;

    try {
        const pending = await API.request('/api/admin/pending-registrations');

        if (!pending || pending.length === 0) {
            tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; color: var(--slate-400); padding: 20px;">No pending doctor registration approvals.</td></tr>`;
            return;
        }

        tbody.innerHTML = pending.map(d => `
            <tr>
                <td>
                    <strong style="color: var(--slate-900);">${formatDocName(d.name)}</strong>
                    <div style="font-size: 0.75rem; color: var(--slate-500);">${d.email}</div>
                    <div style="font-size: 0.72rem; color: var(--slate-400);">Registered: ${new Date(d.created_at).toLocaleDateString()}</div>
                </td>
                <td>${d.phone || 'N/A'}</td>
                <td>
                    <div>${d.specialization || 'General'}</div>
                    <div style="font-size:0.75rem; color:var(--slate-500);">${d.department || ''}</div>
                    <div style="font-size:0.75rem; color:var(--slate-500);">${d.hospital_name || ''}</div>
                </td>
                <td>
                    ${d.has_certification
                        ? `<span class="badge badge-success" style="cursor:pointer;" onclick="viewDoctorCertification(${d.doctor_id}, '${d.name.replace(/'/g, "\\'")}')">
                                <i class="fa-solid fa-file-pdf"></i> PDF Uploaded
                           </span>`
                        : `<span class="badge badge-danger">
                                <i class="fa-solid fa-triangle-exclamation"></i> No PDF
                           </span>`
                    }
                </td>
                <td><span class="badge badge-warning">Pending Review</span></td>
                <td>
                    <div style="display: flex; gap: 6px; flex-wrap:wrap;">
                        ${d.has_certification
                            ? `<button class="btn btn-outline btn-sm" onclick="viewDoctorCertification(${d.doctor_id}, '${d.name.replace(/'/g, "\\'")}')">
                                    <i class="fa-solid fa-eye"></i> View PDF
                               </button>`
                            : ''
                        }
                        <button class="btn btn-success btn-sm" onclick="approveDoctorUser(${d.id})">
                            <i class="fa-solid fa-check"></i> Approve
                        </button>
                        <button class="btn btn-danger btn-sm" onclick="rejectDoctorUser(${d.id})">
                            <i class="fa-solid fa-xmark"></i> Reject
                        </button>
                    </div>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="6" style="color: var(--danger-text); padding: 16px;">Failed to load pending registrations</td></tr>`;
    }
}

function viewDoctorCertification(doctorId, doctorName) {
    // Open the PDF directly in a new browser tab — Flask serves it inline
    const url = `/api/admin/doctors/${doctorId}/certification`;
    const win = window.open(url, '_blank');
    if (!win) {
        showToast('Popup blocked. Please allow popups to view the PDF.', 'warning');
    }
}

async function approveDoctorUser(userId) {
    try {
        await API.request(`/api/admin/approve-user/${userId}`, { method: 'PUT' });
        showToast('Doctor credentials verified & account approved!', 'success');
        initAdminDashboard();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

async function rejectDoctorUser(userId) {
    if (!confirm('Reject doctor registration request?')) return;
    try {
        await API.request(`/api/admin/reject-user/${userId}`, { method: 'PUT' });
        showToast('Doctor registration rejected', 'info');
        initAdminDashboard();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// 2. DOCTOR DIRECTORY & CRUD CONTROL
async function loadDoctorsManagementTable() {
    const tbody = document.getElementById('doctors-manage-tbody');
    if (!tbody) return;

    try {
        const doctors = await API.request('/api/admin/doctors');

        if (!doctors || doctors.length === 0) {
            tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; color: var(--slate-400); padding: 20px;">No doctors registered.</td></tr>`;
            return;
        }

        tbody.innerHTML = doctors.map(d => `
            <tr>
                <td>
                    <strong style="color: var(--slate-900);">${formatDocName(d.name)}</strong>
                    <div style="font-size: 0.75rem; color: var(--slate-500);">${d.email}</div>
                </td>
                <td><span class="badge badge-info">${d.department || d.department_name || 'General Medicine'}</span></td>
                <td>${d.specialization}</td>
                <td>${formatCurrency(d.fee)}</td>
                <td>
                    <span class="badge badge-${d.is_approved ? 'success' : 'warning'}">
                        ${d.is_approved ? 'Approved' : 'Pending'}
                    </span>
                </td>
                <td>
                    <div style="display: flex; gap: 6px;">
                        <button class="btn btn-outline btn-sm" onclick="viewDoctorDetail(${d.id})">
                            <i class="fa-solid fa-eye"></i> Details
                        </button>
                        <button class="btn btn-danger btn-sm" onclick="deleteDoctor(${d.id})">
                            <i class="fa-solid fa-trash"></i> Delete
                        </button>
                    </div>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="6" style="color: var(--danger-text); padding: 16px;">Failed to load doctors list</td></tr>`;
    }
}

async function openAddDoctorModal() {
    try {
        const depts = await API.request('/api/admin/departments');
        const select = document.getElementById('add-doc-dept');
        if (select) {
            select.innerHTML = depts.map(d => `<option value="${d.id}">${d.name}</option>`).join('');
        }
        openModal('add-doctor-modal');
    } catch (err) {
        showToast('Failed to load departments list', 'error');
    }
}

async function handleAddDoctorSubmit(e) {
    e.preventDefault();
    const payload = {
        name: document.getElementById('add-doc-name').value.trim(),
        email: document.getElementById('add-doc-email').value.trim(),
        password: document.getElementById('add-doc-pass').value,
        phone: document.getElementById('add-doc-phone').value.trim(),
        department_id: parseInt(document.getElementById('add-doc-dept').value),
        specialization: document.getElementById('add-doc-spec').value.trim(),
        hospital_name: document.getElementById('add-doc-hospital').value.trim(),
        fee: parseFloat(document.getElementById('add-doc-fee').value || 700),
        experience_yrs: parseInt(document.getElementById('add-doc-exp').value || 5)
    };

    try {
        await API.request('/api/admin/doctors', {
            method: 'POST',
            body: JSON.stringify(payload)
        });

        showToast(`${formatDocName(payload.name)} registered and approved successfully!`, 'success');
        closeModal('add-doctor-modal');
        initAdminDashboard();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

async function viewDoctorDetail(docId) {
    try {
        const data = await API.request(`/api/admin/doctors/${docId}/detail`);
        const p = data.profile;

        document.getElementById('admin-doc-detail-title').textContent = `${formatDocName(p.name)} - Clinical Profile`;
        const body = document.getElementById('admin-doc-detail-body');

        // Build certification section
        let certSection = '';
        if (p.has_certification) {
            certSection = `
                <div style="margin-bottom:18px; padding:14px 16px; border-radius:var(--radius-md);
                            background:var(--success-bg,#f0fdf4); border:1px solid var(--success-border,#bbf7d0);
                            display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap;">
                    <div style="display:flex; align-items:center; gap:10px;">
                        <i class="fa-solid fa-file-pdf" style="font-size:22px; color:#dc2626;"></i>
                        <div>
                            <div style="font-weight:700; color:var(--success-text,#15803d);">
                                Medical Certification Uploaded
                            </div>
                            <div style="font-size:0.78rem; color:var(--slate-500); margin-top:2px;">
                                Click "View PDF" to open the document in a new tab for verification.
                            </div>
                        </div>
                    </div>
                    <button class="btn btn-success btn-sm" onclick="viewDoctorCertification(${p.id}, '${p.name.replace(/'/g, "\\'")}')">
                        <i class="fa-solid fa-eye"></i> View PDF
                    </button>
                </div>`;
        } else {
            certSection = `
                <div style="margin-bottom:18px; padding:12px 16px; border-radius:var(--radius-md);
                            background:var(--warning-bg,#fefce8); border:1px solid var(--warning-border,#fde68a);
                            display:flex; align-items:center; gap:10px;">
                    <i class="fa-solid fa-triangle-exclamation" style="color:var(--warning-text,#92400e); font-size:18px;"></i>
                    <div>
                        <div style="font-weight:700; color:var(--warning-text,#92400e);">No Certification Uploaded</div>
                        <div style="font-size:0.78rem; color:var(--slate-500); margin-top:2px;">
                            This doctor has not uploaded a certification document yet.
                        </div>
                    </div>
                </div>`;
        }

        body.innerHTML = `
            <!-- Profile header -->
            <div style="display:flex; gap:16px; margin-bottom:18px; padding-bottom:16px; border-bottom:1px solid var(--slate-200);">
                <div class="user-avatar" style="width:56px; height:56px; font-size:1.5rem; background:var(--primary-600); color:white; flex-shrink:0;">
                    ${p.name.charAt(0)}
                </div>
                <div>
                    <h3 style="font-size:1.15rem; font-weight:800; margin:0 0 2px;">${formatDocName(p.name)}</h3>
                    <div style="color:var(--teal-600); font-weight:700; font-size:0.9rem;">${p.specialization} &bull; ${p.department || 'General Medicine'}</div>
                    <div style="font-size:0.82rem; color:var(--slate-500); margin-top:4px;">
                        <i class="fa-solid fa-hospital"></i> ${p.hospital_name || 'N/A'}
                        &nbsp;|&nbsp; <i class="fa-solid fa-envelope"></i> ${p.email}
                        ${p.phone ? `&nbsp;|&nbsp; <i class="fa-solid fa-phone"></i> ${p.phone}` : ''}
                    </div>
                    <div style="font-size:0.8rem; color:var(--slate-400); margin-top:3px;">
                        Fee: ${formatCurrency(p.fee)} &nbsp;|&nbsp;
                        Experience: ${p.experience_yrs || 0} yr${p.experience_yrs !== 1 ? 's' : ''} &nbsp;|&nbsp;
                        Status: <span class="${p.is_approved == 1 ? 'badge badge-success' : 'badge badge-warning'}" style="font-size:0.75rem;">
                            ${p.is_approved == 1 ? 'Approved' : 'Pending'}
                        </span>
                    </div>
                </div>
            </div>

            <!-- Certification section -->
            ${certSection}

            <!-- Stats -->
            <div style="display:grid; grid-template-columns:repeat(3,1fr); gap:10px; margin-bottom:18px;">
                <div style="background:var(--slate-50); padding:12px; border-radius:8px; text-align:center;">
                    <div style="font-size:0.7rem; color:var(--slate-500); font-weight:700; text-transform:uppercase;">Total</div>
                    <strong style="font-size:1.3rem; color:var(--slate-900);">${data.stats?.total_appointments || 0}</strong>
                </div>
                <div style="background:var(--slate-50); padding:12px; border-radius:8px; text-align:center;">
                    <div style="font-size:0.7rem; color:var(--success-text); font-weight:700; text-transform:uppercase;">Completed</div>
                    <strong style="font-size:1.3rem; color:var(--success-text);">${data.stats?.completed || 0}</strong>
                </div>
                <div style="background:var(--slate-50); padding:12px; border-radius:8px; text-align:center;">
                    <div style="font-size:0.7rem; color:var(--primary-600); font-weight:700; text-transform:uppercase;">Patients</div>
                    <strong style="font-size:1.3rem; color:var(--primary-600);">${data.stats?.unique_patients || 0}</strong>
                </div>
            </div>

            <!-- Recent appointments -->
            <div style="font-size:0.82rem; font-weight:700; color:var(--slate-600); text-transform:uppercase; letter-spacing:.04em; margin-bottom:8px;">
                Recent Consultation Records
            </div>
            <div class="table-responsive" style="max-height:210px;">
                <table class="custom-table" style="font-size:0.84rem;">
                    <thead>
                        <tr><th>Date</th><th>Patient</th><th>Status</th></tr>
                    </thead>
                    <tbody>
                        ${(data.appointments || []).slice(0, 6).map(a => `
                            <tr>
                                <td>${formatDate(a.appointment_date)}</td>
                                <td>${a.patient_name}</td>
                                <td><span class="badge badge-info">${a.status}</span></td>
                            </tr>
                        `).join('') || '<tr><td colspan="3" style="text-align:center;color:var(--slate-400);">No appointments recorded.</td></tr>'}
                    </tbody>
                </table>
            </div>
        `;

        openModal('admin-doc-detail-modal');
    } catch (err) {
        showToast('Failed to load doctor profile details: ' + err.message, 'error');
    }
}

async function deleteDoctor(docId) {
    if (!confirm('Are you sure you want to delete this doctor profile?')) return;
    try {
        await API.request(`/api/admin/doctors/${docId}`, { method: 'DELETE' });
        showToast('Doctor record removed', 'info');
        initAdminDashboard();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// 3. REGISTERED PATIENTS DIRECTORY
async function loadPatientsManagementTable() {
    const tbody = document.getElementById('patients-manage-tbody');
    if (!tbody) return;

    try {
        const patients = await API.request('/api/admin/patients');

        if (!patients || patients.length === 0) {
            tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; color: var(--slate-400); padding: 20px;">No registered patients found.</td></tr>`;
            return;
        }

        tbody.innerHTML = patients.map(p => `
            <tr>
                <td>
                    <strong style="color: var(--slate-900);">${p.name}</strong>
                </td>
                <td>
                    <div style="font-size: 0.85rem; color: var(--slate-800);">${p.email}</div>
                    <div style="font-size: 0.75rem; color: var(--slate-500);">${p.phone || 'N/A'}</div>
                </td>
                <td>
                    ${p.age || 'N/A'} Yrs &bull; <span class="badge badge-danger">${p.blood_group || 'O+'}</span>
                </td>
                <td>${p.address || 'N/A'}</td>
                <td>${formatDate(p.created_at)}</td>
                <td>
                    <div style="display: flex; gap: 6px;">
                        <button class="btn btn-outline btn-sm" onclick="viewPatientDetail(${p.id})">
                            <i class="fa-solid fa-file-medical"></i> Records
                        </button>
                        <button class="btn btn-danger btn-sm" onclick="deletePatient(${p.id})">
                            <i class="fa-solid fa-trash"></i>
                        </button>
                    </div>
                </td>
            </tr>
        `).join('');
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="6" style="color: var(--danger-text); padding: 16px;">Failed to load patients list</td></tr>`;
    }
}

async function viewPatientDetail(patientId) {
    try {
        const data = await API.request(`/api/admin/patients/${patientId}/detail`);
        const p = data.profile;

        document.getElementById('admin-patient-detail-title').textContent = `${p.name} - Patient Record`;
        const body = document.getElementById('admin-patient-detail-body');

        body.innerHTML = `
            <div style="display: flex; gap: 16px; margin-bottom: 20px;">
                <div class="user-avatar" style="width: 56px; height: 56px; font-size: 1.5rem; background: var(--teal-600); color: white;">
                    ${p.name.charAt(0)}
                </div>
                <div>
                    <h3 style="font-size: 1.2rem; font-weight: 800;">${p.name}</h3>
                    <div style="color: var(--slate-600); font-size: 0.875rem;">
                        ${p.email} &bull; Phone: ${p.phone || 'N/A'}
                    </div>
                    <div style="font-size: 0.85rem; color: var(--slate-500); margin-top: 2px;">
                        Age: ${p.age || 'N/A'} | Blood Group: ${p.blood_group || 'N/A'} | Address: ${p.address || 'N/A'}
                    </div>
                </div>
            </div>

            <div class="stats-grid" style="grid-template-columns: 1fr 1fr 1fr; gap: 10px; margin-bottom: 20px;">
                <div style="background: var(--slate-50); padding: 10px; border-radius: 8px; text-align: center;">
                    <span style="font-size: 0.7rem; color: var(--slate-500); font-weight: 700; text-transform: uppercase;">Total Visits</span>
                    <strong style="display: block; font-size: 1.1rem;">${data.stats?.total || 0}</strong>
                </div>
                <div style="background: var(--slate-50); padding: 10px; border-radius: 8px; text-align: center;">
                    <span style="font-size: 0.7rem; color: var(--slate-500); font-weight: 700; text-transform: uppercase;">Completed</span>
                    <strong style="display: block; font-size: 1.1rem; color: var(--success-text);">${data.stats?.completed || 0}</strong>
                </div>
                <div style="background: var(--slate-50); padding: 10px; border-radius: 8px; text-align: center;">
                    <span style="font-size: 0.7rem; color: var(--slate-500); font-weight: 700; text-transform: uppercase;">Upcoming</span>
                    <strong style="display: block; font-size: 1.1rem; color: var(--primary-600);">${data.stats?.upcoming || 0}</strong>
                </div>
            </div>

            <h4 style="font-size: 0.9rem; font-weight: 700; color: var(--slate-700); text-transform: uppercase; margin-bottom: 8px;">Consultation & Prescription History</h4>
            <div class="table-responsive" style="max-height: 240px;">
                <table class="custom-table" style="font-size: 0.85rem;">
                    <thead>
                        <tr>
                            <th>Date</th>
                            <th>Doctor</th>
                            <th>Diagnosis</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${(data.appointments || []).map(a => `
                            <tr>
                                <td>${formatDate(a.appointment_date)}</td>
                                <td>${formatDocName(a.doctor_name)}</td>
                                <td>${a.diagnosis || a.symptoms || 'General Checkup'}</td>
                                <td><span class="badge badge-info">${a.status}</span></td>
                            </tr>
                        `).join('') || '<tr><td colspan="4">No appointments recorded.</td></tr>'}
                    </tbody>
                </table>
            </div>
        `;

        openModal('admin-patient-detail-modal');
    } catch (err) {
        showToast('Failed to load patient record: ' + err.message, 'error');
    }
}

async function deletePatient(patientId) {
    if (!confirm('Are you sure you want to delete this patient record?')) return;
    try {
        await API.request(`/api/admin/patients/${patientId}`, { method: 'DELETE' });
        showToast('Patient record deleted', 'info');
        initAdminDashboard();
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// 4. APPOINTMENTS MASTER LOG
async function loadAdminAppointmentsLog() {
    const tbody = document.getElementById('appts-manage-tbody');
    if (!tbody) return;

    const statusFilter = document.getElementById('admin-appt-status-filter')?.value;
    let endpoint = '/api/admin/appointments';
    if (statusFilter) endpoint += `?status=${encodeURIComponent(statusFilter)}`;

    try {
        const appts = await API.request(endpoint);

        if (!appts || appts.length === 0) {
            tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; color: var(--slate-400); padding: 20px;">No appointments found for selected filter.</td></tr>`;
            return;
        }

        tbody.innerHTML = appts.map(a => `
            <tr>
                <td><strong>#APT-${a.id}</strong></td>
                <td>
                    <div>${formatDate(a.appointment_date)}</div>
                    <div style="font-size: 0.75rem; color: var(--teal-600); font-weight: 600;">${formatTime(a.time_slot)}</div>
                </td>
                <td><strong style="color: var(--slate-900);">${a.patient_name}</strong></td>
                <td>
                    <div>${formatDocName(a.doctor_name)}</div>
                    <div style="font-size: 0.75rem; color: var(--slate-500);">${a.department || 'General'}</div>
                </td>
                <td>
                    <span class="badge badge-${a.status === 'Completed' ? 'success' : a.status === 'Confirmed' ? 'info' : a.status === 'Cancelled' ? 'danger' : 'warning'}">
                        ${a.status}
                    </span>
                </td>
                <td style="max-width: 200px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">
                    ${a.symptoms || 'General Checkup'}
                </td>
            </tr>
        `).join('');
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="6" style="color: var(--danger-text); padding: 16px;">Failed to load appointments log</td></tr>`;
    }
}

// 5. DEPARTMENT MANAGEMENT
async function loadDepartmentsTable() {
    const tbody = document.getElementById('depts-manage-tbody');
    if (!tbody) return;

    try {
        const depts = await API.request('/api/admin/departments');

        if (!depts || depts.length === 0) {
            tbody.innerHTML = `<tr><td colspan="3" style="text-align: center; color: var(--slate-400); padding: 16px;">No departments found.</td></tr>`;
            return;
        }

        tbody.innerHTML = depts.map(d => `
            <tr>
                <td><strong style="color: var(--slate-900);">${d.name}</strong></td>
                <td>${d.description || 'Clinical specialty unit'}</td>
                <td><span class="badge badge-info">${d.doctor_count || 0} Doctors</span></td>
            </tr>
        `).join('');
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="3" style="color: var(--danger-text); padding: 16px;">Failed to load departments</td></tr>`;
    }
}

function openAddDepartmentModal() {
    openModal('add-dept-modal');
}

async function handleAddDepartmentSubmit(e) {
    e.preventDefault();
    const name = document.getElementById('dept-name').value.trim();
    const description = document.getElementById('dept-desc').value.trim();

    if (!name) {
        showToast('Department name is required', 'warning');
        return;
    }

    try {
        await API.request('/api/admin/departments', {
            method: 'POST',
            body: JSON.stringify({ name, description })
        });

        showToast('Department created successfully', 'success');
        closeModal('add-dept-modal');
        initAdminDashboard();
    } catch (err) {
        showToast(err.message, 'error');
    }
}
