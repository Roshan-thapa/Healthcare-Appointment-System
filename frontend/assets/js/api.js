/**
 * AI Smart Healthcare System - API & Utility Module
 * Handles API calls, authentication state, toast alerts, top YouTube-style notification bell, and UI helpers.
 */

function formatDocName(name) {
    if (!name) return 'Dr.';
    const trimmed = String(name).trim();
    return /^dr\.?\s+/i.test(trimmed) ? trimmed : `Dr. ${trimmed}`;
}

const API = {
    async request(endpoint, options = {}) {
        const defaultHeaders = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        };

        const config = {
            ...options,
            headers: {
                ...defaultHeaders,
                ...options.headers
            },
            credentials: 'same-origin' // Ensures Flask session cookies are sent
        };

        try {
            const response = await fetch(endpoint, config);
            const data = await response.json().catch(() => ({}));

            if (!response.ok) {
                const errorMessage = data.error || data.message || `Request failed (${response.status})`;
                throw new Error(errorMessage);
            }

            return data;
        } catch (error) {
            console.error(`API Error [${endpoint}]:`, error);
            throw error;
        }
    },

    // Session Management
    async me() {
        return this.request('/api/auth/me');
    },

    async logout() {
        const res = await this.request('/api/auth/logout', { method: 'POST' });
        window.location.href = '/';
        return res;
    },

    async checkSession(requiredRole = null) {
        try {
            const user = await this.me();
            if (requiredRole && user.role !== requiredRole && user.role !== 'admin') {
                showToast(`Access denied. ${requiredRole} privilege required.`, 'error');
                setTimeout(() => {
                    window.location.href = '/';
                }, 1200);
                return null;
            }

            // Initialize YouTube-style top notification bell for logged in users
            setTimeout(() => {
                initTopNotificationBell();
            }, 100);

            return user;
        } catch (err) {
            // Not authenticated
            if (window.location.pathname !== '/' && !window.location.pathname.endsWith('index.html') && !window.location.pathname.endsWith('login.html')) {
                window.location.href = '/pages/auth/login.html';
            }
            return null;
        }
    },

    // Fetch Doctor Details
    async getDoctorDetails(docId) {
        return this.request(`/api/doctor/${docId}`);
    }
};

// Toast Notification Manager
function showToast(message, type = 'info', duration = 4000) {
    let container = document.getElementById('toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toast-container';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    
    let icon = 'fa-circle-info';
    if (type === 'success') icon = 'fa-circle-check';
    if (type === 'error') icon = 'fa-circle-xmark';
    if (type === 'warning') icon = 'fa-triangle-exclamation';

    toast.innerHTML = `
        <i class="fa-solid ${icon}" style="font-size: 18px;"></i>
        <span>${message}</span>
    `;

    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        toast.style.transition = 'all 0.3s ease';
        setTimeout(() => toast.remove(), 300);
    }, duration);
}

// --------------------------------------------------------------------------
// YOUTUBE-STYLE TOP NOTIFICATION BELL & RED BADGE SYSTEM
// --------------------------------------------------------------------------
async function initTopNotificationBell() {
    const headerActions = document.querySelector('.header-actions');
    if (!headerActions || document.getElementById('top-notification-bell')) return;

    const wrapper = document.createElement('div');
    wrapper.className = 'notification-wrapper';
    wrapper.innerHTML = `
        <button class="notification-bell-btn" id="top-notification-bell" title="Reminders & Notifications">
            <i class="fa-solid fa-bell"></i>
            <span class="notification-red-badge" id="top-notification-badge" style="display: none;">0</span>
        </button>
        <div class="notification-popover" id="top-notification-popover">
            <div class="notification-popover-header">
                <h4>Reminders & Notifications</h4>
                <button class="btn-mark-all-read" onclick="markAllNotificationsRead()">Mark all read</button>
            </div>
            <div class="notification-list-body" id="top-notification-list">
                <div style="padding: 16px; text-align: center; color: var(--slate-400); font-size: 0.85rem;">
                    <i class="fa-solid fa-spinner fa-spin"></i> Loading reminders...
                </div>
            </div>
        </div>
    `;

    headerActions.insertBefore(wrapper, headerActions.firstChild);

    const bellBtn = document.getElementById('top-notification-bell');
    const popover = document.getElementById('top-notification-popover');

    bellBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        popover.classList.toggle('active');
    });

    document.addEventListener('click', (e) => {
        if (!wrapper.contains(e.target)) {
            popover.classList.remove('active');
        }
    });

    // Fetch live notifications & render
    loadTopNotifications();
}

async function loadTopNotifications() {
    const badgeEl = document.getElementById('top-notification-badge');
    const listEl = document.getElementById('top-notification-list');

    try {
        const notifs = await API.request('/api/ai/notifications');
        const unreadCount = notifs.filter(n => !n.is_read).length;

        if (badgeEl) {
            if (unreadCount > 0) {
                badgeEl.textContent = unreadCount > 9 ? '9+' : unreadCount;
                badgeEl.style.display = 'flex';
            } else {
                badgeEl.style.display = 'none';
            }
        }

        if (listEl) {
            if (!notifs || notifs.length === 0) {
                listEl.innerHTML = `
                    <div style="padding: 24px; text-align: center; color: var(--slate-400); font-size: 0.85rem;">
                        <i class="fa-solid fa-bell-slash" style="font-size: 24px; color: var(--slate-300); margin-bottom: 8px;"></i>
                        <p>No reminders or notifications yet.</p>
                    </div>
                `;
                return;
            }

            listEl.innerHTML = notifs.map(n => `
                <div class="notification-item ${!n.is_read ? 'unread' : ''}" onclick="markNotificationSingleRead(${n.id})">
                    <div class="notification-item-icon">
                        <i class="fa-solid ${n.type === 'warning' ? 'fa-triangle-exclamation' : 'fa-bell'}"></i>
                    </div>
                    <div>
                        <div class="notification-item-title">${n.title}</div>
                        <div class="notification-item-msg">${n.message}</div>
                        <div class="notification-item-time">${formatDate(n.created_at)}</div>
                    </div>
                </div>
            `).join('');
        }
    } catch (err) {
        if (listEl) {
            listEl.innerHTML = `<div style="padding: 16px; color: var(--slate-400); font-size: 0.85rem;">No notifications</div>`;
        }
    }
}

async function markAllNotificationsRead() {
    try {
        await API.request('/api/ai/notifications/read-all', { method: 'PUT' });
        showToast('All notifications marked as read', 'info');
        loadTopNotifications();
    } catch (err) {
        console.error(err);
    }
}

async function markNotificationSingleRead(nid) {
    try {
        await API.request(`/api/ai/notifications/${nid}/read`, { method: 'PUT' });
        loadTopNotifications();
    } catch (err) {
        console.error(err);
    }
}

// Modal Helpers
function openModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) {
        modal.classList.add('active');
    }
}

function closeModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) {
        modal.classList.remove('active');
    }
}

// Global Doctor Detail Modal Launcher
async function openDoctorDetailModal(docId) {
    try {
        const doc = await API.getDoctorDetails(docId);
        let modalEl = document.getElementById('doctor-detail-modal');

        if (!modalEl) {
            modalEl = document.createElement('div');
            modalEl.id = 'doctor-detail-modal';
            modalEl.className = 'modal-backdrop';
            modalEl.innerHTML = `
                <div class="modal-dialog">
                    <div class="modal-header">
                        <h3 class="modal-title" id="doc-modal-title">Doctor Profile</h3>
                        <button class="modal-close" onclick="closeModal('doctor-detail-modal')">&times;</button>
                    </div>
                    <div class="modal-body" id="doc-modal-body"></div>
                    <div class="modal-footer" id="doc-modal-footer"></div>
                </div>
            `;
            document.body.appendChild(modalEl);
        }

        const titleEl = document.getElementById('doc-modal-title');
        const bodyEl = document.getElementById('doc-modal-body');
        const footerEl = document.getElementById('doc-modal-footer');

        titleEl.textContent = `Dr. ${doc.name}`;

        bodyEl.innerHTML = `
            <div style="display: flex; gap: 20px; align-items: flex-start; margin-bottom: 20px;">
                <div class="doc-avatar-large" style="width: 72px; height: 72px; font-size: 2rem;">
                    ${doc.name.replace('Dr. ', '').charAt(0)}
                </div>
                <div>
                    <h3 style="font-size: 1.3rem; font-weight: 800; color: var(--slate-900);">Dr. ${doc.name}</h3>
                    <div style="font-size: 0.95rem; color: var(--teal-600); font-weight: 700; margin-top: 2px;">
                        ${doc.specialization || 'Medical Specialist'}
                    </div>
                    <div style="font-size: 0.85rem; color: var(--slate-500); margin-top: 4px;">
                        <i class="fa-solid fa-hospital"></i> ${doc.hospital_name || 'City General Hospital'} &bull; 
                        <i class="fa-solid fa-layer-group"></i> ${doc.department || 'General Medicine'}
                    </div>
                    <div style="margin-top: 8px;">
                        <span class="badge badge-${doc.is_available ? 'success' : 'warning'}">
                            ${doc.is_available ? 'Available for Booking' : 'Currently Unavailable'}
                        </span>
                    </div>
                </div>
            </div>

            <div class="stats-grid" style="grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 20px;">
                <div style="background: var(--slate-50); padding: 12px 16px; border-radius: var(--radius-md); border: 1px solid var(--slate-200);">
                    <span style="font-size: 0.75rem; color: var(--slate-500); font-weight: 700; text-transform: uppercase;">Experience</span>
                    <strong style="display: block; font-size: 1.1rem; color: var(--slate-900);">${doc.experience_yrs || 5}+ Years</strong>
                </div>
                <div style="background: var(--slate-50); padding: 12px 16px; border-radius: var(--radius-md); border: 1px solid var(--slate-200);">
                    <span style="font-size: 0.75rem; color: var(--slate-500); font-weight: 700; text-transform: uppercase;">Consultation Fee</span>
                    <strong style="display: block; font-size: 1.1rem; color: var(--primary-600);">${formatCurrency(doc.fee)}</strong>
                </div>
            </div>

            <div style="margin-bottom: 16px;">
                <h4 style="font-size: 0.9rem; font-weight: 700; color: var(--slate-700); text-transform: uppercase; margin-bottom: 6px;">Biography & Clinical Background</h4>
                <p style="font-size: 0.9rem; color: var(--slate-600); line-height: 1.6;">
                    ${doc.bio || `${formatDocName(doc.name)} is an experienced healthcare specialist focusing on comprehensive patient care, preventive diagnostics, and tailored therapeutic treatments.`}
                </p>
            </div>

            <div>
                <h4 style="font-size: 0.9rem; font-weight: 700; color: var(--slate-700); text-transform: uppercase; margin-bottom: 6px;">Contact Information</h4>
                <div style="font-size: 0.875rem; color: var(--slate-600);">
                    <i class="fa-solid fa-envelope" style="width: 20px; color: var(--slate-400);"></i> ${doc.email || 'N/A'}<br>
                    <i class="fa-solid fa-phone" style="width: 20px; color: var(--slate-400);"></i> ${doc.phone || 'N/A'}
                </div>
            </div>
        `;

        footerEl.innerHTML = `
            <button class="btn btn-secondary" onclick="closeModal('doctor-detail-modal')">Close</button>
            <button class="btn btn-primary" onclick="closeModal('doctor-detail-modal'); typeof openBookingModal === 'function' ? openBookingModal(${doc.id}) : location.href='/pages/patient/book_appointment.html?doctor_id=${doc.id}'">
                Book Appointment <i class="fa-solid fa-calendar-check"></i>
            </button>
        `;

        openModal('doctor-detail-modal');
    } catch (err) {
        showToast('Failed to load doctor profile: ' + err.message, 'error');
    }
}

// Formatter Helpers
function formatDate(dateStr) {
    if (!dateStr) return 'N/A';
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
    });
}

function formatTime(timeStr) {
    if (!timeStr) return '';
    const [hours, minutes] = timeStr.split(':');
    const h = parseInt(hours, 10);
    const ampm = h >= 12 ? 'PM' : 'AM';
    const formattedHours = h % 12 || 12;
    return `${formattedHours}:${minutes} ${ampm}`;
}

function formatCurrency(amount) {
    return `Rs. ${parseFloat(amount || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
}
