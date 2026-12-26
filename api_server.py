# api_server.py - WITH WAV STREAMING SUPPORT
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional
import json
import base64
import numpy as np
from datetime import datetime
from pathlib import Path
import tempfile
import os
import subprocess
import shutil

from audio_processor import AudioProcessor
from soap_generator import SOAPGenerator
from config import Config

app = FastAPI(title="SOAP Note Assistant API")

# CORS for React
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize processors
print("🔄 Loading Whisper model...")
audio_processor = AudioProcessor(model_size=Config.WHISPER_MODEL_SIZE)
audio_processor.load_model()
print("✅ Whisper model loaded!")

soap_generator = SOAPGenerator(
    api_key=Config.XAI_API_KEY,
    model=Config.GROK_MODEL,
    api_base=Config.GROK_API_BASE
)

# Store sessions
active_sessions = {}

class SessionData:
    def __init__(self):
        self.transcription = []
        self.chunks = []
        self.total_chunks = 0
        self.patient_context = None

def convert_webm_to_wav(webm_path: str, wav_path: str) -> bool:
    try:
        if shutil.which('ffmpeg') is None:
            print("❌ ffmpeg not found in PATH")
            return False
        
        if not os.path.exists(webm_path) or os.path.getsize(webm_path) == 0:
            print(f"❌ WebM file is empty or missing: {webm_path}")
            return False
        
        cmd = [
            'ffmpeg',
            '-i', webm_path,
            '-acodec', 'pcm_s16le',
            '-ar', '16000',
            '-ac', '1',
            '-y',
            wav_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0 and os.path.exists(wav_path) and os.path.getsize(wav_path) > 0:
            return True
        else:
            print(f"❌ FFmpeg error: {result.stderr}")
            return False
    except Exception as e:
        print(f"❌ Conversion error: {e}")
        return False

def convert_webm_to_wav_python(webm_bytes: bytes):
    """Convert WebM to WAV using pydub with proper handling"""
    try:
        from pydub import AudioSegment
        import io
        
        with tempfile.NamedTemporaryFile(suffix='.webm', delete=False) as tmp:
            tmp.write(webm_bytes)
            webm_path = tmp.name
        
        if os.path.getsize(webm_path) == 0:
            os.unlink(webm_path)
            return None
        
        try:
            audio = AudioSegment.from_file(webm_path, format="webm")
        except Exception as e:
            print(f"⚠️ Pydub couldn't load WebM: {e}")
            os.unlink(webm_path)
            return None
        
        audio = audio.set_frame_rate(16000).set_channels(1)
        
        with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp_wav:
            wav_path = tmp_wav.name
            audio.export(wav_path, format="wav")
        
        os.unlink(webm_path)
        
        if os.path.exists(wav_path) and os.path.getsize(wav_path) > 0:
            return wav_path
        else:
            os.unlink(wav_path)
            return None
            
    except Exception as e:
        print(f"❌ pydub conversion error: {e}")
        return None

def is_valid_wav(audio_bytes: bytes) -> bool:
    """Check if the bytes represent a valid WAV file"""
    if len(audio_bytes) < 44:
        return False
    # Check RIFF header
    if audio_bytes[0:4] != b'RIFF':
        return False
    if audio_bytes[8:12] != b'WAVE':
        return False
    # Check fmt chunk
    if audio_bytes[12:16] != b'fmt ':
        return False
    return True

# ===== TRANSCRIPTION ENDPOINT (Full file - kept for upload) =====
@app.post("/api/transcribe/audio")
async def transcribe_audio(file: UploadFile = File(...)):
    try:
        audio_bytes = await file.read()
        print(f"📁 Received: {file.filename}, {len(audio_bytes)} bytes")
        
        temp_path = Path(f"temp_{file.filename}")
        with open(temp_path, "wb") as f:
            f.write(audio_bytes)
        
        file_ext = temp_path.suffix.lower()
        
        if file_ext == '.webm':
            print("🔄 Converting WebM to WAV...")
            wav_path = temp_path.with_suffix('.wav')
            if convert_webm_to_wav(str(temp_path), str(wav_path)):
                result = audio_processor.transcribe(str(wav_path))
                wav_path.unlink()
            else:
                wav_path = convert_webm_to_wav_python(audio_bytes)
                if wav_path:
                    result = audio_processor.transcribe(wav_path)
                    os.unlink(wav_path)
                else:
                    raise Exception("Could not convert WebM to WAV")
        else:
            result = audio_processor.transcribe(str(temp_path))
        
        temp_path.unlink()
        
        return JSONResponse({
            "success": True,
            "transcription": result['text'],
            "duration": result.get('duration', 0),
            "language": result.get('language', 'en')
        })
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return JSONResponse({
            "success": False,
            "error": str(e)
        }, status_code=500)

# ===== CHUNKED TRANSCRIPTION ENDPOINT (WAV Version) =====
@app.post("/api/transcribe/chunk")
async def transcribe_chunk(
    file: UploadFile = File(...),
    chunkId: str = Form(...),
    sessionId: str = Form(...)
):
    try:
        audio_bytes = await file.read()
        print(f"📦 Chunk {chunkId} received: {len(audio_bytes)} bytes for session {sessionId}")
        
        # Check if audio is empty or too small
        if len(audio_bytes) < 100:
            print(f"⚠️ Chunk {chunkId} is too small ({len(audio_bytes)} bytes), skipping")
            return JSONResponse({
                "success": False,
                "error": "Audio chunk too small",
                "transcription": ""
            })
        
        # Check if it's a valid WAV file
        if not is_valid_wav(audio_bytes):
            print(f"⚠️ Chunk {chunkId} is not a valid WAV file, trying to convert...")
            # Try to convert if not WAV
            wav_path = convert_webm_to_wav_python(audio_bytes)
            if not wav_path:
                print(f"❌ Failed to convert chunk {chunkId} to WAV")
                return JSONResponse({
                    "success": False,
                    "error": "Invalid audio format",
                    "transcription": ""
                })
            
            # Process the converted WAV
            try:
                result = audio_processor.transcribe(wav_path)
                transcription_text = result['text'].strip() or ""
            finally:
                if os.path.exists(wav_path):
                    os.unlink(wav_path)
        else:
            # Process WAV directly
            temp_wav_path = None
            try:
                # Save the WAV data temporarily
                with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
                    tmp.write(audio_bytes)
                    temp_wav_path = tmp.name
                
                # Transcribe
                result = audio_processor.transcribe(temp_wav_path)
                transcription_text = result['text'].strip() or ""
                
            except Exception as e:
                print(f"❌ Transcription error for chunk {chunkId}: {e}")
                transcription_text = ""
            finally:
                if temp_wav_path and os.path.exists(temp_wav_path):
                    try:
                        os.unlink(temp_wav_path)
                    except:
                        pass
        
        # Store in session
        if sessionId not in active_sessions:
            active_sessions[sessionId] = SessionData()
        
        session = active_sessions[sessionId]
        if transcription_text:
            session.transcription.append(transcription_text)
            session.total_chunks += 1
            print(f"✅ Chunk {chunkId} transcribed: {transcription_text[:50]}...")
        else:
            print(f"⚠️ Chunk {chunkId} produced empty transcription")
        
        return JSONResponse({
            "success": True,
            "transcription": transcription_text,
            "chunkId": chunkId,
            "chunkNumber": session.total_chunks,
            "duration": result.get('duration', 0) if 'result' in locals() else 0
        })
        
    except Exception as e:
        print(f"❌ Chunk error: {e}")
        import traceback
        traceback.print_exc()
        return JSONResponse({
            "success": False,
            "error": str(e),
            "transcription": ""
        }, status_code=500)

# ===== COMPLETE SESSION =====
@app.post("/api/transcribe/complete")
async def complete_transcription(request: dict):
    try:
        sessionId = request.get("sessionId")
        if not sessionId or sessionId not in active_sessions:
            return JSONResponse({
                "success": False,
                "error": "Session not found"
            }, status_code=404)
        
        session = active_sessions[sessionId]
        full_text = " ".join(session.transcription)
        
        # Clean up session after completion
        if sessionId in active_sessions:
            del active_sessions[sessionId]
        
        return JSONResponse({
            "success": True,
            "fullTranscript": full_text,
            "chunks": session.total_chunks,
            "words": len(full_text.split())
        })
        
    except Exception as e:
        return JSONResponse({
            "success": False,
            "error": str(e)
        }, status_code=500)

# ===== CLEAR SESSION =====
@app.delete("/api/transcribe/session/{sessionId}")
async def clear_session(sessionId: str):
    if sessionId in active_sessions:
        del active_sessions[sessionId]
    return JSONResponse({"success": True})

# ===== SOAP GENERATION ENDPOINT =====
@app.post("/api/soap/generate")
async def generate_soap(request: dict):
    try:
        transcription = request.get("transcription", "")
        context = request.get("patient_context", "")
        
        if not transcription.strip():
            return JSONResponse({
                "success": False,
                "error": "Transcription is empty"
            }, status_code=400)
        
        labeled = soap_generator.label_speakers(transcription)
        soap_notes = soap_generator.generate(
            transcription=labeled,
            additional_context=context
        )
        print("\n" + labeled + "\n")
        
        return JSONResponse({
            "success": True,
            "soap_notes": soap_notes,
            "speaker_transcript": labeled
        })
    except Exception as e:
        return JSONResponse({
            "success": False,
            "error": str(e)
        }, status_code=500)

# ===== WEBSOCKET (kept for compatibility) =====
@app.websocket("/ws/transcribe")
async def websocket_transcribe(websocket: WebSocket):
    await websocket.accept()
    
    session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    session = SessionData()
    active_sessions[session_id] = session
    
    print(f"✅ WebSocket connected: {session_id}")
    
    accumulated_audio = []
    MIN_AUDIO_DURATION = 3.0
    
    try:
        while True:
            data = await websocket.receive_text()
            
            try:
                message = json.loads(data)
                command = message.get("command")
                
                if command == "start":
                    accumulated_audio = []
                    await websocket.send_text(json.dumps({
                        "type": "status",
                        "status": "recording"
                    }))
                    print(f"🎤 Recording started: {session_id}")
                
                elif command == "audio":
                    audio_data = message.get("data", "")
                    if not audio_data:
                        continue
                    
                    try:
                        audio_bytes = base64.b64decode(audio_data)
                        
                        if len(audio_bytes) % 2 == 0:
                            audio_int16 = np.frombuffer(audio_bytes, dtype=np.int16)
                            audio_float32 = audio_int16.astype(np.float32) / 32768.0
                            
                            accumulated_audio.append(audio_float32)
                            
                            total_samples = sum(len(a) for a in accumulated_audio)
                            duration_seconds = total_samples / 16000
                            
                            if duration_seconds >= MIN_AUDIO_DURATION:
                                combined = np.concatenate(accumulated_audio)
                                
                                result = audio_processor.whisper_model.transcribe(
                                    combined,
                                    language="en",
                                    fp16=False,
                                    verbose=False
                                )
                                text = result['text'].strip()
                                
                                if text:
                                    session.total_chunks += 1
                                    session.transcription.append(text)
                                    
                                    await websocket.send_text(json.dumps({
                                        "type": "transcription",
                                        "text": text,
                                        "chunk_number": session.total_chunks,
                                        "total_words": len(" ".join(session.transcription).split())
                                    }))
                                    print(f"📝 [{session.total_chunks}] {text[:50]}...")
                                    
                                    accumulated_audio = []
                    except Exception as e:
                        print(f"⚠️ Audio error: {e}")
                
                elif command == "stop":
                    if accumulated_audio:
                        try:
                            combined = np.concatenate(accumulated_audio)
                            if len(combined) > 16000:
                                result = audio_processor.whisper_model.transcribe(
                                    combined,
                                    language="en",
                                    fp16=False,
                                    verbose=False
                                )
                                text = result['text'].strip()
                                if text:
                                    session.total_chunks += 1
                                    session.transcription.append(text)
                        except Exception as e:
                            print(f"⚠️ Final error: {e}")
                    
                    full_text = " ".join(session.transcription)
                    await websocket.send_text(json.dumps({
                        "type": "complete",
                        "transcription": full_text,
                        "chunks": session.total_chunks,
                        "words": len(full_text.split())
                    }))
                    print(f"⏹️ Stopped: {session_id}")
                    break
                
                elif command == "generate_soap":
                    full_text = " ".join(session.transcription)
                    if full_text.strip():
                        try:
                            soap_notes = soap_generator.generate(
                                transcription=full_text,
                                additional_context=session.patient_context
                            )
                            await websocket.send_text(json.dumps({
                                "type": "soap_notes",
                                "soap": soap_notes
                            }))
                            print(f"📋 SOAP generated: {session_id}")
                        except Exception as e:
                            await websocket.send_text(json.dumps({
                                "type": "error",
                                "message": str(e)
                            }))
                
            except json.JSONDecodeError:
                pass
            except Exception as e:
                print(f"❌ Error: {e}")
                
    except WebSocketDisconnect:
        print(f"❌ Disconnected: {session_id}")
        if session_id in active_sessions:
            if hasattr(active_sessions[session_id], 'accumulated_audio'):
                active_sessions[session_id].accumulated_audio = []
            del active_sessions[session_id]

# ===== STATUS ENDPOINT =====
@app.get("/api/status")
async def get_status():
    return {
        "status": "online",
        "whisper_loaded": audio_processor.whisper_model is not None,
        "sessions": len(active_sessions)
    }

@app.get("/")
async def root():
    return {
        "message": "SOAP Note Assistant API",
        "status": "running",
        "model": Config.GROK_MODEL,
        "whisper": Config.WHISPER_MODEL_SIZE
    }

if __name__ == "__main__":
    import uvicorn
    print("\n🚀 Starting SOAP Assistant API...")
    print(f"📍 http://localhost:8000")
    print(f"📊 Whisper: {Config.WHISPER_MODEL_SIZE}")
    print(f"🤖 Grok: {Config.GROK_MODEL}")
    print("="*60)
    uvicorn.run(app, host="0.0.0.0", port=8000)