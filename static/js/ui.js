/**
 * ui.js — Mimicon UI State Management
 * Handles sidebar nav, toasts, processing overlay, and pipeline steps.
 */

// ─── Theme Toggle ───────────────────────────────────────────
let isDark = true;
function toggleTheme() {
    isDark = !isDark;
    const app = document.getElementById('app');
    app.classList.toggle('dark', isDark);
    app.classList.toggle('light', !isDark);
}

// ─── Sidebar Navigation ────────────────────────────────────
function sw(el) {
    document.querySelectorAll('.ni').forEach(n => n.classList.remove('on'));
    document.querySelectorAll('.pan').forEach(p => p.classList.remove('on'));
    el.classList.add('on');
    document.getElementById(el.dataset.tab).classList.add('on');
}

// ─── UI Namespace ──────────────────────────────────────────
const UI = {
    /**
     * Show a toast notification.
     */
    toast(msg, type = 'info', duration = 4000) {
        const ic = {
            success: '<svg viewBox="0 0 20 20"><path fill-rule="evenodd" d="M10 18a8 8 0 1 0 0-16 8 8 0 0 0 0 16zm3.707-9.293a1 1 0 0 0-1.414-1.414L9 10.586 7.707 9.293a1 1 0 0 0-1.414 1.414l2 2a1 1 0 0 0 1.414 0l4-4z" clip-rule="evenodd"/></svg>',
            error: '<svg viewBox="0 0 20 20"><path fill-rule="evenodd" d="M10 18a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM8.707 7.293a1 1 0 0 0-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 1 0 1.414 1.414L10 11.414l1.293 1.293a1 1 0 0 0 1.414-1.414L11.414 10l1.293-1.293a1 1 0 0 0-1.414-1.414L10 8.586 8.707 7.293z" clip-rule="evenodd"/></svg>',
            info: '<svg viewBox="0 0 20 20"><path fill-rule="evenodd" d="M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0zm-7-4a1 1 0 1 1-2 0 1 1 0 0 1 2 0zm-1 9a1 1 0 0 1-1-1v-4a1 1 0 1 1 2 0v4a1 1 0 0 1-1 1z" clip-rule="evenodd"/></svg>'
        };
        const cls = { success: 'tok', error: 'ter', info: 'tinf' };
        const el = document.createElement('div');
        el.className = `toast ${cls[type] || 'tinf'}`;
        el.innerHTML = (ic[type] || ic.info) + `<span>${msg}</span>`;
        document.getElementById('tc').appendChild(el);
        setTimeout(() => { el.classList.add('rem'); setTimeout(() => el.remove(), 250); }, duration);
    },

    /**
     * Show the processing overlay.
     */
    showProcessing(title = 'Processing...', message = 'This may take a moment on i3 hardware.') {
        const overlay = document.getElementById('processingOverlay');
        document.getElementById('processingTitle').textContent = title;
        document.getElementById('processingMessage').textContent = message;
        overlay.style.display = 'flex';
    },

    /**
     * Hide the processing overlay.
     */
    hideProcessing() {
        document.getElementById('processingOverlay').style.display = 'none';
    },

    /**
     * Show/hide an element by style.display.
     */
    show(el) {
        if (typeof el === 'string') el = document.getElementById(el);
        if (el) el.style.display = '';
    },
    hide(el) {
        if (typeof el === 'string') el = document.getElementById(el);
        if (el) el.style.display = 'none';
    },

    /**
     * Set pipeline step state.
     */
    setPipelineStep(step, state, statusText = null) {
        const el = document.getElementById(`pipeStep${step}`);
        if (!el) return;
        el.classList.remove('act', 'dn', 'err');
        const clsMap = { active: 'act', done: 'dn', error: 'err' };
        if (clsMap[state]) el.classList.add(clsMap[state]);

        const spx = document.getElementById(`pst${step}`);
        if (spx) {
            const labels = { active: 'Running...', done: 'Done', error: 'Failed', waiting: 'Waiting' };
            spx.textContent = statusText || labels[state] || 'Waiting';
        }
    },

    /**
     * Reset all pipeline steps.
     */
    resetPipelineSteps() {
        for (let i = 1; i <= 3; i++) this.setPipelineStep(i, 'waiting');
    },

    /**
     * Draw idle waveform line.
     */
    drawIdleWaveform(canvas) {
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        canvas.width = canvas.offsetWidth;
        canvas.height = canvas.offsetHeight;
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.strokeStyle = 'rgba(136,136,160,0.25)';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(0, canvas.height / 2);
        ctx.lineTo(canvas.width, canvas.height / 2);
        ctx.stroke();
    },

    /**
     * Update system status display.
     */
    setStatus(text) {
        document.getElementById('sl').textContent = text;
    },

    /**
     * Init tabs (no-op for sidebar, kept for compat).
     */
    initTabs() {}
};

window.UI = UI;
window.toggleTheme = toggleTheme;
window.sw = sw;
