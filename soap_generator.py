# soap_generator.py
import json
import requests
from typing import Dict, Optional, List
from datetime import datetime
import re

class SOAPGenerator:  # Keep same class name for compatibility
    """Generates SOAP notes from consultation transcripts using Groq"""
    
    def __init__(self, api_key: str, model: str = "openai/gpt-oss-120b", api_base: str = "https://api.groq.com/openai/v1"):
        """
        Initialize the SOAP generator with Grok
        
        Args:
            api_key: xAI API key
            model: Grok model to use (see console.x.ai)
            api_base: API endpoint base URL
        """
        self.api_key = api_key
        self.model = model
        self.api_base = api_base
        
    def label_speakers(self, transcription: str) -> str:
        """Ask the LLM to mark who said each sentence (guessed from text, not audio)"""
        system = (
            "Label each sentence of this consultation transcript as "
            "Doctor:, Patient: or Unknown:, one sentence per line. Keep the words "
            "exactly as they are. Do not add, remove or correct anything. "
            "Return only the transcript."
        )
        choice = self._call_grok_api(system, transcription)["choices"][0]
        text = (choice["message"].get("content") or "").strip()
        if choice.get("finish_reason") == "length" or not text:
            return transcription  # incomplete output, keep the original
        return text

    def generate(self, transcription: str, additional_context: Optional[str] = None) -> Dict:
        """
        Generate SOAP notes from transcription using Grok
        
        Args:
            transcription: Consultation transcript
            additional_context: Optional patient context
            
        Returns:
            Dictionary with SOAP notes
        """
        print("🤖 Generating SOAP notes with Groq...")
        
        # Prepare the prompt
        system_prompt = self._get_system_prompt()
        user_prompt = self._get_user_prompt(transcription, additional_context)
        
        try:
            # Call Grok API
            response = self._call_grok_api(system_prompt, user_prompt)
            
            # Parse response
            content = response.get('choices', [{}])[0].get('message', {}).get('content', '')
            
            # Try to parse as JSON
            try:
                soap_notes = self._parse_json_response(content)
            except:
                # Fallback to text parsing
                soap_notes = self._parse_text_response(content)
            
            # Add metadata
            soap_notes['metadata'] = {
                'generated_at': datetime.now().isoformat(),
                'model_used': self.model,
                'transcription_length': len(transcription),
                'version': '1.0',
                'provider': 'Groq'
            }
            
            print("✅ SOAP notes generated successfully with Groq!")
            return soap_notes
            
        except Exception as e:
            raise Exception(f"Error generating SOAP notes with Groq: {str(e)}")
    
    def _call_grok_api(self, system_prompt: str, user_prompt: str) -> Dict:
        """
        Call the Grok API (xAI)
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 0.3,
            "max_tokens": 2000
        }
        
        response = requests.post(
            f"{self.api_base}/chat/completions",
            headers=headers,
            json=payload,
            timeout=120
        )
        
        if response.status_code != 200:
            raise Exception(f"Groq API error: {response.status_code} - {response.text}")
        
        return response.json()
    
    def _get_system_prompt(self) -> str:
        """Get the system prompt for Grok"""
        return """
        You are a medical AI assistant specialized in creating SOAP notes from 
        doctor-patient consultation transcripts.
        
        Create comprehensive, professional SOAP notes following the standard format:
        
        SOAP Structure:
        1. Subjective: What the patient reports (symptoms, history, concerns)
           - Chief complaint
           - History of Presenting Illness (HPI)
           - Past Medical History (PMH)
           - Medications
           - Allergies
           - Social history
           - Family history
        
        2. Objective: Observable findings (vital signs, exam results)
           - Vital signs
           - Physical examination
           - Diagnostic tests/lab results
        
        3. Assessment: Clinical analysis
           - Diagnosis
           - Differential diagnoses (list)
           - Clinical reasoning
        
        4. Plan: Treatment and management
           - Treatment plan
           - Medications prescribed
           - Referrals
           - Follow-up schedule
           - Patient education
        
        Guidelines:
        - Use proper medical terminology
        - Be concise but comprehensive
        - Only include information present in the transcript
        - Do not add assumptions
        - If something is not in the transcript, write "Not mentioned"
        - Format clearly with headers
        - Be accurate and factual
        """
    
    def _get_user_prompt(self, transcription: str, context: Optional[str]) -> str:
        """Get the user prompt with transcription"""
        context_text=""
        if context:
            context_text = f"Additional Patient Context: {context}\n"

        prompt = f"""
        Based on the following doctor-patient consultation transcript, create detailed SOAP notes.
        
        {context_text}
        Consultation Transcript:
        {transcription}
        
        Return the SOAP notes in JSON format with this structure:
        {{
            "subjective": {{
                "chief_complaint": "",
                "history_presenting_illness": "",
                "past_medical_history": "",
                "medications": "",
                "allergies": "",
                "social_history": "",
                "family_history": ""
            }},
            "objective": {{
                "vital_signs": "",
                "physical_examination": "",
                "diagnostic_tests": ""
            }},
            "assessment": {{
                "diagnosis": "",
                "differential_diagnoses": [],
                "clinical_reasoning": ""
            }},
            "plan": {{
                "treatment": "",
                "medications_prescribed": "",
                "referrals": "",
                "follow_up": "",
                "patient_education": ""
            }}
        }}
        """
        return prompt
    
    def _parse_json_response(self, content: str) -> Dict:
        """Parse JSON response from Grok"""
        # Try to extract JSON from markdown code blocks
        json_match = re.search(r'```json\s*(.*?)\s*```', content, re.DOTALL)
        if json_match:
            content = json_match.group(1)
        
        return json.loads(content)
    
    def _parse_text_response(self, text: str) -> Dict:
        """Parse text response if JSON fails"""
        sections = {
            'subjective': {
                'chief_complaint': '',
                'history_presenting_illness': '',
                'past_medical_history': '',
                'medications': '',
                'allergies': '',
                'social_history': '',
                'family_history': ''
            },
            'objective': {
                'vital_signs': '',
                'physical_examination': '',
                'diagnostic_tests': ''
            },
            'assessment': {
                'diagnosis': '',
                'differential_diagnoses': [],
                'clinical_reasoning': ''
            },
            'plan': {
                'treatment': '',
                'medications_prescribed': '',
                'referrals': '',
                'follow_up': '',
                'patient_education': ''
            }
        }
        
        current_section = None
        for line in text.split('\n'):
            line = line.strip()
            if not line:
                continue
            
            lower_line = line.lower()
            
            # Detect section headers
            if any(word in lower_line for word in ['subjective', 'chief complaint']):
                current_section = 'subjective'
                continue
            elif any(word in lower_line for word in ['objective', 'vital sign']):
                current_section = 'objective'
                continue
            elif any(word in lower_line for word in ['assessment', 'diagnosis']):
                current_section = 'assessment'
                continue
            elif any(word in lower_line for word in ['plan', 'treatment']):
                current_section = 'plan'
                continue
            
            # Add content to current section
            if current_section and line and not line.startswith('-'):
                if current_section in sections:
                    if isinstance(sections[current_section], dict):
                        for key in sections[current_section]:
                            if not sections[current_section][key]:
                                sections[current_section][key] = line
                                break
                    else:
                        sections[current_section] = line
        
        return sections