# UI Structure — Voice Clone (AI Voice Studio)

> This document describes the layout and structure of the UI. No colors mentioned.

---

## Top Level Layout

```
<body>
├── Ambient Background          ← decorative animated orbs (3 blobs behind everything)
├── Header
├── Main Content
│   ├── Tab Navigation
│   └── Tab Panels (3 tabs)
├── Processing Overlay          ← full-screen modal shown during heavy operations
└── Toast Container             ← floating notification area
```

---

## 1. Header (`<header class="app-header">`)

```
Header
├── Logo Group (left side)
│   ├── Logo Icon (SVG — waveform/play shape)
│   └── Text Block
│       ├── App Name: "Voice Clone"          ← h1
│       └── Tagline: "AI Voice Studio • i3 Optimized"
└── System Status Indicator (right side)
    ├── Status Dot (animated pulse)
    └── Status Label: "System Ready"
```

---

## 2. Tab Navigation (`<nav class="tab-nav">`)

Three buttons, always visible below the header:

| # | Tab Label    | Icon          | Default State |
|---|--------------|---------------|---------------|
| 1 | My Voices    | Microphone    | **Active**    |
| 2 | Synthesizer  | Music note    | Inactive      |
| 3 | Pipeline     | Terminal/box  | Inactive      |

---

## 3. Tab Panels (`<main class="main-container">`)

### Tab 1 — My Voices (`#voicesTab`)

```
Section Card
├── Card Header
│   ├── Title: "My Voice Profiles"           ← h2
│   └── Subtitle: description text
│
├── Create Voice Form
│   └── Inline Row
│       ├── Text Input: Voice name
│       └── Button: "+ Create Voice"
│
└── Voice List  (#voiceList)
    └── [Empty State] (when no voices exist)
        ├── Empty Icon (SVG microphone)
        └── Message: "No voice profiles yet..."

--- (shown only when a voice is selected) ---

Section Card: Voice Recorder Panel  (#voiceRecorderPanel)
├── Card Header
│   ├── Left
│   │   ├── Title: "Recording for: [Voice Name]"   ← h2 (dynamic)
│   │   └── Subtitle: "[N] clips recorded"          (dynamic)
│   └── Right (action buttons)
│       ├── Button: "Build Model"
│       └── Button: "✕ Close"
│
├── Recorder Area
│   ├── Waveform Visual (canvas — live audio visualizer)
│   ├── Timer Display: "00:00"
│   ├── Record Button (large circular toggle)
│   └── Hint Text: "Click to start recording • Click again to stop & auto-transcribe"
│
└── Voice Clips Section
    ├── Section Title: "Recorded Clips"      ← h3
    └── Clips List  (#voiceClipsList)
        └── [Placeholder] "No clips yet. Record your first one!"
```

---

### Tab 2 — Synthesizer (`#synthesizerTab`)

```
Section Card
├── Card Header
│   ├── Title: "Voice Synthesizer"           ← h2
│   └── Subtitle: description text
│
└── Synth Form
    ├── Form Group: Text to Speak
    │   ├── Label: "Text to Speak"
    │   ├── Textarea (4 rows, max 5000 chars)
    │   └── Character Counter: "0 / 5000"
    │
    ├── Form Row (side by side)
    │   ├── Form Group: Language
    │   │   ├── Label: "Language"
    │   │   └── Select dropdown
    │   │       ├── English
    │   │       ├── Hindi
    │   │       ├── Malayalam
    │   │       ├── Tamil
    │   │       ├── Telugu
    │   │       ├── Kannada
    │   │       ├── Marathi
    │   │       └── Bengali
    │   │
    │   └── Form Group: Voice Model
    │       ├── Label: "Voice Model"
    │       └── Select dropdown
    │           └── Default Piper Voice
    │               (+ trained profiles added dynamically)
    │
    ├── Button: "▶ Generate Voice"            (primary, full-width)
    │
    └── Result Card  (#synthResult)  [hidden until generation completes]
        ├── Result Header
        │   ├── Badge: "Generated"
        │   └── Filename label (dynamic)
        ├── Audio Player  (<audio controls>)
        └── Result Actions
            └── Button/Link: "↓ Download WAV"
```

---

### Tab 3 — Pipeline (`#pipelineTab`)

```
Section Card
├── Card Header
│   ├── Title: "Full Pipeline"               ← h2
│   └── Subtitle: "Record → Transcribe → Synthesize in one step."
│
├── Pipeline Steps (horizontal flow)
│   ├── Step 1: "Record Audio"
│   │   ├── Step Number: 1
│   │   ├── Title + description
│   │   └── Status Label: "Waiting"
│   ├── Connector line (visual arrow/line)
│   ├── Step 2: "Transcribe"
│   │   ├── Step Number: 2
│   │   ├── Title + description: "Faster-Whisper (tiny.en/int8)"
│   │   └── Status Label: "Waiting"
│   ├── Connector line
│   └── Step 3: "Synthesize"
│       ├── Step Number: 3
│       ├── Title + description: "Piper TTS (ONNX)"
│       └── Status Label: "Waiting"
│
├── Pipeline Controls
│   ├── Form Group: Output Language
│   │   ├── Label: "Output Language"
│   │   └── Select dropdown (same 8 languages as Synthesizer)
│   └── Button: "● Start Pipeline"           (primary, large)
│
└── Pipeline Result Card  (#pipelineResult)  [hidden until complete]
    ├── Result Header
    │   └── Badge: "Pipeline Complete"
    ├── Pipeline Output
    │   └── Row: "Transcript: [dynamic text]"
    ├── Audio Player  (<audio controls>)
    └── Result Actions
        └── Button/Link: "↓ Download WAV"
```

---

## 4. Processing Overlay (`#processingOverlay`)

Full-screen modal that appears during AI processing:

```
Processing Overlay  (hidden by default, shown over everything)
└── Processing Card  (centered box)
    ├── Spinner  (three concentric animated rings)
    ├── Title: "Processing..."                (dynamic)
    └── Message: "This may take a moment on i3 hardware."  (dynamic)
```

---

## 5. Toast Container (`#toastContainer`)

A fixed floating area that holds transient notification toasts (success/error/info). Toasts are injected and removed dynamically by JS.

---

## JavaScript Files

| File          | Responsibility                                              |
|---------------|-------------------------------------------------------------|
| `recorder.js` | Microphone access, MediaRecorder, waveform canvas drawing  |
| `ui.js`       | DOM helpers, toast system, spinner show/hide               |
| `app.js`      | Main app logic — API calls, tab switching, voice CRUD, synth & pipeline orchestration |

---

## File Map

```
voice_clone/
├── templates/
│   └── index.html          ← Single-page HTML (309 lines)
├── static/
│   ├── css/
│   │   └── style.css       ← All styling (~28 KB)
│   └── js/
│       ├── recorder.js     ← Audio recording logic (~7.6 KB)
│       ├── ui.js           ← UI utilities (~4 KB)
│       └── app.js          ← App orchestration (~23 KB)
└── app.py                  ← Flask backend
```
