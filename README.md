# SOAP Note Assistant

An LLM-powered app that turns a doctor–patient consultation into a draft SOAP note (Subjective, Objective, Assessment, Plan) and a printable prescription.

## Features

- Record from the microphone with near-live transcription, or upload an audio file
- Edit the transcript before creating the note
- Doctor / Patient line labelling by the LLM
- Structured SOAP note with copy option
- A4 prescription, editable before saving as PDF

## How it works

```
Audio → Whisper (runs locally) → Transcript
      → LLM labels Doctor / Patient lines
      → LLM returns SOAP note as JSON
      → React UI → Prescription PDF
```

This is a fixed pipeline, not an autonomous agent.

## Tech stack

| Part | Used |
|---|---|
| Frontend | React |
| Backend | Python, FastAPI |
| Speech to text | OpenAI Whisper (local) |
| LLM | `openai/gpt-oss-120b` via Groq API |

## Prompt design

- A system prompt defines each SOAP section and its fields.
- The model is asked for a fixed JSON structure, with a text-parsing fallback if the JSON is invalid.
- It is told to use only what is in the transcript and to write "Not mentioned" otherwise.
- Speaker labelling is a separate call that is told not to change any words.

## Setup

You need Python 3.10, Node.js, [ffmpeg](https://ffmpeg.org/download.html) on your PATH, and a [Groq API key](https://console.groq.com/keys).

### Backend (Windows PowerShell)

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Set your key in `.env`. The variable name is `XAI_API_KEY` for historical reasons, but it takes a **Groq** key.

```
XAI_API_KEY=your-groq-key
GROK_MODEL=openai/gpt-oss-120b
WHISPER_MODEL_SIZE=base
```

```powershell
python api_server.py
```

The API runs at `http://localhost:8000`.

### Frontend (second terminal)

```powershell
cd soap-note-ui
npm install
npm start
```

Open `http://localhost:3000`.

## API

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/transcribe/audio` | Transcribe an uploaded file |
| POST | `/api/transcribe/chunk` | Transcribe one part of a live recording |
| POST | `/api/soap/generate` | Label speakers and create the SOAP note |
| GET | `/api/status` | Server status |

## Limitations

- Speaker labels are guessed from the text, not from voices, and can be wrong.
- Live text arrives in roughly 8-second parts, so a word at a boundary may be cut.
- Transcription is set to English.
- Free API limits restrict how long a consultation can be.
- Accuracy has not been formally evaluated.

## Privacy and safety

Audio is transcribed on your machine, but the **transcript and patient context are sent to Groq**. Use made-up consultations only, not real patient data.

All output is an AI draft. A qualified clinician must review it, and a prescription is not valid until a registered doctor checks and signs it.