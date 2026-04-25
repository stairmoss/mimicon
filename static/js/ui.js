/**
 * ui.js — UI State Management
 * Handles tabs, toasts, processing overlay, and UI utilities.
 */

const UI = {
    /**
     * Initialize tab navigation.
     */
    initTabs() {
        const tabBtns = document.querySelectorAll('.tab-btn');
        const tabContents = document.querySelectorAll('.tab-content');

        tabBtns.forEach(btn => {
            btn.addEventListener('click', () => {
                const tabId = btn.dataset.tab;

                // Deactivate all
                tabBtns.forEach(b => b.classList.remove('active'));
                tabContents.forEach(c => c.classList.remove('active'));

                // Activate selected
                btn.classList.add('active');
                const target = document.getElementById(`${tabId}Tab`);
                if (target) target.classList.add('active');
            });
        });
    },

    /**
     * Show a toast notification.
     * @param {string} message
     * @param {'success' | 'error' | 'info'} type
     * @param {number} duration — ms before auto-dismiss
     */
    toast(message, type = 'info', duration = 4000) {
        const container = document.getElementById('toastContainer');
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.textContent = message;
        container.appendChild(toast);

        setTimeout(() => {
            toast.classList.add('toast-exit');
            setTimeout(() => toast.remove(), 300);
        }, duration);
    },

    /**
     * Show the processing overlay.
     * @param {string} title
     * @param {string} message
     */
    showProcessing(title = 'Processing...', message = 'This may take a moment on i3 hardware.') {
        const overlay = document.getElementById('processingOverlay');
        document.getElementById('processingTitle').textContent = title;
        document.getElementById('processingMessage').textContent = message;
        overlay.classList.remove('hidden');
    },

    /**
     * Hide the processing overlay.
     */
    hideProcessing() {
        document.getElementById('processingOverlay').classList.add('hidden');
    },

    /**
     * Show/hide an element.
     */
    show(el) {
        if (typeof el === 'string') el = document.getElementById(el);
        if (el) el.classList.remove('hidden');
    },

    hide(el) {
        if (typeof el === 'string') el = document.getElementById(el);
        if (el) el.classList.add('hidden');
    },

    /**
     * Set pipeline step states.
     * @param {number} step — 1, 2, or 3
     * @param {'active' | 'done' | 'error' | 'waiting'} state
     */
    setPipelineStep(step, state, statusText = null) {
        const el = document.getElementById(`pipeStep${step}`);
        if (!el) return;

        // Remove all states
        el.classList.remove('active', 'done', 'error');
        if (state !== 'waiting') el.classList.add(state);

        const statusEl = el.querySelector('.step-status');
        if (statusEl) {
            const labels = {
                active: 'Processing',
                done: 'Complete',
                error: 'Failed',
                waiting: 'Waiting',
            };
            statusEl.textContent = statusText || labels[state] || state;
        }
    },

    /**
     * Reset all pipeline steps to waiting.
     */
    resetPipelineSteps() {
        for (let i = 1; i <= 3; i++) {
            this.setPipelineStep(i, 'waiting');
        }
    },

    /**
     * Draw a flat (idle) waveform on the canvas.
     */
    drawIdleWaveform(canvas) {
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        const w = canvas.width;
        const h = canvas.height;

        ctx.fillStyle = 'rgba(0, 0, 0, 0.3)';
        ctx.fillRect(0, 0, w, h);

        ctx.strokeStyle = 'rgba(136, 136, 160, 0.3)';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(0, h / 2);
        ctx.lineTo(w, h / 2);
        ctx.stroke();
    },
};

// Export
window.UI = UI;
