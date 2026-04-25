/**
 * app.js — Main Application Logic
 * Voice profiles, recorder, synthesizer, and pipeline.
 */

(function() {
    'use strict';

    // ─── State ──────────────────────────────────────────────────
    let recorder = null;
    let pipelineRecorder = null;
    let activeVoiceId = null;
    let clipAudio = null;  // Shared Audio element for clip playback

    // ─── Init ───────────────────────────────────────────────────
    document.addEventListener('DOMContentLoaded', () => {
        UI.initTabs();
        recorder = new VoiceRecorder();
        pipelineRecorder = new VoiceRecorder();
        clipAudio = new Audio();

        setupVoiceProfiles();
        setupVoiceRecorder();
        setupSynthesizer();
        setupPipeline();
        loadSystemStatus();

        // Draw idle waveform
        const canvas = document.getElementById('waveformCanvas');
        UI.drawIdleWaveform(canvas);
    });


    // ═══════════════════════════════════════════════════════════
    // Voice Profiles — Create, List, Select, Delete
    // ═══════════════════════════════════════════════════════════
    function setupVoiceProfiles() {
        const btnCreate = document.getElementById('btnCreateVoice');
        const nameInput = document.getElementById('newVoiceName');

        // Create voice
        btnCreate.addEventListener('click', () => createNewVoice());
        nameInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') createNewVoice();
        });

        // Load existing voices
        loadVoices();
    }

    async function createNewVoice() {
        const nameInput = document.getElementById('newVoiceName');
        const name = nameInput.value.trim();

        if (!name) {
            UI.toast('Please enter a voice name.', 'error');
            nameInput.focus();
            return;
        }

        try {
            const resp = await fetch('/api/voices', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name }),
            });
            const data = await resp.json();

            if (data.success) {
                nameInput.value = '';
                UI.toast(`Voice "${name}" created! Click it to start recording.`, 'success');
                loadVoices();
                // Auto-select the new voice
                setTimeout(() => selectVoice(data.voice.id), 300);
            } else {
                UI.toast(data.error || 'Failed to create voice.', 'error');
            }
        } catch (err) {
            UI.toast(`Error: ${err.message}`, 'error');
        }
    }

    async function loadVoices() {
        try {
            const resp = await fetch('/api/voices');
            const data = await resp.json();

            const list = document.getElementById('voiceList');

            if (!data.voices || data.voices.length === 0) {
                list.innerHTML = `
                    <div class="empty-state">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" class="empty-icon">
                            <path d="M12 2a3 3 0 00-3 3v5a3 3 0 006 0V5a3 3 0 00-3-3z"/>
                            <path d="M19 10v2a7 7 0 01-14 0v-2"/>
                        </svg>
                        <p>No voice profiles yet. Create one above to start recording!</p>
                    </div>`;
                return;
            }

            list.innerHTML = data.voices.map(voice => {
                const initial = voice.name.charAt(0).toUpperCase();
                const statusClass = voice.has_model ? 'trained' : '';
                const statusText = voice.has_model ? 'Trained' : 
                    voice.clips_count > 0 ? `${voice.clips_count} clips` : 'New';
                const isActive = voice.id === activeVoiceId;

                return `
                    <div class="voice-card ${isActive ? 'active' : ''}" 
                         data-voice-id="${voice.id}" 
                         onclick="window._selectVoice('${voice.id}')">
                        <div class="voice-avatar">${initial}</div>
                        <div class="voice-info">
                            <div class="voice-name">${voice.name}</div>
                            <div class="voice-meta">
                                <span class="voice-status-badge ${statusClass}">${statusText}</span>
                                <span>${voice.clips_count || 0} clips</span>
                            </div>
                        </div>
                        <div class="voice-actions">
                            <button class="btn-icon" onclick="event.stopPropagation(); window._selectVoice('${voice.id}')" title="Record clips">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                    <circle cx="12" cy="12" r="4"/>
                                </svg>
                            </button>
                            <button class="btn-icon btn-danger" onclick="event.stopPropagation(); window._deleteVoice('${voice.id}', '${voice.name}')" title="Delete voice">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                    <polyline points="3 6 5 6 21 6"/>
                                    <path d="M19 6l-1 14H6L5 6"/>
                                    <path d="M10 11v6M14 11v6M8 6V4h8v2"/>
                                </svg>
                            </button>
                        </div>
                    </div>
                `;
            }).join('');

        } catch (err) {
            UI.toast(`Failed to load voices: ${err.message}`, 'error');
        }
    }

    async function selectVoice(voiceId) {
        activeVoiceId = voiceId;

        // Show the recorder panel
        UI.show('voiceRecorderPanel');

        // Load voice details and clips
        try {
            const resp = await fetch(`/api/voices/${voiceId}`);
            const data = await resp.json();

            if (data.success) {
                document.getElementById('activeVoiceName').textContent = 
                    `Recording for: ${data.voice.name}`;
                document.getElementById('activeVoiceClipCount').textContent =
                    `${data.voice.clips_count || 0} clips recorded`;

                renderClipsList(data.clips, voiceId);
            }
        } catch (err) {
            UI.toast(`Error loading voice: ${err.message}`, 'error');
        }

        // Highlight the active card
        document.querySelectorAll('.voice-card').forEach(card => {
            card.classList.toggle('active', card.dataset.voiceId === voiceId);
        });
    }

    async function deleteVoice(voiceId, name) {
        if (!confirm(`Delete voice "${name}" and all its clips?`)) return;

        try {
            const resp = await fetch(`/api/voices/${voiceId}`, { method: 'DELETE' });
            const data = await resp.json();

            if (data.success) {
                UI.toast(`Voice "${name}" deleted.`, 'info');
                if (activeVoiceId === voiceId) {
                    activeVoiceId = null;
                    UI.hide('voiceRecorderPanel');
                }
                loadVoices();
            }
        } catch (err) {
            UI.toast(`Error: ${err.message}`, 'error');
        }
    }

    // Expose to global for onclick handlers
    window._selectVoice = selectVoice;
    window._deleteVoice = deleteVoice;
    window._playClip = function(voiceId, clipName) {
        clipAudio.src = `/api/voices/${voiceId}/clips/${clipName}/audio`;
        clipAudio.play();
    };


    function renderClipsList(clips, voiceId) {
        const list = document.getElementById('voiceClipsList');

        if (!clips || clips.length === 0) {
            list.innerHTML = '<p class="text-muted">No clips yet. Hit the record button!</p>';
            return;
        }

        list.innerHTML = clips.map(clip => `
            <div class="clip-item">
                <span class="clip-num">${clip.filename}</span>
                <span class="clip-transcript">${clip.transcript || '—'}</span>
                <button class="clip-play-btn" onclick="window._playClip('${voiceId}', '${clip.filename}')" title="Play clip">
                    <svg viewBox="0 0 24 24" fill="currentColor"><polygon points="5 3 19 12 5 21 5 3"/></svg>
                </button>
                <span class="clip-size">${clip.size_kb} KB</span>
            </div>
        `).join('');
    }


    // ═══════════════════════════════════════════════════════════
    // Voice Recorder (records directly to voice profile)
    // ═══════════════════════════════════════════════════════════
    function setupVoiceRecorder() {
        const btnRecord = document.getElementById('btnRecord');
        const timerEl = document.getElementById('recorderTimer');
        const canvas = document.getElementById('waveformCanvas');

        // Close recorder panel
        document.getElementById('btnCloseRecorder').addEventListener('click', () => {
            activeVoiceId = null;
            UI.hide('voiceRecorderPanel');
            document.querySelectorAll('.voice-card').forEach(c => c.classList.remove('active'));
        });

        // Train Voice button
        document.getElementById('btnTrainVoice').addEventListener('click', async () => {
            if (!activeVoiceId) return;

            UI.showProcessing('Building Model', 'Compiling your cloned voice model. This will take a few seconds...');

            try {
                const resp = await fetch(`/api/voices/${activeVoiceId}/train`, { method: 'POST' });
                const data = await resp.json();

                if (data.success) {
                    pollTrainingStatus(activeVoiceId);
                } else {
                    UI.hideProcessing();
                    UI.toast(data.error || 'Failed to start training.', 'error');
                }
            } catch (err) {
                UI.hideProcessing();
                UI.toast(`Error: ${err.message}`, 'error');
            }
        });

        // Record button
        btnRecord.addEventListener('click', async () => {
            if (!activeVoiceId) {
                UI.toast('Select a voice profile first!', 'error');
                return;
            }

            if (!recorder.isRecording) {
                // Start recording
                const result = await recorder.start(canvas);
                if (result && !result.success) {
                    UI.toast(result.error, 'error');
                    return;
                }
                btnRecord.classList.add('recording');
                timerEl.classList.add('recording');
                UI.toast('Recording... Speak now!', 'info', 2000);

            } else {
                // Stop recording & save to voice profile
                btnRecord.classList.remove('recording');
                timerEl.classList.remove('recording');

                const blob = await recorder.stop();
                if (!blob) {
                    UI.toast('No audio recorded.', 'error');
                    return;
                }

                await uploadClipToVoice(blob);
            }
        });
    }

    async function uploadClipToVoice(blob) {
        if (!activeVoiceId) return;

        UI.showProcessing('Saving & Transcribing', 'Whisper is processing your audio clip...');

        const formData = new FormData();
        formData.append('audio', blob, 'recording.webm');

        try {
            const resp = await fetch(`/api/voices/${activeVoiceId}/record`, {
                method: 'POST',
                body: formData,
            });
            const data = await resp.json();
            UI.hideProcessing();

            if (data.success) {
                UI.toast(`Clip saved! "${data.transcript || '...'}"`, 'success');

                // Reset timer & waveform
                document.getElementById('recorderTimer').textContent = '00:00';
                UI.drawIdleWaveform(document.getElementById('waveformCanvas'));

                // Update clip count display
                document.getElementById('activeVoiceClipCount').textContent =
                    `${data.clips_count} clips recorded`;

                // Reload clips list for this voice
                const detailResp = await fetch(`/api/voices/${activeVoiceId}`);
                const detailData = await detailResp.json();
                if (detailData.success) {
                    renderClipsList(detailData.clips, activeVoiceId);
                }

                // Refresh voice list to update clip counts
                loadVoices();
            } else {
                UI.toast(data.error || 'Failed to save clip.', 'error');
            }
        } catch (err) {
            UI.hideProcessing();
            UI.toast(`Upload error: ${err.message}`, 'error');
        }
    }

    async function pollTrainingStatus(voiceId) {
        if (!activeVoiceId || activeVoiceId !== voiceId) return;

        try {
            const resp = await fetch(`/api/voices/${voiceId}/status`);
            const data = await resp.json();

            if (data.status === 'trained') {
                UI.hideProcessing();
                UI.toast('Model generated successfully!', 'success');
                loadVoices();
                loadTrainedVoicesDropdown();
            } else if (data.status === 'error') {
                UI.hideProcessing();
                UI.toast('Model generation failed.', 'error');
                loadVoices();
            } else {
                // Still processing, poll again in 2 seconds
                setTimeout(() => pollTrainingStatus(voiceId), 2000);
            }
        } catch (err) {
            UI.hideProcessing();
            UI.toast(`Status check error: ${err.message}`, 'error');
        }
    }


    // ═══════════════════════════════════════════════════════════
    // Synthesizer
    // ═══════════════════════════════════════════════════════════
    function setupSynthesizer() {
        const textInput = document.getElementById('synthText');
        const charCount = document.getElementById('charCount');
        const btnGenerate = document.getElementById('btnGenerate');

        // Character counter
        textInput.addEventListener('input', () => {
            charCount.textContent = textInput.value.length;
        });

        // Load trained voices into dropdown
        loadTrainedVoicesDropdown();

        // Generate button
        btnGenerate.addEventListener('click', async () => {
            const text = textInput.value.trim();
            if (!text) {
                UI.toast('Please enter some text.', 'error');
                return;
            }

            const language = document.getElementById('synthLanguage').value;
            const voiceSelect = document.getElementById('synthVoice');
            const voiceValue = voiceSelect.value;
            const useCustom = voiceValue === 'custom';
            const voiceId = voiceValue.startsWith('voice_') ? voiceValue.replace('voice_', '') : null;

            btnGenerate.disabled = true;
            UI.showProcessing('Generating Voice', 'Piper TTS is synthesizing your text...');

            try {
                const body = { text, language, use_custom: useCustom };
                if (voiceId) body.voice_id = voiceId;

                const resp = await fetch('/api/generate-voice', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(body),
                });
                const data = await resp.json();

                UI.hideProcessing();
                btnGenerate.disabled = false;

                if (data.success) {
                    UI.show('synthResult');
                    document.getElementById('synthFilename').textContent = data.filename;

                    const audio = document.getElementById('synthAudio');
                    audio.src = data.audio_url;

                    const downloadBtn = document.getElementById('btnDownloadSynth');
                    downloadBtn.href = data.audio_url;
                    downloadBtn.download = data.filename;

                    UI.toast('Voice generated!', 'success');
                } else {
                    UI.toast(data.error || 'Generation failed.', 'error');
                }
            } catch (err) {
                UI.hideProcessing();
                btnGenerate.disabled = false;
                UI.toast(`Error: ${err.message}`, 'error');
            }
        });
    }

    async function loadTrainedVoicesDropdown() {
        try {
            const resp = await fetch('/api/voices/trained');
            const data = await resp.json();

            const select = document.getElementById('synthVoice');
            // Keep the default option, remove old trained options
            const defaultOpt = select.querySelector('option[value="default"]');
            select.innerHTML = '';
            select.appendChild(defaultOpt);

            if (data.voices && data.voices.length > 0) {
                const separator = document.createElement('option');
                separator.disabled = true;
                separator.textContent = '── Cloned Voices ──';
                select.appendChild(separator);

                data.voices.forEach(v => {
                    const opt = document.createElement('option');
                    opt.value = `voice_${v.id}`;
                    opt.textContent = `🎤 ${v.name}`;
                    select.appendChild(opt);
                });
            }
        } catch (err) {
            // Silent fail - trained voices just won't show
        }
    }


    // ═══════════════════════════════════════════════════════════
    // Pipeline (Record → Transcribe → Synthesize)
    // ═══════════════════════════════════════════════════════════
    function setupPipeline() {
        const btnPipeline = document.getElementById('btnPipeline');

        btnPipeline.addEventListener('click', async () => {
            if (!pipelineRecorder.isRecording) {
                const result = await pipelineRecorder.start(null);
                if (result && !result.success) {
                    UI.toast(result.error, 'error');
                    return;
                }
                btnPipeline.classList.add('recording');
                btnPipeline.innerHTML = '<div class="record-icon small"></div> Stop & Process';
                UI.resetPipelineSteps();
                UI.setPipelineStep(1, 'active', 'Recording...');
                UI.hide('pipelineResult');

            } else {
                btnPipeline.classList.remove('recording');
                btnPipeline.innerHTML = '<div class="record-icon small"></div> Start Pipeline';
                btnPipeline.disabled = true;

                UI.setPipelineStep(1, 'done');

                const blob = await pipelineRecorder.stop();
                if (!blob) {
                    UI.toast('No audio recorded.', 'error');
                    btnPipeline.disabled = false;
                    return;
                }

                await runPipeline(blob);
                btnPipeline.disabled = false;
            }
        });
    }

    async function runPipeline(blob) {
        const language = document.getElementById('pipeLanguage').value;

        UI.setPipelineStep(2, 'active', 'Transcribing...');
        UI.showProcessing('Transcribing', 'Faster-Whisper is processing...');

        const formData = new FormData();
        formData.append('audio', blob, 'pipeline.webm');
        formData.append('language', language);

        try {
            const resp = await fetch('/process', { method: 'POST', body: formData });
            const data = await resp.json();

            if (data.success) {
                UI.setPipelineStep(2, 'done');
                UI.setPipelineStep(3, 'done');
                UI.hideProcessing();

                UI.show('pipelineResult');
                document.getElementById('pipeTranscript').textContent = data.transcript;

                const audio = document.getElementById('pipeAudio');
                audio.src = data.audio_url;

                const downloadBtn = document.getElementById('btnDownloadPipe');
                downloadBtn.href = data.audio_url;
                downloadBtn.download = data.filename;

                UI.toast('Pipeline complete!', 'success');
            } else {
                if (data.transcript) {
                    UI.setPipelineStep(2, 'done');
                    UI.setPipelineStep(3, 'error');
                } else {
                    UI.setPipelineStep(2, 'error');
                }
                UI.hideProcessing();
                UI.toast(data.error || 'Pipeline failed.', 'error');
            }
        } catch (err) {
            UI.setPipelineStep(2, 'error');
            UI.hideProcessing();
            UI.toast(`Pipeline error: ${err.message}`, 'error');
        }
    }


    // ═══════════════════════════════════════════════════════════
    // System Status
    // ═══════════════════════════════════════════════════════════
    async function loadSystemStatus() {
        try {
            const resp = await fetch('/api/status');
            const data = await resp.json();

            const statusEl = document.getElementById('systemStatus');
            if (data.status === 'ok') {
                const memText = data.memory_mb !== 'N/A' ? ` • ${data.memory_mb} MB` : '';
                statusEl.innerHTML = `
                    <div class="status-dot"></div>
                    <span>System Ready${memText}</span>
                `;
            }
        } catch (err) {
            console.warn('Could not load system status:', err);
        }
    }

})();
