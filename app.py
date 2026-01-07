import os
import sqlite3
import pandas as pd
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from model import predict_recovery_probability, determine_priority

app = Flask(__name__)
app.secret_key = 'super_secret_fedex_key_change_this_in_prod'
app.config['UPLOAD_FOLDER'] = 'uploads'

# --- DATABASE SETUP ---
def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    
    # 1. Users Table
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                 id INTEGER PRIMARY KEY AUTOINCREMENT,
                 username TEXT UNIQUE NOT NULL,
                 password TEXT NOT NULL,
                 role TEXT NOT NULL,
                 full_name TEXT,
                 extra_info TEXT
                 )''')
    
    # 2. Cases Table
    c.execute('''CREATE TABLE IF NOT EXISTS cases (
                 id INTEGER PRIMARY KEY AUTOINCREMENT,
                 customer_name TEXT,
                 amount REAL,
                 days_overdue INTEGER,
                 customer_score INTEGER,
                 recovery_prob INTEGER,
                 priority TEXT,
                 status TEXT DEFAULT 'Open',
                 assigned_dca TEXT
                 )''')
    conn.commit()
    conn.close()

# --- SECURITY DECORATOR ---
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# --- AUTH ROUTES ---

@app.route('/')
def home():
    if 'user_id' in session:
        if session['role'] == 'admin':
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('dca_portal'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        role = request.form.get('role')
        full_name = request.form.get('full_name')
        
        # Dynamic field based on role
        extra_info = ""
        if role == 'admin':
            extra_info = request.form.get('employee_id', '')
        elif role == 'agent':
            extra_info = request.form.get('agency_code', '')

        # Use default hash method (safer than explicit sha256 in new Werkzeug)
        hashed_pw = generate_password_hash(password) 

        try:
            conn = get_db_connection()
            conn.execute('INSERT INTO users (username, password, role, full_name, extra_info) VALUES (?, ?, ?, ?, ?)',
                         (username, hashed_pw, role, full_name, extra_info))
            conn.commit()
            conn.close()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username already exists!', 'error')
            
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        conn.close()
        
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['role'] = user['role']
            session['name'] = user['full_name']
            
            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('dca_portal'))
        else:
            flash('Invalid username or password', 'error')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# --- DASHBOARD ROUTES ---

@app.route('/admin')
@login_required
def admin_dashboard():
    if session.get('role') != 'admin':
        return redirect(url_for('dca_portal'))
        
    conn = get_db_connection()
    cases = conn.execute('SELECT * FROM cases').fetchall()
    
    # Stats
    total_cases = len(cases)
    recovered_count = len([c for c in cases if c['status'] == 'Closed'])
    # Note: recovered amount needs calculation, not just count, but sticking to count for simplicity in this check
    recovered_value = sum(c['amount'] for c in cases if c['status'] == 'Closed')
    pending = total_cases - recovered_count
    total_amount = sum(c['amount'] for c in cases)
    
    conn.close()
    return render_template('admin_dashboard.html', cases=cases, 
                           total_cases=total_cases, recovered=recovered_value, 
                           pending=pending, total_amount=total_amount, name=session.get('name'))

@app.route('/dca')
@login_required
def dca_portal():
    if session.get('role') != 'agent':
        return redirect(url_for('admin_dashboard'))
        
    conn = get_db_connection()
    cases = conn.execute('SELECT * FROM cases WHERE status = "Open"').fetchall()
    conn.close()
    return render_template('dca_portal.html', cases=cases, name=session.get('name'))

@app.route('/upload', methods=['POST'])
@login_required
def upload_file():
    if 'file' not in request.files: 
        return redirect(url_for('admin_dashboard'))
    file = request.files['file']
    if file.filename == '': 
        return redirect(url_for('admin_dashboard'))

    if file:
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(filepath)
        
        try:
            df = pd.read_csv(filepath)
            conn = get_db_connection()
            c = conn.cursor()
            
            for index, row in df.iterrows():
                name = row.get('customer_name', 'Unknown')
                amount = row.get('amount', 0)
                days = row.get('days_overdue', 0)
                score = row.get('customer_score', 50) 
                
                prob = predict_recovery_probability(amount, days, score)
                priority = determine_priority(prob, amount)
                
                c.execute("INSERT INTO cases (customer_name, amount, days_overdue, customer_score, recovery_prob, priority) VALUES (?, ?, ?, ?, ?, ?)",
                         (name, amount, days, score, prob, priority))
            
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"CSV Error: {e}")
            
        os.remove(filepath) # Clean up file
        return redirect(url_for('admin_dashboard'))

@app.route('/update_case/<int:case_id>', methods=['POST'])
@login_required
def update_case(case_id):
    action = request.form.get('action')
    conn = get_db_connection()
    if action == 'resolve':
        conn.execute('UPDATE cases SET status = "Closed" WHERE id = ?', (case_id,))
    elif action == 'escalate':
        conn.execute('UPDATE cases SET priority = "ESCALATED", assigned_dca = "Senior Agent" WHERE id = ?', (case_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('dca_portal'))

if __name__ == '__main__':
    # Ensure upload folder exists
    if not os.path.exists('uploads'):
        os.makedirs('uploads')
    init_db()
    app.run(debug=True)