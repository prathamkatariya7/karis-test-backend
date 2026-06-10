/**
 * K-ARIS Test Backend — Dashboard JavaScript
 * Controls simulator state and displays live telemetry via polling.
 */

const API = '';  // Same origin

// ── Simulator Mode ───────────────────────────────────────────────────

async function setMode(mode) {
    try {
        const res = await fetch(`${API}/admin/api/mode/${mode}`, { method: 'POST' });
        const data = await res.json();
        if (data.success) {
            document.getElementById('currentMode').textContent = mode;
            // Update button states
            document.querySelectorAll('.mode-btn').forEach(btn => btn.classList.remove('active'));
            event.target.closest('.mode-btn').classList.add('active');
        }
    } catch (e) {
        console.error('Mode change failed:', e);
    }
}

// ── Slider Updates ───────────────────────────────────────────────────

let updateTimeout = null;

function updateSlider(field, value) {
    // Update displayed value
    const valEl = document.getElementById(field + 'Val');
    if (valEl) valEl.textContent = value;

    // Debounce API call
    clearTimeout(updateTimeout);
    updateTimeout = setTimeout(() => {
        const body = {};
        body[field] = parseFloat(value);
        sendUpdate(body);
    }, 100);
}

function updateDriveMode(value) {
    sendUpdate({ drive_mode: parseInt(value) });
}

// ── Control Toggles ──────────────────────────────────────────────────

function toggleControl(name, checked) {
    const body = {};
    body[name] = checked;
    sendUpdate(body);
}

// ── BMS Fault Flags ──────────────────────────────────────────────────

function setBmsFault(flag, active) {
    // BMS faults are sent as direct state updates
    // The simulator state key matches the flag name
    fetch(`${API}/admin/api/update`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ [flag.toLowerCase()]: active ? 1 : 0 }),
    }).catch(console.error);
}

// ── Send Update ──────────────────────────────────────────────────────

async function sendUpdate(body) {
    try {
        await fetch(`${API}/admin/api/update`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
        });
    } catch (e) {
        console.error('Update failed:', e);
    }
}

// ── Alert Injection ──────────────────────────────────────────────────

async function injectAlert() {
    const alertType = document.getElementById('alertType').value;
    const severity = document.getElementById('alertSeverity').value;

    try {
        const res = await fetch(`${API}/admin/api/alert`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ alert_type: alertType, severity: severity }),
        });
        const data = await res.json();
        if (data.success) {
            const log = document.getElementById('alertLog');
            const time = new Date().toLocaleTimeString();
            log.innerHTML = `<div>[${time}] ✅ ${severity} ${alertType} pushed</div>` + log.innerHTML;
        }
    } catch (e) {
        console.error('Alert injection failed:', e);
    }
}

// ── Fault Injection ──────────────────────────────────────────────────

async function injectFault(code, title) {
    try {
        const res = await fetch(`${API}/admin/api/fault`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ code: code, title: title, severity: 'CRITICAL', category: 'df1' }),
        });
        const data = await res.json();
        if (data.success) {
            const log = document.getElementById('alertLog');
            const time = new Date().toLocaleTimeString();
            log.innerHTML = `<div>[${time}] 🔧 Fault ${code} injected</div>` + log.innerHTML;
        }
    } catch (e) {
        console.error('Fault injection failed:', e);
    }
}

// ── Telemetry Polling ────────────────────────────────────────────────

const MODE_NAMES = { 1: 'DRIVE', 2: 'SPORTS', 3: 'BOOST', 4: 'PARK' };

async function pollState() {
    try {
        const res = await fetch(`${API}/admin/api/state`);
        const data = await res.json();

        // Update client count
        document.getElementById('wsCount').textContent = data.connected_clients || 0;

        // Update mode display
        document.getElementById('currentMode').textContent = data.mode || 'unknown';

        // Update telemetry display
        const s = data.state;
        if (s) {
            updateTelem('t_speed', s.VS);
            updateTelem('t_soc', s.SOC);
            updateTelem('t_dte', s.DTE);
            updateTelem('t_rpm', s.RPM);
            updateTelem('t_mt', s.MT);
            updateTelem('t_ct', s.CT);
            updateTelem('t_pv', s.PV);
            updateTelem('t_pc', s.PC);
            updateTelem('t_bt', s.BT);
            updateTelem('t_od', Math.round(s.OD));
            updateTelem('t_lat', s.lat?.toFixed(4));
            updateTelem('t_lng', s.lng?.toFixed(4));
            updateTelem('t_ft', s.front_tyre);
            updateTelem('t_rt', s.rear_tyre);
            updateTelem('t_tcp', s.TCP);
            updateTelem('t_vm', MODE_NAMES[s.VM] || s.VM);
        }
    } catch (e) {
        // Server might be down
    }
}

function updateTelem(id, value) {
    const el = document.getElementById(id);
    if (!el) return;
    const newVal = String(value ?? '—');
    if (el.textContent !== newVal) {
        el.textContent = newVal;
        // Flash animation
        const card = el.closest('.telem-card');
        if (card) {
            card.classList.add('updated');
            setTimeout(() => card.classList.remove('updated'), 500);
        }
    }
}

// ── Poll every 500ms ─────────────────────────────────────────────────
setInterval(pollState, 500);
pollState();
