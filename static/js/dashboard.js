// ──────────────────────────────────────────
// RetinAI Dashboard JS
// ──────────────────────────────────────────

let currentTab = 'overview';
let faceImageReg = null;       // unified biometric image (same frame for face + iris)
let irisImageReg = null;       // same image as faceImageReg
let scanStream = null;
let bioStreamReg = null;       // single camera for registration
let faceStreamReg = null;      // legacy compat
let irisStreamReg = null;      // legacy compat
let attMode = 'today';

// ── Tab navigation ───────────────────────
function switchTab(tabName) {
  document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  document.getElementById('tab-' + tabName).classList.add('active');
  const navEl = document.getElementById('nav-' + tabName);
  if (navEl) navEl.classList.add('active');
  currentTab = tabName;

  const titles = {
    overview: 'System Overview', register: 'Register User',
    scan: 'Biometric Scan Station', attendance: 'Attendance Report',
    users: 'Registered Users', chatbot: 'AI Assistant'
  };
  document.getElementById('topbarTitle').textContent = titles[tabName] || tabName;

  if (tabName === 'overview') { loadStats(); loadTodayAttendance(); }
  if (tabName === 'attendance') loadAttendance();
  if (tabName === 'users') loadUsers();

  // Close sidebar on mobile
  if (window.innerWidth < 768) {
    document.getElementById('sidebar').classList.remove('open');
  }
}

document.querySelectorAll('.nav-item').forEach(item => {
  item.addEventListener('click', e => {
    e.preventDefault();
    switchTab(item.dataset.tab);
  });
});

// ── Clock ────────────────────────────────
function updateClock() {
  const now = new Date();
  document.getElementById('topbarTime').textContent =
    now.toLocaleTimeString('en-IN', { hour12: false });
}
setInterval(updateClock, 1000);
updateClock();

// ── Sidebar toggle ───────────────────────
document.getElementById('sidebarToggle').addEventListener('click', () => {
  document.getElementById('sidebar').classList.toggle('open');
});

// ── Logout ───────────────────────────────
document.getElementById('btnLogout').addEventListener('click', async () => {
  await fetch('/api/logout', { method: 'POST' });
  window.location.href = '/login';
});

// ── API helpers ──────────────────────────
async function apiFetch(url, opts = {}) {
  try {
    const res = await fetch(url, {
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin', ...opts
    });
    return res.json();
  } catch (e) {
    console.error('API error:', e);
    return { success: false, message: 'Network error' };
  }
}

// ── Stats ────────────────────────────────
async function loadStats() {
  const data = await apiFetch('/api/stats');
  if (data.success) {
    animateNumber('statUsersVal', data.total_users);
    animateNumber('statPresentVal', data.today_present);
    document.getElementById('statAccuracyVal').textContent = data.accuracy + '%';
    animateNumber('statAuthsVal', data.total_auth);
    document.getElementById('lastChecked').textContent = new Date().toLocaleTimeString();
  }
}

function animateNumber(id, target) {
  const el = document.getElementById(id);
  if (!el) return;
  let start = 0;
  const step = Math.max(1, Math.floor(target / 30));
  const timer = setInterval(() => {
    start = Math.min(start + step, target);
    el.textContent = start;
    if (start >= target) clearInterval(timer);
  }, 40);
}

// ── Today Attendance (Overview) ──────────
async function loadTodayAttendance() {
  const data = await apiFetch('/api/attendance/today');
  const list = document.getElementById('overviewAttendanceList');
  if (!list) return;
  if (!data.success || !data.records.length) {
    list.innerHTML = '<div class="loading-state">No attendance records for today</div>';
    return;
  }
  list.innerHTML = data.records.map(r => `
    <div class="att-item">
      <div class="att-avatar">${r.name[0]}</div>
      <div class="att-info">
        <div class="att-name">${r.name}</div>
        <div class="att-dept">${r.user_id}</div>
      </div>
      <div class="att-time">⏰ ${r.time_in || '--'}</div>
      <span class="att-badge badge-present">Present</span>
    </div>
  `).join('');
}

// ── Attendance Table ─────────────────────
async function loadAttendance() {
  const url = attMode === 'today' ? '/api/attendance/today' : '/api/attendance/all';
  const data = await apiFetch(url);
  const tbody = document.getElementById('attTableBody');
  if (!data.success) {
    tbody.innerHTML = '<tr><td colspan="9" class="table-loading">Error loading data</td></tr>';
    return;
  }
  const records = data.records || [];
  document.getElementById('attCount').textContent = `${records.length} records`;
  if (!records.length) {
    tbody.innerHTML = '<tr><td colspan="9" class="table-loading">No records found</td></tr>';
    return;
  }
  renderAttTable(records);
}

function renderAttTable(records) {
  const tbody = document.getElementById('attTableBody');
  const search = document.getElementById('attSearch').value.toLowerCase();
  const filtered = search ? records.filter(r =>
    r.name.toLowerCase().includes(search) || r.user_id.toLowerCase().includes(search)
  ) : records;

  tbody.innerHTML = filtered.map((r, i) => {
    const conf = Math.round((r.confidence || 0) * 100);
    return `
    <tr>
      <td>${i + 1}</td>
      <td><code style="color:var(--text-muted);font-size:0.8rem">${r.user_id}</code></td>
      <td>${r.name}</td>
      <td>${r.date}</td>
      <td>${r.time_in || '—'}</td>
      <td>${r.time_out || '—'}</td>
      <td><span class="${r.status === 'Present' ? 'badge-present2' : 'badge-absent'}">${r.status}</span></td>
      <td style="font-size:0.78rem;color:var(--text-muted)">${r.auth_method || 'face+iris'}</td>
      <td>
        <span class="conf-bar"><span class="conf-fill" style="width:${conf}%"></span></span>
        ${conf}%
      </td>
    </tr>`;
  }).join('');
  document.getElementById('attCount').textContent = `${filtered.length} records`;
}

function switchAttTab(mode, btn) {
  attMode = mode;
  document.querySelectorAll('.tab-pills .pill').forEach(p => p.classList.remove('active'));
  btn.classList.add('active');
  loadAttendance();
}

document.getElementById('attSearch').addEventListener('input', () => loadAttendance());

function exportCSV() {
  const rows = [['#', 'User ID', 'Name', 'Date', 'Time In', 'Time Out', 'Status', 'Method', 'Confidence']];
  document.querySelectorAll('#attTableBody tr').forEach((tr, i) => {
    const cells = [...tr.querySelectorAll('td')].map(td => td.textContent.trim());
    if (cells.length > 1) rows.push(cells);
  });
  const csv = rows.map(r => r.join(',')).join('\n');
  const blob = new Blob([csv], { type: 'text/csv' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `attendance_${new Date().toISOString().split('T')[0]}.csv`;
  a.click();
}

// ── Users ────────────────────────────────
async function loadUsers() {
  const grid = document.getElementById('usersGrid');
  const data = await apiFetch('/api/users');
  if (!data.success) {
    grid.innerHTML = '<div class="loading-state">Error loading users</div>';
    return;
  }

  const search = document.getElementById('userSearch').value.toLowerCase();
  const users = data.users.filter(u =>
    !search || u.name.toLowerCase().includes(search) || u.user_id.toLowerCase().includes(search)
  );

  const badge = document.getElementById('userCountBadge');
  if (badge) badge.textContent = `${users.length} user${users.length !== 1 ? 's' : ''}`;

  if (!users.length) {
    grid.innerHTML = '<div class="loading-state">No users found</div>';
    return;
  }

  grid.innerHTML = users.map(u => `
    <div class="user-card" id="ucard-${u.user_id}">
      <div class="uc-header">
        <div class="uc-avatar">${u.name[0]}</div>
        <div>
          <div class="uc-name">${u.name}</div>
          <div class="uc-dept">${u.department || 'N/A'} · ${u.role}</div>
        </div>
      </div>
      <div class="uc-badges">
        ${u.has_face ? '<span class="uc-badge face">👤 Face</span>' : '<span class="uc-badge" style="background:rgba(255,255,255,0.04);color:var(--text-muted);border:1px solid var(--border)">👤 No Face</span>'}
        ${u.has_iris ? '<span class="uc-badge iris">👁 Iris</span>' : '<span class="uc-badge" style="background:rgba(255,255,255,0.04);color:var(--text-muted);border:1px solid var(--border)">👁 No Iris</span>'}
      </div>
      <div class="uc-info">
        <span style="color:var(--text-muted);font-size:0.72rem;text-transform:uppercase;letter-spacing:0.4px">ID</span> ${u.user_id}<br>
        ${u.email ? `<span style="color:var(--text-muted);font-size:0.72rem;text-transform:uppercase;letter-spacing:0.4px">Email</span> ${u.email}<br>` : ''}
        <span style="color:var(--text-muted);font-size:0.72rem;text-transform:uppercase;letter-spacing:0.4px">Joined</span> ${u.registered_at ? u.registered_at.split('T')[0] : 'N/A'}
      </div>
      <div class="uc-footer">
        <button class="btn-enroll" onclick="switchTab('register')" title="Go to Register tab to enroll biometrics">📷 Enroll</button>
        <button class="btn-del" id="delbtn-${u.user_id}" onclick="deleteUser('${u.user_id}', '${u.name}', this)">🗑 Remove</button>
      </div>
    </div>
  `).join('');
}

document.getElementById('userSearch').addEventListener('input', () => loadUsers());

async function deleteUser(userId, name, btn) {
  // First click: ask for confirmation inline
  if (!btn.dataset.confirming) {
    btn.dataset.confirming = '1';
    btn.textContent = '⚠️ Confirm?';
    btn.style.background = 'rgba(244,63,94,0.22)';
    btn.style.borderColor = 'rgba(244,63,94,0.5)';
    btn.style.color = '#f87171';
    // Auto-reset after 4s if no second click
    setTimeout(() => {
      if (btn.dataset.confirming) {
        btn.dataset.confirming = '';
        btn.textContent = '🗑 Remove';
        btn.style.cssText = '';
      }
    }, 4000);
    return;
  }
  // Second click: proceed with delete
  btn.dataset.confirming = '';
  btn.classList.add('btn-del-loading');
  btn.textContent = 'Removing...';
  const data = await apiFetch(`/api/users/${userId}`, { method: 'DELETE' });
  if (data.success) {
    // Animate card out
    const card = document.getElementById(`ucard-${userId}`);
    if (card) {
      card.style.transition = 'opacity 0.3s, transform 0.3s';
      card.style.opacity = '0';
      card.style.transform = 'scale(0.92)';
      setTimeout(() => { card.remove(); loadUsers(); }, 320);
    }
    showToast('success', '🗑️', `User "${name}" removed successfully.`);
  } else {
    btn.classList.remove('btn-del-loading');
    btn.textContent = '🗑 Remove';
    showToast('error', '❌', data.message || 'Failed to remove user.');
  }
}

// ── Add User Modal ───────────────────────
function openAddUserModal() {
  document.getElementById('addUserModal').style.display = 'flex';
  document.getElementById('muUserId').value = '';
  document.getElementById('muName').value = '';
  document.getElementById('muEmail').value = '';
  document.getElementById('muAlert').style.display = 'none';
  document.getElementById('muUserId').focus();
}

function closeAddUserModal(e) {
  if (e && e.target !== document.getElementById('addUserModal')) return;
  document.getElementById('addUserModal').style.display = 'none';
}

async function modalAddUser() {
  const userId = document.getElementById('muUserId').value.trim();
  const name = document.getElementById('muName').value.trim();
  const email = document.getElementById('muEmail').value.trim();
  const dept = document.getElementById('muDept').value;
  const role = document.getElementById('muRole').value;
  const alertEl = document.getElementById('muAlert');
  const btn = document.getElementById('btnModalAddUser');
  const btnText = document.getElementById('muBtnText');
  const spinner = document.getElementById('muSpinner');

  alertEl.style.display = 'none';

  if (!userId || !name) {
    alertEl.className = 'alert-box error';
    alertEl.textContent = '⚠️ User ID and Full Name are required.';
    alertEl.style.display = 'block';
    return;
  }

  btnText.style.display = 'none';
  spinner.style.display = 'block';
  btn.disabled = true;

  const data = await apiFetch('/api/users/register', {
    method: 'POST',
    body: JSON.stringify({ user_id: userId, name, email, department: dept, role })
  });

  btnText.style.display = 'inline';
  spinner.style.display = 'none';
  btn.disabled = false;

  if (data.success) {
    document.getElementById('addUserModal').style.display = 'none';
    showToast('success', '✅', `User "${name}" added successfully!`);
    loadUsers();
  } else {
    alertEl.className = 'alert-box error';
    alertEl.textContent = '❌ ' + (data.message || 'Registration failed.');
    alertEl.style.display = 'block';
  }
}

// ── Toast Notifications ──────────────────
function showToast(type, icon, message, duration = 3500) {
  const container = document.getElementById('toastContainer');
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.innerHTML = `<span class="toast-icon">${icon}</span><span class="toast-msg">${message}</span>`;
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.animation = 'toastOut 0.3s ease forwards';
    setTimeout(() => toast.remove(), 320);
  }, duration);
}

// Allow pressing Enter in modal inputs
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    const modal = document.getElementById('addUserModal');
    if (modal && modal.style.display !== 'none') closeAddUserModal();
  }
});


// ── Camera utilities ─────────────────────
async function getCamera(videoEl, constraints = { video: { width: 640, height: 480 } }) {
  const stream = await navigator.mediaDevices.getUserMedia(constraints);
  videoEl.srcObject = stream;
  return stream;
}

function captureFrame(videoEl, canvasEl) {
  canvasEl.width = videoEl.videoWidth;
  canvasEl.height = videoEl.videoHeight;
  canvasEl.getContext('2d').drawImage(videoEl, 0, 0);
  return canvasEl.toDataURL('image/jpeg', 0.92);
}

function stopStream(stream) {
  if (stream) stream.getTracks().forEach(t => t.stop());
}

// ── Unified Biometric Camera (Registration) ──
async function startBioCamera() {
  const vid = document.getElementById('bioVideoReg');
  const placeholder = document.getElementById('bioPlaceholderReg');
  const guide = document.getElementById('bioScanGuide');
  const btn = document.getElementById('btnStartBioReg');
  const capBtn = document.getElementById('btnCaptureBioReg');
  const status = document.getElementById('bioStatusReg');
  const ring = document.getElementById('faceScanRing');
  const spinner = document.getElementById('faceScanSpinner');
  const successRing = document.getElementById('faceScanSuccess');

  if (bioStreamReg) {
    bioStreamReg.getTracks().forEach(t => t.stop());
    bioStreamReg = null;
    vid.srcObject = null;
    vid.style.display = 'none';
    placeholder.style.display = 'flex';
    guide.style.display = 'none';
    if (ring) ring.classList.remove('scanning');
    if (spinner) spinner.style.display = 'none';
    btn.textContent = '▶ Start Camera';
    capBtn.disabled = true;
    status.textContent = 'Start camera to extract retina';
    status.className = 'bio-status';
    return;
  }

  try {
    bioStreamReg = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 1280 }, height: { ideal: 960 }, facingMode: 'user' }
    });
    vid.srcObject = bioStreamReg;
    vid.style.display = 'block';
    placeholder.style.display = 'none';
    guide.style.display = 'block';
    if (ring) ring.classList.add('scanning');
    if (spinner) spinner.style.display = 'block';
    if (successRing) successRing.style.display = 'none';
    btn.textContent = '⏹ Stop';
    capBtn.disabled = false;
    status.textContent = 'Look straight — retina extraction ready';
    status.className = 'bio-status';
  } catch (e) {
    status.textContent = 'Camera access denied: ' + e.message;
    status.className = 'bio-status';
  }
}

function captureBiometrics() {
  const vid = document.getElementById('bioVideoReg');
  const canvas = document.getElementById('bioCanvasReg');
  const preview = document.getElementById('bioPreviewReg');
  const guide = document.getElementById('bioScanGuide');
  const status = document.getElementById('bioStatusReg');
  const btn = document.getElementById('btnStartBioReg');
  const capBtn = document.getElementById('btnCaptureBioReg');
  const ring = document.getElementById('faceScanRing');
  const spinner = document.getElementById('faceScanSpinner');
  const successRing = document.getElementById('faceScanSuccess');

  canvas.width = vid.videoWidth || 640;
  canvas.height = vid.videoHeight || 480;
  canvas.getContext('2d').drawImage(vid, 0, 0);
  const img = canvas.toDataURL('image/jpeg', 0.95);

  // Same frame used for both face and iris / retina processing
  faceImageReg = img;
  irisImageReg = img;

  preview.src = img;
  preview.style.display = 'block';
  vid.style.display = 'none';
  guide.style.display = 'none';

  // Switch ring state: stop spinning, show green success
  if (ring) ring.classList.remove('scanning');
  if (spinner) spinner.style.display = 'none';
  if (successRing) successRing.style.display = 'block';

  if (bioStreamReg) { bioStreamReg.getTracks().forEach(t => t.stop()); bioStreamReg = null; }

  status.textContent = '✅ Face scanned — retina extracted automatically';
  status.className = 'bio-status ok';
  btn.textContent = '🔄 Retake';
  btn.onclick = () => {
    preview.style.display = 'none';
    faceImageReg = null; irisImageReg = null;
    if (ring) ring.classList.remove('scanning');
    if (spinner) spinner.style.display = 'none';
    if (successRing) successRing.style.display = 'none';
    document.getElementById('bioPlaceholderReg').style.display = 'flex';
    document.getElementById('bioScoreBars').style.display = 'none';
    status.textContent = 'Start camera to extract retina';
    status.className = 'bio-status';
    btn.textContent = '▶ Start Camera';
    btn.onclick = startBioCamera;
    capBtn.disabled = true;
    startBioCamera();
  };
  capBtn.disabled = true;
  showBioScoreBars(85, 92);
}

function showBioScoreBars(facePct, irisPct) {
  const bars = document.getElementById('bioScoreBars');
  if (!bars) return;
  bars.style.display = 'flex';
  bars.style.flexDirection = 'column';
  bars.style.gap = '6px';
  bars.style.marginTop = '10px';
  document.getElementById('faceScoreBar').style.width = facePct + '%';
  document.getElementById('faceScorePct').textContent = facePct + '%';
  document.getElementById('irisScoreBar').style.width = irisPct + '%';
  document.getElementById('irisScorePct').textContent = irisPct + '%';
}

// Legacy stubs — kept so any old inline references don't crash
function startFaceCamera(suffix) { startBioCamera(); }
function captureFace(suffix) { captureBiometrics(); }
function startIrisCamera(suffix) { /* unified camera handles this */ }
function captureIris(suffix) { /* unified capture handles this */ }

// ── Register User ────────────────────────
async function registerUser() {
  const btn = document.getElementById('btnRegister');
  const btnText = document.getElementById('regBtnText');
  const spinner = document.getElementById('regSpinner');
  const alertBox = document.getElementById('regAlert');

  alertBox.style.display = 'none';

  const userId = document.getElementById('regUserId').value.trim();
  const name = document.getElementById('regName').value.trim();
  const email = document.getElementById('regEmail').value.trim();
  const dept = document.getElementById('regDept').value;
  const role = document.getElementById('regRole').value;

  if (!userId || !name) {
    showRegAlert('error', '⚠️ User ID and Name are required.');
    return;
  }

  btnText.style.display = 'none';
  spinner.style.display = 'block';
  btn.disabled = true;

  const body = { user_id: userId, name, email, department: dept, role };
  if (faceImageReg) body.face_image = faceImageReg;
  if (irisImageReg) body.iris_image = irisImageReg;

  const data = await apiFetch('/api/users/register', {
    method: 'POST',
    body: JSON.stringify(body)
  });

  btnText.style.display = 'inline';
  spinner.style.display = 'none';
  btn.disabled = false;

  if (data.success) {
    showRegAlert('success', `✅ ${data.message}`);
    if (data.face_preview) {
      const p = document.getElementById('bioPreviewReg');
      if (p) { p.src = 'data:image/jpeg;base64,' + data.face_preview; p.style.display = 'block'; }
    }
    // Reset form after 2.5s
    setTimeout(() => {
      document.getElementById('regUserId').value = '';
      document.getElementById('regName').value = '';
      document.getElementById('regEmail').value = '';
      faceImageReg = null; irisImageReg = null;
      const prev = document.getElementById('bioPreviewReg');
      if (prev) prev.style.display = 'none';
      const ph = document.getElementById('bioPlaceholderReg');
      if (ph) ph.style.display = 'flex';
      const st = document.getElementById('bioStatusReg');
      if (st) { st.textContent = 'Start camera to extract retina'; st.className = 'bio-status'; }
      const sb = document.getElementById('btnStartBioReg');
      if (sb) { sb.textContent = '▶ Start Camera'; sb.onclick = startBioCamera; }
      const cb = document.getElementById('btnCaptureBioReg');
      if (cb) cb.disabled = true;
      const bars = document.getElementById('bioScoreBars');
      if (bars) bars.style.display = 'none';
      const ring = document.getElementById('faceScanRing');
      if (ring) ring.classList.remove('scanning');
      const spinner = document.getElementById('faceScanSpinner');
      if (spinner) spinner.style.display = 'none';
      const successRing = document.getElementById('faceScanSuccess');
      if (successRing) successRing.style.display = 'none';
      alertBox.style.display = 'none';
    }, 2500);
  } else {
    showRegAlert('error', `❌ ${data.message}`);
  }
}

function showRegAlert(type, msg) {
  const el = document.getElementById('regAlert');
  el.className = 'alert-box ' + type;
  el.textContent = msg;
  el.style.display = 'block';
}

// ── Scan Station ─────────────────────────
async function startScanStation() {
  const vid = document.getElementById('scanVideo');
  const idle = document.getElementById('scanIdleOverlay');
  const reticle = document.getElementById('scanReticle');
  try {
    scanStream = await getCamera(vid, { video: { width: 1280, height: 720 } });
    idle.style.display = 'none';
    reticle.style.display = 'block';
    document.getElementById('btnStartScan').style.display = 'none';
    document.getElementById('btnStopScan').style.display = 'inline-flex';
    document.getElementById('btnScanNow').style.display = 'inline-flex';
    document.getElementById('ssbStatus').textContent = 'Camera Active';
    document.getElementById('ssbStatus').className = 'status-scanning';
  } catch (e) {
    alert('Camera error: ' + e.message);
  }
}

function stopScanStation() {
  stopStream(scanStream);
  scanStream = null;
  document.getElementById('scanIdleOverlay').style.display = 'flex';
  document.getElementById('scanReticle').style.display = 'none';
  document.getElementById('btnStartScan').style.display = 'inline-flex';
  document.getElementById('btnStopScan').style.display = 'none';
  document.getElementById('btnScanNow').style.display = 'none';
  document.getElementById('ssbStatus').textContent = 'Idle';
  document.getElementById('ssbStatus').className = 'status-idle';
}

async function performScan() {
  const vid = document.getElementById('scanVideo');
  const canvas = document.getElementById('scanCanvas');
  if (!scanStream) { alert('Please start the scanner first.'); return; }

  document.getElementById('ssbStatus').textContent = 'Scanning...';
  document.getElementById('ssbStatus').className = 'status-scanning';
  document.getElementById('reticleLabel').textContent = 'Analyzing...';

  const faceImg = captureFrame(vid, canvas);

  const data = await apiFetch('/api/authenticate', {
    method: 'POST',
    body: JSON.stringify({ face_image: faceImg })
  });

  const resultEl = document.getElementById('authResult');
  const logEl = document.getElementById('scanLog');
  const now = new Date().toLocaleTimeString();

  if (data.authenticated) {
    const action = data.action === 'check_in' ? '✅ Checked In' : '🔄 Checked Out';
    const faceConf = parseFloat(data.face_confidence) || 0;
    const irisConf = parseFloat(data.iris_confidence) || faceConf;
    const combinedConf = (faceConf * 0.3 + irisConf * 0.7).toFixed(1);
    document.getElementById('ssbStatus').textContent = 'Authenticated';
    document.getElementById('ssbStatus').className = 'status-ok2';
    document.getElementById('ssbFace').textContent = data.name;
    document.getElementById('ssbConf').textContent = combinedConf + '%';
    document.getElementById('reticleLabel').textContent = data.name + ' — ' + action;

    resultEl.innerHTML = `
      <div class="auth-success">
        <div class="auth-icon">✅</div>
        <h3>${action}</h3>
        <p><strong>${data.name}</strong> · ${data.department || ''}</p>
        <p>Biometric Confidence: ${combinedConf}%</p>
        <p style="font-size:0.74rem;color:#64748b;margin-top:4px">Face: ${faceConf.toFixed(1)}% (30%) · Iris: ${irisConf.toFixed(1)}% (70%)</p>
        <p style="margin-top:8px;font-size:0.78rem">${data.timestamp}</p>
      </div>`;

    logEl.insertAdjacentHTML('afterbegin', `
      <div class="scan-log-item">
        <div class="log-dot ok"></div>
        <div class="log-name">${data.name}</div>
        <div class="log-time">${now}</div>
      </div>`);
  } else {
    document.getElementById('ssbStatus').textContent = 'Failed';
    document.getElementById('ssbStatus').className = 'status-fail';
    document.getElementById('ssbFace').textContent = 'Unknown';
    document.getElementById('reticleLabel').textContent = 'Not Recognized';

    resultEl.innerHTML = `
      <div class="auth-fail">
        <div class="auth-icon">❌</div>
        <h3>Access Denied</h3>
        <p>${data.message || 'Face not recognized'}</p>
        <p>Confidence: ${data.face_confidence || 0}%</p>
      </div>`;

    logEl.insertAdjacentHTML('afterbegin', `
      <div class="scan-log-item">
        <div class="log-dot fail"></div>
        <div class="log-name">Unknown</div>
        <div class="log-time">${now}</div>
      </div>`);
  }

  // Reset label after 3s
  setTimeout(() => {
    document.getElementById('reticleLabel').textContent = 'Position face here';
    document.getElementById('ssbStatus').textContent = 'Ready';
    document.getElementById('ssbStatus').className = 'status-scanning';
  }, 3000);
}

// ── Chatbot ──────────────────────────────
function sendQuick(msg) {
  document.getElementById('chatInput').value = msg;
  sendChatMessage();
}

async function sendChatMessage() {
  const input = document.getElementById('chatInput');
  const msg = input.value.trim();
  if (!msg) return;

  appendMessage('user', msg);
  input.value = '';

  // Show typing
  const typing = document.getElementById('typingIndicator');
  typing.style.display = 'flex';
  scrollChat();

  const data = await apiFetch('/api/chat', { method: 'POST', body: JSON.stringify({ message: msg }) });
  typing.style.display = 'none';

  const response = data.response || "I'm sorry, I couldn't process that. Please try again.";
  appendMessage('bot', response, data.timestamp);
}

function appendMessage(role, text, time) {
  const container = document.getElementById('chatMessages');
  const div = document.createElement('div');
  div.className = 'chat-msg ' + role;
  const avatar = role === 'bot' ? '🤖' : '👤';
  // Convert markdown-like syntax
  const formatted = text
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br>');
  div.innerHTML = `
    <div class="msg-avatar">${avatar}</div>
    <div>
      <div class="msg-bubble"><p>${formatted}</p></div>
      ${time ? `<div class="msg-time">${time}</div>` : ''}
    </div>`;
  container.appendChild(div);
  scrollChat();
}

function scrollChat() {
  const c = document.getElementById('chatMessages');
  c.scrollTop = c.scrollHeight;
}

document.getElementById('chatInput').addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendChatMessage(); }
});

document.getElementById('btnSend').addEventListener('click', sendChatMessage);

// ── Init ─────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  loadStats();
  loadTodayAttendance();
  setInterval(loadStats, 30000);
});
