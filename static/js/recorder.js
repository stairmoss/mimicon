/**
 * recorder.js — Browser Audio Recording Module
 * Uses MediaRecorder API to capture microphone input.
 * Lightweight: no external libraries needed.
 */

class VoiceRecorder {
    constructor() {
        this.mediaRecorder = null;
        this.audioChunks = [];
        this.stream = null;
        this.isRecording = false;
        this.startTime = null;
        this.timerInterval = null;

        // Audio context for waveform visualization
        this.audioContext = null;
        this.analyser = null;
        this.dataArray = null;
        this.animationId = null;
    }

    /**
     * Request microphone permission and initialize.
     */
    async init() {
        // navigator.mediaDevices is only available on HTTPS or localhost.
        // If accessed via a plain HTTP IP address the browser hides it entirely.
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            const isHttp = location.protocol === 'http:';
            const isLocalhost = ['localhost', '127.0.0.1', '::1'].includes(location.hostname);
            let hint = '';
            if (isHttp && !isLocalhost) {
                hint = ` Open the app via http://localhost:${location.port || 5000} instead of the IP address, or enable HTTPS.`;
            }
            return {
                success: false,
                error: `Microphone is not available in this context (requires HTTPS or localhost).${hint}`,
            };
        }

        try {
            this.stream = await navigator.mediaDevices.getUserMedia({
                audio: {
                    echoCancellation: true,
                    noiseSuppression: true,
                    sampleRate: 16000,
                },
            });
            return { success: true };
        } catch (err) {
            console.error('Microphone access denied:', err);
            return {
                success: false,
                error: err.name === 'NotAllowedError'
                    ? 'Microphone access denied. Please allow microphone access in your browser.'
                    : `Microphone error: ${err.message}`,
            };
        }
    }

    /**
     * Start recording audio.
     */
    async start(canvas) {
        if (this.isRecording) return;

        // Re-init stream if needed
        if (!this.stream || !this.stream.active) {
            const result = await this.init();
            if (!result.success) return result;
        }

        this.audioChunks = [];
        this.isRecording = true;
        this.startTime = Date.now();

        // Create MediaRecorder
        const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
            ? 'audio/webm;codecs=opus'
            : 'audio/webm';

        this.mediaRecorder = new MediaRecorder(this.stream, {
            mimeType: mimeType,
            audioBitsPerSecond: 64000,  // Low bitrate for i3
        });

        this.mediaRecorder.ondataavailable = (e) => {
            if (e.data.size > 0) {
                this.audioChunks.push(e.data);
            }
        };

        this.mediaRecorder.start(100); // Collect data every 100ms

        // Start waveform visualization
        if (canvas) {
            this._startVisualization(canvas);
        }

        // Start timer
        this._startTimer();

        return { success: true };
    }

    /**
     * Stop recording and return the audio blob.
     */
    stop() {
        return new Promise((resolve) => {
            if (!this.isRecording || !this.mediaRecorder) {
                resolve(null);
                return;
            }

            this.mediaRecorder.onstop = () => {
                const blob = new Blob(this.audioChunks, {
                    type: this.mediaRecorder.mimeType,
                });
                this.isRecording = false;
                this._stopTimer();
                this._stopVisualization();
                resolve(blob);
            };

            this.mediaRecorder.stop();
        });
    }

    /**
     * Get elapsed recording time in seconds.
     */
    getElapsedTime() {
        if (!this.startTime) return 0;
        return (Date.now() - this.startTime) / 1000;
    }

    /**
     * Format seconds as MM:SS.
     */
    formatTime(seconds) {
        const m = Math.floor(seconds / 60).toString().padStart(2, '0');
        const s = Math.floor(seconds % 60).toString().padStart(2, '0');
        return `${m}:${s}`;
    }

    /**
     * Start the recording timer.
     */
    _startTimer() {
        const timerEl = document.getElementById('recorderTimer');
        if (!timerEl) return;

        this.timerInterval = setInterval(() => {
            timerEl.textContent = this.formatTime(this.getElapsedTime());
        }, 200);
    }

    /**
     * Stop the recording timer.
     */
    _stopTimer() {
        if (this.timerInterval) {
            clearInterval(this.timerInterval);
            this.timerInterval = null;
        }
    }

    /**
     * Start real-time waveform visualization on a canvas.
     */
    _startVisualization(canvas) {
        try {
            this.audioContext = new (window.AudioContext || window.webkitAudioContext)();
            const source = this.audioContext.createMediaStreamSource(this.stream);
            this.analyser = this.audioContext.createAnalyser();
            this.analyser.fftSize = 256;
            source.connect(this.analyser);

            const bufferLength = this.analyser.frequencyBinCount;
            this.dataArray = new Uint8Array(bufferLength);

            const ctx = canvas.getContext('2d');
            const width = canvas.width;
            const height = canvas.height;

            const draw = () => {
                if (!this.isRecording) return;
                this.animationId = requestAnimationFrame(draw);

                this.analyser.getByteTimeDomainData(this.dataArray);

                // Background
                ctx.fillStyle = 'rgba(0, 0, 0, 0.3)';
                ctx.fillRect(0, 0, width, height);

                // Waveform
                ctx.lineWidth = 2;
                ctx.strokeStyle = '#a78bfa';
                ctx.shadowColor = '#a78bfa';
                ctx.shadowBlur = 8;
                ctx.beginPath();

                const sliceWidth = width / bufferLength;
                let x = 0;

                for (let i = 0; i < bufferLength; i++) {
                    const v = this.dataArray[i] / 128.0;
                    const y = (v * height) / 2;

                    if (i === 0) {
                        ctx.moveTo(x, y);
                    } else {
                        ctx.lineTo(x, y);
                    }
                    x += sliceWidth;
                }

                ctx.lineTo(width, height / 2);
                ctx.stroke();
                ctx.shadowBlur = 0;
            };

            draw();
        } catch (err) {
            console.warn('Waveform visualization not supported:', err);
        }
    }

    /**
     * Stop waveform visualization.
     */
    _stopVisualization() {
        if (this.animationId) {
            cancelAnimationFrame(this.animationId);
            this.animationId = null;
        }
        if (this.audioContext) {
            this.audioContext.close().catch(() => {});
            this.audioContext = null;
        }
    }

    /**
     * Release microphone resources.
     */
    destroy() {
        this._stopTimer();
        this._stopVisualization();
        if (this.stream) {
            this.stream.getTracks().forEach(track => track.stop());
            this.stream = null;
        }
    }
}

// Export as global
window.VoiceRecorder = VoiceRecorder;
