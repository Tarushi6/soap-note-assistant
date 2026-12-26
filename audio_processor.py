# audio_processor.py
import numpy as np
import pyaudio
import threading
import queue
import time
from typing import Callable, Optional, Dict, Tuple
import os
import tempfile
from pathlib import Path
import whisper
from pydub import AudioSegment

class AudioProcessor:
    """Handles audio validation, conversion, and transcription"""
    
    def __init__(self, model_size: str = "base"):
        """
        Initialize the audio processor
        
        Args:
            model_size: Whisper model size (tiny, base, small, medium, large)
        """
        self.model_size = model_size
        self.whisper_model = None
        self.supported_formats = ['.mp3', '.wav', '.m4a', '.flac', '.ogg', '.mp4']
        
        # Real-time recording attributes
        self.sample_rate = 16000
        self.chunk_duration = 5  # seconds per chunk
        self.chunk_samples = int(self.sample_rate * self.chunk_duration)
        self.format = pyaudio.paInt16
        self.channels = 1
        self.chunk_size = 1024
        self.is_recording = False
        self.is_paused = False
        self.audio_queue = queue.Queue(maxsize=50)
        self.audio_buffer = []
        self.full_transcription = []
        self.transcription_chunks = []
        self.start_time = None
        self.total_seconds = 0
        self.chunks_processed = 0
        self.on_chunk_callback = None
        
              
    def load_model(self):
        """Load the Whisper model"""
        if not self.whisper_model:
            print(f"Loading Whisper {self.model_size} model...")
            self.whisper_model = whisper.load_model(self.model_size)
            print("✅ Whisper model loaded successfully!")
        return self.whisper_model
    
    def validate_audio(self, audio_path: str) -> Dict:
        """
        Validate audio file and get metadata
        
        Args:
            audio_path: Path to audio file
            
        Returns:
            Dictionary with audio metadata
        """
        audio_path = Path(audio_path)
        
        # Check if file exists
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
        
        # Check file extension
        if audio_path.suffix.lower() not in self.supported_formats:
            raise ValueError(f"Unsupported file format: {audio_path.suffix}. Supported: {self.supported_formats}")
        
        try:
            # Load audio for analysis
            audio = AudioSegment.from_file(str(audio_path))
            duration_minutes = len(audio) / 60000  # Convert milliseconds to minutes
            file_size_mb = audio_path.stat().st_size / (1024 * 1024)
            
            metadata = {
                'duration_minutes': round(duration_minutes, 2),
                'duration_seconds': round(len(audio) / 1000, 2),
                'channels': audio.channels,
                'sample_width': audio.sample_width,
                'frame_rate': audio.frame_rate,
                'file_size_mb': round(file_size_mb, 2),
                'file_name': audio_path.name,
                'file_extension': audio_path.suffix
            }
            
            # Validate duration
            if duration_minutes > 90:
                raise ValueError(f"Audio duration ({duration_minutes:.1f} min) exceeds 90-minute limit")
            
            return metadata
            
        except Exception as e:
            raise Exception(f"Error validating audio: {str(e)}")
    
    def convert_to_wav(self, audio_path: str) -> str:
        """
        Convert audio to WAV format for Whisper
        
        Args:
            audio_path: Path to audio file
            
        Returns:
            Path to converted WAV file
        """
        try:
            audio = AudioSegment.from_file(audio_path)
            
            # Create temporary WAV file
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp_file:
                tmp_path = tmp_file.name
                
            # Export as WAV with standard settings
            audio.export(
                tmp_path,
                format='wav',
                parameters=['-ac', '1', '-ar', '16000']  # Mono, 16kHz for Whisper
            )
            
            print(f"✅ Audio converted to WAV: {tmp_path}")
            return tmp_path
            
        except Exception as e:
            raise Exception(f"Error converting audio: {str(e)}")
    
    def transcribe(self, audio_path: str, language: str = "en") -> Dict:
        """
        Transcribe audio using Whisper
        
        Args:
            audio_path: Path to audio file
            language: Language code (en, es, fr, etc.)
            
        Returns:
            Dictionary with transcription and metadata
        """
        # Load model if not loaded
        self.load_model()
        
        print("🎤 Transcribing audio (this may take a few minutes)...")
        
        # Validate audio first
        metadata = self.validate_audio(audio_path)
        print(f"📊 Audio info: {metadata['duration_minutes']} minutes, {metadata['file_size_mb']} MB")
        
        # Convert to WAV if needed
        wav_path = self.convert_to_wav(audio_path)
        
        try:
            # Transcribe with Whisper
            result = self.whisper_model.transcribe(
                wav_path,
                language=language,
                task="transcribe",
                verbose=False,
                fp16=False  # Use FP32 for CPU compatibility
            )
            
            transcription_data = {
                'text': result['text'],
                'segments': result.get('segments', []),
                'language': result.get('language', language),
                'duration': metadata['duration_seconds']
            }
            
            print(f"✅ Transcription complete! {len(result['text'])} characters")
            return transcription_data
            
        except Exception as e:
            raise Exception(f"Error during transcription: {str(e)}")
        
        finally:
            # Clean up temporary file
            if os.path.exists(wav_path):
                os.unlink(wav_path)
    
    def start_real_time(self, on_chunk_callback: Optional[Callable] = None):
        """
        Start real-time microphone recording and transcription
        
        Args:
            on_chunk_callback: Function called with each transcribed chunk
        """
        if self.is_recording:
            print("⚠️ Already recording!")
            return
            
        self.on_chunk_callback = on_chunk_callback
        self.is_recording = True
        self.is_paused = False
        self.start_time = time.time()
        self.total_seconds = 0
        self.full_transcription = []
        self.transcription_chunks = []
        self.chunks_processed = 0
        self.audio_buffer = []
        
        # Clear any remaining items in queue
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break
        
        # Load model if not loaded
        self.load_model()
        
        # Start threads
        record_thread = threading.Thread(target=self._record_audio, daemon=True)
        transcribe_thread = threading.Thread(target=self._transcribe_chunks, daemon=True)
        
        record_thread.start()
        transcribe_thread.start()
        
        print("🎤 Real-time recording started...")
        print("📝 Speak into your microphone")
    
    def stop_real_time(self) -> Dict:
        """
        Stop real-time recording and return final transcript
        
        Returns:
            Dictionary with transcription results
        """
        if not self.is_recording:
            print("⚠️ Not currently recording!")
            return {}
            
        self.is_recording = False
        time.sleep(2)  # Wait for final chunks
        
        # Signal transcribe thread to stop
        try:
            self.audio_queue.put(None, timeout=1)
        except queue.Full:
            pass
        
        full_text = " ".join(self.full_transcription)
        
        result = {
            'text': full_text,
            'segments': self.transcription_chunks,
            'language': 'en',
            'duration': self.total_seconds,
            'chunks_processed': self.chunks_processed,
            'word_count': len(full_text.split())
        }
        
        print(f"\n✅ Recording stopped. {self.chunks_processed} chunks processed.")
        print(f"📝 Total words: {result['word_count']}")
        
        return result
    
    def pause_real_time(self):
        """Pause recording"""
        if not self.is_recording:
            print("⚠️ Not currently recording!")
            return
        self.is_paused = True
        print("⏸️ Paused")
    
    def resume_real_time(self):
        """Resume recording"""
        if not self.is_recording:
            print("⚠️ Not currently recording!")
            return
        self.is_paused = False
        print("▶️ Resumed")
    
    def get_progress(self) -> Dict:
        """Get current recording progress"""
        return {
            'duration_seconds': round(self.total_seconds, 1),
            'chunks_processed': self.chunks_processed,
            'words_so_far': len(" ".join(self.full_transcription).split()),
            'is_recording': self.is_recording,
            'is_paused': self.is_paused
        }
    
    def _record_audio(self):
        """Internal: Record from microphone"""
        p = pyaudio.PyAudio()
        stream = None
        
        try:
            stream = p.open(
                format=self.format,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                frames_per_buffer=self.chunk_size
            )
            
            print("🎙️ Recording... (speak now)")
            
            while self.is_recording:
                if not self.is_paused:
                    try:
                        data = stream.read(self.chunk_size, exception_on_overflow=False)
                        audio_int16 = np.frombuffer(data, dtype=np.int16)
                        audio_float32 = audio_int16.astype(np.float32) / 32768.0
                        self.audio_buffer.extend(audio_float32)
                        
                        if len(self.audio_buffer) >= self.chunk_samples:
                            chunk = np.array(self.audio_buffer[:self.chunk_samples])
                            try:
                                if not self.audio_queue.full():
                                    self.audio_queue.put(chunk, block=False)
                            except queue.Full:
                                pass
                            self.audio_buffer = self.audio_buffer[self.chunk_samples:]
                            self.total_seconds += self.chunk_duration
                    except Exception as e:
                        print(f"⚠️ Recording error: {e}")
                        time.sleep(0.1)
                else:
                    time.sleep(0.1)
                    
        except Exception as e:
            print(f"❌ Recording error: {e}")
        finally:
            if stream:
                stream.stop_stream()
                stream.close()
            p.terminate()
            print("🛑 Recording thread stopped")
    
    def _transcribe_chunks(self):
        """Internal: Process audio chunks"""
        print("🧠 Transcription thread started")
        
        while self.is_recording or not self.audio_queue.empty():
            try:
                audio_chunk = self.audio_queue.get(timeout=1)
                
                if audio_chunk is None:
                    break
                
                try:
                    result = self.whisper_model.transcribe(
                        audio_chunk,
                        language="en",
                        fp16=False,
                        verbose=False
                    )
                    
                    text = result['text'].strip()
                    
                    if text:
                        self.chunks_processed += 1
                        self.transcription_chunks.append(text)
                        self.full_transcription.append(text)
                        
                        # Call callback if provided
                        if self.on_chunk_callback:
                            try:
                                self.on_chunk_callback(text, self.chunks_processed)
                            except Exception as e:
                                print(f"⚠️ Callback error: {e}")
                        
                        # Display in real-time
                        timestamp = time.strftime("%H:%M:%S")
                        print(f"[{timestamp}] {text}")
                        
                except Exception as e:
                    print(f"⚠️ Transcription error: {e}")
                    
            except queue.Empty:
                continue
            except Exception as e:
                print(f"❌ Queue error: {e}")
                break
        
        print("🧠 Transcription thread stopped")
    
    def get_audio_preview(self, audio_path: str, duration_seconds: int = 10) -> str:
        """
        Get a preview of the audio for testing
        
        Args:
            audio_path: Path to audio file
            duration_seconds: Number of seconds to preview
            
        Returns:
            Path to preview file or error message
        """
        try:
            audio = AudioSegment.from_file(audio_path)
            preview = audio[:duration_seconds * 1000]
            
            preview_path = f"preview_{Path(audio_path).stem}.wav"
            preview.export(preview_path, format='wav')
            print(f"✅ Preview saved to: {preview_path}")
            return preview_path
        except Exception as e:
            error_msg = f"Error creating preview: {str(e)}"
            print(f"❌ {error_msg}")
            return error_msg


# Test the module
if __name__ == "__main__":
    processor = AudioProcessor()
    print("✅ AudioProcessor initialized successfully!")
    print(f"Supported formats: {processor.supported_formats}")
    
    # Test real-time recording (uncomment to test)
    # def print_chunk(text, chunk_num):
    #     print(f"Chunk {chunk_num}: {text[:50]}...")
    
    # processor.start_real_time(on_chunk_callback=print_chunk)
    # time.sleep(10)  # Record for 10 seconds
    # result = processor.stop_real_time()
    # print(f"\nFinal transcript: {result['text'][:200]}...")