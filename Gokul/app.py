#!/usr/bin/env python3
"""
Healthcare Chatbot Flask Web Application
Complete frontend with login, registration, and dashboard
"""

from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
import sqlite3
import hashlib
import json
import re
from datetime import datetime
from difflib import SequenceMatcher
from typing import List, Dict, Any
from functools import wraps
import os

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this'  # Change this in production

# Add custom template filter for JSON parsing
@app.template_filter('from_json')
def from_json_filter(value):
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return []

# -----------------------------
# Enhanced Healthcare Chatbot (Backend)
# -----------------------------
base_symptoms = {
    "fever": {"emoji":"🤒","tablet":"Paracetamol","food":"Warm soups, citrus fruits","severity":"moderate", "synonyms": ["temperature", "hot", "burning"]},
    "headache": {"emoji":"🤕","tablet":"Ibuprofen","food":"Leafy greens, water","severity":"moderate", "synonyms": ["head pain", "migraine", "head ache"]},
    "cough": {"emoji":"😷","tablet":"Dextromethorphan syrup","food":"Honey, warm liquids","severity":"mild", "synonyms": ["coughing", "hack"]},
    "chest pain": {"emoji":"❤️‍🩹","tablet":"⚠️ SEEK IMMEDIATE MEDICAL ATTENTION","food":"Heart-healthy diet","severity":"severe", "synonyms": ["heart pain", "chest ache"]},
    "stomach pain": {"emoji":"🤢","tablet":"Antacid / Omeprazole","food":"BRAT diet (Banana, Rice, Applesauce, Toast)","severity":"moderate", "synonyms": ["belly pain", "stomach ache", "abdominal pain"]},
    "nausea": {"emoji":"🤮","tablet":"Ondansetron","food":"Ginger tea, clear fluids","severity":"mild", "synonyms": ["queasy", "sick feeling"]},
    "dizziness": {"emoji":"💫","tablet":"ORS","food":"Hydrating fluids, light snacks","severity":"moderate", "synonyms": ["lightheaded", "vertigo"]},
    "shortness of breath": {"emoji":"😮‍💨","tablet":"⚠️ SEEK EMERGENCY CARE IMMEDIATELY","food":"—","severity":"severe", "synonyms": ["breathing difficulty", "breathless"]},
    "fatigue": {"emoji":"😴","tablet":"Vitamin B12 complex","food":"Nuts, seeds, leafy greens","severity":"moderate", "synonyms": ["tired", "exhausted", "weakness"]},
    "sore throat": {"emoji":"😷","tablet":"Throat lozenges / Ibuprofen","food":"Warm tea with honey","severity":"mild", "synonyms": ["throat pain", "scratchy throat"]},
    "runny nose": {"emoji":"🤧","tablet":"Antihistamine","food":"Warm fluids, spicy foods","severity":"mild", "synonyms": ["stuffy nose", "nasal congestion"]},
    "back pain": {"emoji":"🩻","tablet":"NSAIDs / Muscle relaxant","food":"Anti-inflammatory foods (turmeric, berries)","severity":"moderate", "synonyms": ["backache", "spine pain"]},
    "joint pain": {"emoji":"🦴","tablet":"NSAIDs","food":"Omega-3 rich foods (fish, walnuts)","severity":"moderate", "synonyms": ["arthritis", "joint ache"]},
    "vomiting": {"emoji":"🤮","tablet":"Ondansetron","food":"Clear fluids only, then BRAT diet","severity":"moderate", "synonyms": ["throwing up", "puking"]},
    "diarrhea": {"emoji":"💩","tablet":"ORS / Probiotics","food":"BRAT diet, avoid dairy","severity":"moderate", "synonyms": ["loose stool", "upset stomach"]},
    "ear pain": {"emoji":"👂","tablet":"Pain reliever / See doctor if persistent","food":"Warm compress","severity":"moderate", "synonyms": ["earache", "ear infection"]},
    "eye pain": {"emoji":"👁️","tablet":"Lubricating eye drops","food":"Hydrating fluids","severity":"mild", "synonyms": ["eye ache", "eye strain"]},
    "skin rash": {"emoji":"🌺","tablet":"Antihistamine / Hydrocortisone cream","food":"Avoid known allergens","severity":"mild", "synonyms": ["rash", "skin irritation", "hives"]},
    "toothache": {"emoji":"🦷","tablet":"Ibuprofen / See dentist","food":"Soft foods, avoid hot/cold","severity":"moderate", "synonyms": ["tooth pain", "dental pain"]},
    "insomnia": {"emoji":"😴","tablet":"Melatonin (consult doctor)","food":"Chamomile tea, avoid caffeine","severity":"moderate", "synonyms": ["sleeplessness", "can't sleep"]},
    "anxiety": {"emoji":"😰","tablet":"Consult doctor for appropriate treatment","food":"Chamomile tea, limit caffeine","severity":"mild", "synonyms": ["worried", "panic", "stress"]},
    "depression": {"emoji":"😞","tablet":"Consult mental health professional","food":"Omega-3 foods, dark leafy greens","severity":"moderate", "synonyms": ["sad", "down", "hopeless"]},
    "palpitations": {"emoji":"💓","tablet":"⚠️ CONSULT DOCTOR IMMEDIATELY","food":"Limit caffeine and alcohol","severity":"severe", "synonyms": ["heart racing", "irregular heartbeat"]},
    "cold": {"emoji":"🥶","tablet":"Paracetamol, rest","food":"Warm soups, honey, vitamin C","severity":"mild", "synonyms": ["common cold", "sniffles"]},
    "flu": {"emoji":"🤒","tablet":"Rest, fluids, Paracetamol","food":"Clear broths, electrolyte drinks","severity":"moderate", "synonyms": ["influenza", "flu symptoms"]},
    "allergy": {"emoji":"🤧","tablet":"Antihistamine","food":"Avoid known allergens","severity":"mild", "synonyms": ["allergic reaction", "hay fever"]},
    "constipation": {"emoji":"💩","tablet":"Fiber supplements, stool softener","food":"High-fiber foods, prunes, water","severity":"mild", "synonyms": ["blocked", "hard stool"]},
}

class HealthcareChatbot:
    def __init__(self, db_path="healthcare_app.db"):
        self.db_path = db_path
        self.symptom_data = self._generate_symptom_variations()
        self._init_db()
        
        self.emergency_keywords = [
            "chest pain", "shortness of breath", "difficulty breathing", "heart attack",
            "stroke", "severe bleeding", "unconscious", "suicide", "overdose",
            "severe allergic reaction", "anaphylaxis", "choking", "severe burns"
        ]

    def _generate_symptom_variations(self):
        """Generate 100+ symptoms with variations"""
        symptom_data = {}
        symptom_counter = 0
        
        for base_name, base_info in base_symptoms.items():
            # Add base symptom
            symptom_data[base_name] = {
                "keywords": [base_name] + base_info.get("synonyms", []),
                "emoji": base_info["emoji"],
                "tablet": base_info["tablet"],
                "food": base_info["food"],
                "severity": base_info["severity"]
            }
            symptom_counter += 1
            
            # Create variations
            variations = [
                f"mild {base_name}",
                f"severe {base_name}",
                f"chronic {base_name}",
                f"acute {base_name}"
            ]
            
            for variation in variations:
                if symptom_counter >= 100:
                    break
                    
                severity = base_info["severity"]
                tablet = base_info["tablet"]
                
                if "severe" in variation:
                    severity = "severe"
                elif "mild" in variation:
                    severity = "mild"
                
                symptom_data[variation] = {
                    "keywords": [variation, base_name] + base_info.get("synonyms", []),
                    "emoji": base_info["emoji"],
                    "tablet": tablet,
                    "food": base_info["food"],
                    "severity": severity
                }
                symptom_counter += 1
        
        return symptom_data

    def _init_db(self):
        """Initialize database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Consultations table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS consultations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                user_input TEXT,
                symptoms TEXT,
                assessment TEXT,
                severity_level TEXT,
                emergency_flag BOOLEAN DEFAULT 0,
                timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        conn.commit()
        conn.close()

    def preprocess_text(self, text: str) -> str:
        """Enhanced text preprocessing"""
        text = text.lower()
        text = re.sub(r"[^\w\s\-']", " ", text)
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def similarity_score(self, str1: str, str2: str) -> float:
        """Calculate similarity between strings"""
        return SequenceMatcher(None, str1, str2).ratio()

    def identify_symptoms(self, text: str) -> List[str]:
        """Enhanced symptom identification"""
        text = self.preprocess_text(text)
        found_symptoms = []
        
        for symptom, data in self.symptom_data.items():
            for keyword in data["keywords"]:
                if keyword in text:
                    found_symptoms.append(symptom)
                    break
                elif len(keyword) > 3:
                    words_in_text = text.split()
                    for word in words_in_text:
                        if self.similarity_score(keyword, word) > 0.8:
                            found_symptoms.append(symptom)
                            break
        
        return list(set(found_symptoms))

    def check_emergency(self, text: str) -> bool:
        """Check if input contains emergency keywords"""
        text = self.preprocess_text(text)
        for emergency_word in self.emergency_keywords:
            if emergency_word in text:
                return True
        return False

    def assess_condition(self, symptoms: List[str]) -> List[Dict[str, Any]]:
        """Assess conditions"""
        results = []
        for symptom in symptoms:
            data = self.symptom_data[symptom]
            results.append({
                "symptom": symptom.replace("_", " ").title(),
                "emoji": data["emoji"],
                "tablet": data["tablet"],
                "food": data["food"],
                "severity": data["severity"]
            })
        
        severity_order = {"severe": 0, "moderate": 1, "mild": 2}
        results.sort(key=lambda x: severity_order.get(x["severity"], 3))
        
        return results

    def generate_response(self, user_input: str, user_id: int = None) -> Dict[str, Any]:
        """Generate response and save to database"""
        is_emergency = self.check_emergency(user_input)
        symptoms = self.identify_symptoms(user_input)
        
        if not symptoms:
            return {
                "response": "I couldn't identify specific symptoms. Please describe your symptoms more clearly.",
                "severity": "unknown",
                "emergency": False,
                "symptoms_found": []
            }
        
        assessments = self.assess_condition(symptoms)
        
        max_severity = max((a["severity"] for a in assessments), 
                          key=lambda x: {"severe": 3, "moderate": 2, "mild": 1}.get(x, 0))
        
        # Save to database if user is logged in
        if user_id:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO consultations 
                (user_id, user_input, symptoms, assessment, severity_level, emergency_flag) 
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                user_id,
                user_input,
                json.dumps([s["symptom"] for s in assessments]),
                json.dumps(assessments),
                max_severity,
                is_emergency
            ))
            conn.commit()
            conn.close()
        
        return {
            "response": assessments,
            "severity": max_severity,
            "emergency": is_emergency,
            "symptoms_found": [s["symptom"] for s in assessments]
        }

# Initialize chatbot
chatbot = HealthcareChatbot()

# -----------------------------
# Helper Functions
# -----------------------------
def hash_password(password):
    """Hash password using SHA-256"""
    return hashlib.sha256(password.encode()).hexdigest()

def login_required(f):
    """Decorator for routes that require login"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# -----------------------------
# Routes
# -----------------------------
@app.route('/')
def home():
    """Home page - redirect based on login status"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        password_hash = hash_password(password)
        
        conn = sqlite3.connect(chatbot.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT id, username, full_name FROM users WHERE username = ? AND password_hash = ?', 
                      (username, password_hash))
        user = cursor.fetchone()
        conn.close()
        
        if user:
            session['user_id'] = user[0]
            session['username'] = user[1]
            session['full_name'] = user[2]
            flash(f'Welcome back, {user[2] or user[1]}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password.', 'danger')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Registration page"""
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        full_name = request.form['full_name']
        password_hash = hash_password(password)
        
        conn = sqlite3.connect(chatbot.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('INSERT INTO users (username, email, password_hash, full_name) VALUES (?, ?, ?, ?)',
                          (username, email, password_hash, full_name))
            conn.commit()
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username or email already exists.', 'danger')
        finally:
            conn.close()
    
    return render_template('register.html')

@app.route('/dashboard')
@login_required
def dashboard():
    """Main dashboard"""
    # Get recent consultations
    conn = sqlite3.connect(chatbot.db_path)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT user_input, symptoms, severity_level, timestamp
        FROM consultations 
        WHERE user_id = ?
        ORDER BY timestamp DESC 
        LIMIT 5
    ''', (session['user_id'],))
    recent_consultations = cursor.fetchall()
    conn.close()
    
    return render_template('dashboard.html', 
                         recent_consultations=recent_consultations,
                         user_name=session.get('full_name', session.get('username')))

@app.route('/consult', methods=['POST'])
@login_required
def consult():
    """Handle symptom consultation via AJAX"""
    user_input = request.json.get('symptoms', '')
    
    if not user_input.strip():
        return jsonify({'error': 'Please describe your symptoms'})
    
    response = chatbot.generate_response(user_input, session['user_id'])
    
    return jsonify({
        'success': True,
        'assessments': response['response'],
        'severity': response['severity'],
        'emergency': response['emergency']
    })

@app.route('/history')
@login_required
def history():
    """View consultation history"""
    conn = sqlite3.connect(chatbot.db_path)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT user_input, symptoms, assessment, severity_level, emergency_flag, timestamp
        FROM consultations 
        WHERE user_id = ?
        ORDER BY timestamp DESC
    ''', (session['user_id'],))
    consultations = cursor.fetchall()
    conn.close()
    
    return render_template('history.html', consultations=consultations)

@app.route('/logout')
def logout():
    """Logout user"""
    session.clear()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('login'))

if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    if not os.path.exists('templates'):
        os.makedirs('templates')
    
    # Create static directory for CSS, JS, images
    if not os.path.exists('static'):
        os.makedirs('static')
        os.makedirs('static/css')
        os.makedirs('static/js')
        os.makedirs('static/img')
    
    print("🏥 Healthcare Chatbot Web Application Starting...")
    print("📁 Make sure to create the HTML templates in the 'templates/' folder")
    print("🎨 Add your logo to 'static/img/' folder")
    app.run(debug=True, host='0.0.0.0', port=5000)