/**
 * AI Smart Healthcare System - Authentication JavaScript
 * Two-step registration: Step 1 = details, Step 2 = OTP-only screen.
 */

document.addEventListener('DOMContentLoaded', () => {
    initAuthTabs();
    initLoginForm();
    initRegisterForm();
    initDemoChips();
});

// ── Tab Switching ──────────────────────────────────────────────────────────────
function initAuthTabs() {
    const tabs     = document.querySelectorAll('.auth-tab');
    const contents = document.querySelectorAll('.auth-tab-content');

    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            tabs.forEach(t => t.classList.remove('active'));
            contents.forEach(c => c.style.display = 'none');
            tab.classList.add('active');
            const target = document.getElementById(tab.dataset.target);
            if (target) target.style.display = 'block';
        });
    });
}

// ── Quick Demo Login Presets ───────────────────────────────────────────────────
function initDemoChips() {
    const presets = {
        patient: { email: 'hari@gmail.com',          password: 'hari123'    },
        doctor:  { email: 'ramesh@healthcare.np',     password: 'ramesh123' },
        admin:   { email: 'admin@healthcare.np',      password: 'admin123'  },
    };

    document.querySelectorAll('.demo-chip').forEach(chip => {
        chip.addEventListener('click', () => {
            const p = presets[chip.dataset.role];
            if (!p) return;
            document.getElementById('login-email').value    = p.email;
            document.getElementById('login-password').value = p.password;
            showToast(`Preset loaded for ${chip.dataset.role.toUpperCase()}. Click 'Sign In'`, 'info', 2000);
        });
    });
}

// ── Login ──────────────────────────────────────────────────────────────────────
function initLoginForm() {
    const form = document.getElementById('login-form');
    if (!form) return;

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const email    = document.getElementById('login-email').value.trim();
        const password = document.getElementById('login-password').value;
        const btn      = form.querySelector('button[type="submit"]');

        if (!email || !password) {
            showToast('Please enter both email and password', 'warning');
            return;
        }

        try {
            btn.disabled = true;
            btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Authenticating…`;

            const res = await API.request('/api/auth/login', {
                method: 'POST',
                body: JSON.stringify({ email, password })
            });

            showToast(`Welcome back, ${res.name}! Redirecting…`, 'success');
            setTimeout(() => {
                const dest = {
                    patient: '/pages/patient/dashboard.html',
                    doctor:  '/pages/doctor/dashboard.html',
                    admin:   '/pages/admin/dashboard.html',
                };
                window.location.href = dest[res.role] || '/';
            }, 800);
        } catch (err) {
            showToast(err.message, 'error');
        } finally {
            btn.disabled = false;
            btn.innerHTML = `Sign In <i class="fa-solid fa-arrow-right"></i>`;
        }
    });
}

// ── Registration — two-step flow ───────────────────────────────────────────────
// Collected form data is held here between Step 1 → Step 2
let _regData = {};

function initRegisterForm() {
    const stepDetails = document.getElementById('reg-step-details');
    const stepOtp     = document.getElementById('reg-step-otp');
    if (!stepDetails || !stepOtp) return;

    const roleSelect    = document.getElementById('reg-role');
    const patientFields = document.getElementById('patient-extra-fields');
    const doctorFields  = document.getElementById('doctor-extra-fields');

    // ── Role toggle ──
    if (roleSelect) {
        roleSelect.addEventListener('change', () => {
            const isDoctor = roleSelect.value === 'doctor';
            if (patientFields) patientFields.style.display = isDoctor ? 'none' : 'block';
            if (doctorFields)  doctorFields.style.display  = isDoctor ? 'block' : 'none';
        });
    }

    // ── STEP 1: Send OTP on form submit ──
    const detailsForm = document.getElementById('register-form');
    if (detailsForm) {
        detailsForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            await handleSendOtp();
        });
    }

    // ── STEP 2: Verify OTP and complete registration ──
    const verifyBtn = document.getElementById('btn-verify-otp');
    if (verifyBtn) {
        verifyBtn.addEventListener('click', handleVerifyAndRegister);
    }

    // Auto-submit OTP when 6 digits are typed
    const otpInput = document.getElementById('reg-otp');
    if (otpInput) {
        otpInput.addEventListener('input', () => {
            otpInput.value = otpInput.value.replace(/\D/g, '').slice(0, 6);
            if (otpInput.value.length === 6) handleVerifyAndRegister();
        });
    }

    // ── Back button: return to details without losing field values ──
    const backBtn = document.getElementById('btn-back-to-details');
    if (backBtn) {
        backBtn.addEventListener('click', () => {
            showStep('details');
            if (otpInput) otpInput.value = '';
        });
    }

    // ── Resend OTP ──
    const resendBtn = document.getElementById('btn-resend-otp');
    if (resendBtn) {
        resendBtn.addEventListener('click', async () => {
            if (!_regData.email || !_regData.name) return;
            try {
                resendBtn.disabled = true;
                resendBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Sending…`;
                await API.request('/api/auth/send-otp', {
                    method: 'POST',
                    body: JSON.stringify({ email: _regData.email, name: _regData.name })
                });
                if (otpInput) { otpInput.value = ''; otpInput.focus(); }
                showToast('A new OTP has been sent to your email.', 'success', 4000);
            } catch (err) {
                showToast(err.message, 'error');
            } finally {
                resendBtn.disabled = false;
                resendBtn.innerHTML = `<i class="fa-solid fa-rotate-right"></i> Resend Code`;
            }
        });
    }
}

// Show either the details form or the OTP screen
function showStep(step) {
    const stepDetails = document.getElementById('reg-step-details');
    const stepOtp     = document.getElementById('reg-step-otp');
    if (step === 'otp') {
        stepDetails.style.display = 'none';
        stepOtp.style.display     = 'block';
        const otpInput = document.getElementById('reg-otp');
        if (otpInput) setTimeout(() => otpInput.focus(), 80);
    } else {
        stepDetails.style.display = 'block';
        stepOtp.style.display     = 'none';
    }
}

// STEP 1 handler — validate fields, send OTP, switch to OTP screen
async function handleSendOtp() {
    const name     = document.getElementById('reg-name').value.trim();
    const email    = document.getElementById('reg-email').value.trim();
    const password = document.getElementById('reg-password').value;
    const role     = document.getElementById('reg-role').value;
    const phone    = document.getElementById('reg-phone')?.value.trim() || '';
    const btn      = document.getElementById('btn-send-otp');

    if (!name || !email || !password) {
        showToast('Name, Email, and Password are required.', 'warning');
        return;
    }
    if (!email.endsWith('@gmail.com')) {
        showToast('Registration requires a valid @gmail.com address.', 'warning');
        return;
    }

    const pwdVal = validateStrongPassword(password);
    if (!pwdVal.valid) {
        showToast(pwdVal.message, 'warning');
        return;
    }

    // Snapshot all field values so Step 2 can use them
    _regData = { name, email, password, role, phone };

    if (role === 'patient') {
        _regData.age         = document.getElementById('reg-age')?.value || '';
        _regData.blood_group = document.getElementById('reg-blood')?.value || 'O+';
        _regData.address     = document.getElementById('reg-address')?.value || '';
    } else {
        _regData.specialization = document.getElementById('reg-spec')?.value || '';
        _regData.hospital_name  = document.getElementById('reg-hospital')?.value || '';
        _regData.department_id  = document.getElementById('reg-dept')?.value || 1;
        _regData.certFile       = document.getElementById('reg-cert-pdf')?.files?.[0] || null;

        if (!_regData.certFile) {
            showToast('Medical Certification (PDF) is required for doctor registration.', 'warning');
            return;
        }
        const ext = _regData.certFile.name.split('.').pop().toLowerCase();
        if (ext !== 'pdf') {
            showToast('Medical Certification must be a PDF file.', 'warning');
            return;
        }
    }

    try {
        btn.disabled = true;
        btn.innerHTML = `<i class="fa-solid fa-paper-plane fa-spin"></i> Sending verification code…`;

        await API.request('/api/auth/send-otp', {
            method: 'POST',
            body: JSON.stringify({ email, name })
        });

        // Show the email address on the OTP screen
        const emailLabel = document.getElementById('otp-sent-email');
        if (emailLabel) emailLabel.textContent = email;

        showStep('otp');
        showToast('OTP sent! Check your email inbox.', 'success', 5000);
    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = `Continue <i class="fa-solid fa-arrow-right"></i>`;
    }
}

// STEP 2 handler — verify OTP then register
async function handleVerifyAndRegister() {
    const otp    = (document.getElementById('reg-otp')?.value || '').trim();
    const btn    = document.getElementById('btn-verify-otp');

    if (!otp || otp.length < 6) {
        showToast('Please enter the full 6-digit code.', 'warning');
        return;
    }

    const payload = {
        name:     _regData.name,
        email:    _regData.email,
        password: _regData.password,
        otp,
        role:     _regData.role,
        phone:    _regData.phone,
    };

    if (_regData.role === 'patient') {
        payload.age         = _regData.age;
        payload.blood_group = _regData.blood_group;
        payload.address     = _regData.address;
    } else {
        payload.specialization = _regData.specialization;
        payload.hospital_name  = _regData.hospital_name;
        payload.department_id  = _regData.department_id;
    }

    try {
        btn.disabled = true;
        btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Creating account…`;

        const res = await API.request('/api/auth/register', {
            method: 'POST',
            body: JSON.stringify(payload)
        });

        if (_regData.role === 'patient') {
            showToast('Account created! Signing you in…', 'success', 5000);
            setTimeout(() => {
                const loginTab = document.querySelector('.auth-tab[data-target="tab-login"]');
                if (loginTab) loginTab.click();
                document.getElementById('login-email').value    = _regData.email;
                document.getElementById('login-password').value = _regData.password;
            }, 1000);
        } else {
            // Doctor: upload certification PDF
            await _uploadCertIfPresent();
            showToast('Doctor account & certification submitted for admin review.', 'info', 7000);
            // Return to login tab
            setTimeout(() => {
                const loginTab = document.querySelector('.auth-tab[data-target="tab-login"]');
                if (loginTab) loginTab.click();
            }, 1500);
        }

        // Reset both steps for a clean state
        _regData = {};
        document.getElementById('register-form')?.reset();
        showStep('details');

    } catch (err) {
        // Wrong OTP — stay on OTP screen, shake the input
        const otpInput = document.getElementById('reg-otp');
        if (otpInput) {
            otpInput.style.borderColor = 'var(--danger-border, #fca5a5)';
            otpInput.style.background  = 'var(--danger-bg, #fef2f2)';
            setTimeout(() => {
                otpInput.style.borderColor = '';
                otpInput.style.background  = '';
            }, 1800);
            otpInput.value = '';
            otpInput.focus();
        }
        showToast(err.message, 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = `<i class="fa-solid fa-check-circle"></i> Verify & Create Account`;
    }
}

// Upload PDF certification after doctor registration — no login required
async function _uploadCertIfPresent() {
    const certFile = _regData.certFile;
    if (!certFile) return;

    const certStatus = document.getElementById('cert-upload-status');

    try {
        if (certStatus) {
            certStatus.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Uploading certification…`;
            certStatus.style.color = 'var(--primary-600)';
        }

        // Use the sessionless endpoint — works even while account is pending approval
        const formData = new FormData();
        formData.append('file',     certFile);
        formData.append('email',    _regData.email);
        formData.append('password', _regData.password);

        const resp = await fetch('/api/auth/upload-certification-pending', {
            method: 'POST',
            body:   formData
            // No 'Content-Type' header — browser sets multipart boundary automatically
        });

        const data = await resp.json();

        if (resp.ok) {
            if (certStatus) {
                certStatus.innerHTML = `<i class="fa-solid fa-circle-check" style="color:var(--success-text);"></i>
                    <strong style="color:var(--success-text);"> Certification uploaded — admin will review it.</strong>`;
                certStatus.style.color = '';
            }
        } else {
            if (certStatus) {
                certStatus.innerHTML = `<i class="fa-solid fa-triangle-exclamation" style="color:var(--warning-text);"></i>
                    Certification upload failed: ${data.error || 'Unknown error'}. Please contact administrator.`;
                certStatus.style.color = '';
            }
            console.warn('Cert upload failed:', data);
        }
    } catch (err) {
        if (certStatus) {
            certStatus.innerHTML = `<i class="fa-solid fa-triangle-exclamation" style="color:var(--warning-text);"></i>
                Network error during upload. Please contact administrator.`;
        }
        console.warn('Cert upload error:', err);
    }
}


// --------------------------------------------------------------------------
// STRONG PASSWORD METHOD & REAL-TIME STRENGTH METER
// --------------------------------------------------------------------------
function validateStrongPassword(password) {
    if (!password || password.length < 8) {
        return { valid: false, message: 'Password must be at least 8 characters long.' };
    }
    if (!/[A-Z]/.test(password)) {
        return { valid: false, message: 'Password must contain at least one uppercase letter (A-Z).' };
    }
    if (!/[a-z]/.test(password)) {
        return { valid: false, message: 'Password must contain at least one lowercase letter (a-z).' };
    }
    if (!/\d/.test(password)) {
        return { valid: false, message: 'Password must contain at least one digit (0-9).' };
    }
    if (!/[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>/?]/.test(password)) {
        return { valid: false, message: 'Password must contain at least one special character (e.g. !@#$%^&*).' };
    }
    return { valid: true, message: '' };
}

function getPasswordScore(pass) {
    let score = 0;
    if (!pass) return { score: 0, length: false, upper: false, lower: false, digit: false, special: false };
    const length  = pass.length >= 8;
    const upper   = /[A-Z]/.test(pass);
    const lower   = /[a-z]/.test(pass);
    const digit   = /\d/.test(pass);
    const special = /[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>/?]/.test(pass);

    if (length) score++;
    if (upper) score++;
    if (lower) score++;
    if (digit) score++;
    if (special) score++;

    return { score, length, upper, lower, digit, special };
}

function checkPassStrength(pass) {
    const container = document.getElementById('pass-strength-container');
    const bar       = document.getElementById('pass-strength-bar');
    const label     = document.getElementById('pass-strength-label');
    if (!container || !bar || !label) return;

    if (!pass) {
        container.style.display = 'none';
        return;
    }
    container.style.display = 'block';

    const { score, length, upper, lower, digit, special } = getPasswordScore(pass);

    updateRuleIcon('rule-length', length, '8+ characters');
    updateRuleIcon('rule-upper', upper, '1 Uppercase (A-Z)');
    updateRuleIcon('rule-lower', lower, '1 Lowercase (a-z)');
    updateRuleIcon('rule-digit', digit, '1 Number (0-9)');
    updateRuleIcon('rule-special', special, '1 Special char (!@#$%^&*)');

    let pct = (score / 5) * 100;
    bar.style.width = pct + '%';

    if (score <= 2) {
        bar.style.background = '#ef4444';
        label.textContent = 'Password Strength: Weak';
        label.style.color = '#dc2626';
    } else if (score <= 4) {
        bar.style.background = '#f59e0b';
        label.textContent = 'Password Strength: Medium';
        label.style.color = '#d97706';
    } else {
        bar.style.background = '#10b981';
        label.textContent = 'Password Strength: Strong ✓';
        label.style.color = '#059669';
    }
}

function updateRuleIcon(id, valid, text) {
    const el = document.getElementById(id);
    if (!el) return;
    if (valid) {
        el.innerHTML = `<i class="fa-solid fa-circle-check" style="color:#10b981;"></i> ${text}`;
        el.style.color = '#059669';
    } else {
        el.innerHTML = `<i class="fa-solid fa-circle-xmark" style="color:#ef4444;"></i> ${text}`;
        el.style.color = 'var(--slate-500)';
    }
}

function checkForgotPassStrength(pass) {
    const container = document.getElementById('forgot-pass-strength');
    const bar       = document.getElementById('forgot-pass-bar');
    const label     = document.getElementById('forgot-pass-label');
    if (!container || !bar || !label) return;

    if (!pass) {
        container.style.display = 'none';
        return;
    }
    container.style.display = 'block';

    const { score } = getPasswordScore(pass);
    let pct = (score / 5) * 100;
    bar.style.width = pct + '%';

    if (score <= 2) {
        bar.style.background = '#ef4444';
        label.textContent = 'Password Strength: Weak';
        label.style.color = '#dc2626';
    } else if (score <= 4) {
        bar.style.background = '#f59e0b';
        label.textContent = 'Password Strength: Medium';
        label.style.color = '#d97706';
    } else {
        bar.style.background = '#10b981';
        label.textContent = 'Password Strength: Strong ✓';
        label.style.color = '#059669';
    }
}

// --------------------------------------------------------------------------
// FORGOT PASSWORD MODAL & API HANDLERS
// --------------------------------------------------------------------------
function openForgotPasswordModal(e) {
    if (e) e.preventDefault();
    const modal = document.getElementById('forgot-password-modal');
    if (!modal) return;
    const loginEmail = document.getElementById('login-email')?.value.trim() || '';
    const forgotEmail = document.getElementById('forgot-email');
    if (forgotEmail && loginEmail) forgotEmail.value = loginEmail;
    showForgotStep(1);
    modal.style.display = 'flex';
}

function closeForgotPasswordModal() {
    const modal = document.getElementById('forgot-password-modal');
    if (modal) modal.style.display = 'none';
}

function showForgotStep(step) {
    const s1 = document.getElementById('forgot-step-1');
    const s2 = document.getElementById('forgot-step-2');
    if (step === 2) {
        if (s1) s1.style.display = 'none';
        if (s2) s2.style.display = 'block';
    } else {
        if (s1) s1.style.display = 'block';
        if (s2) s2.style.display = 'none';
    }
}

async function handleSendForgotOtp() {
    const email = (document.getElementById('forgot-email')?.value || '').trim();
    const btn   = document.getElementById('btn-forgot-send-otp');

    if (!email) {
        showToast('Please enter your registered email address.', 'warning');
        return;
    }

    try {
        if (btn) {
            btn.disabled = true;
            btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Sending code…`;
        }

        const res = await API.request('/api/auth/forgot-password/send-otp', {
            method: 'POST',
            body: JSON.stringify({ email })
        });

        const sentEmailEl = document.getElementById('forgot-sent-email');
        if (sentEmailEl) sentEmailEl.textContent = email;

        showForgotStep(2);
        showToast(res.message || 'Reset code sent to your email.', 'success', 5000);
    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = `Send Reset Code <i class="fa-solid fa-paper-plane"></i>`;
        }
    }
}

async function handleResetPassword() {
    const email   = (document.getElementById('forgot-email')?.value || '').trim();
    const otp     = (document.getElementById('forgot-otp')?.value || '').trim();
    const newPass = document.getElementById('forgot-new-password')?.value || '';
    const confirm = document.getElementById('forgot-confirm-password')?.value || '';
    const btn     = document.getElementById('btn-forgot-reset');

    if (!otp || otp.length < 6) {
        showToast('Please enter the full 6-digit OTP code.', 'warning');
        return;
    }
    if (!newPass) {
        showToast('Please enter your new password.', 'warning');
        return;
    }
    if (newPass !== confirm) {
        showToast('New passwords do not match.', 'warning');
        return;
    }

    const val = validateStrongPassword(newPass);
    if (!val.valid) {
        showToast(val.message, 'warning');
        return;
    }

    try {
        if (btn) {
            btn.disabled = true;
            btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Resetting password…`;
        }

        const res = await API.request('/api/auth/forgot-password/reset', {
            method: 'POST',
            body: JSON.stringify({ email, otp, new_password: newPass })
        });

        showToast(res.message || 'Password reset successfully!', 'success', 5000);
        closeForgotPasswordModal();

        const loginEmail = document.getElementById('login-email');
        const loginPass  = document.getElementById('login-password');
        if (loginEmail) loginEmail.value = email;
        if (loginPass)  loginPass.value = newPass;

    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = `Reset Password <i class="fa-solid fa-check-circle"></i>`;
        }
    }
}
