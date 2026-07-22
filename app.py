from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
import sqlite3
import os
import hashlib
import secrets
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'  # Change this to a random secret key

# Database path (in same folder)
DB_PATH = os.path.join(os.path.dirname(__file__), "database.db")

# Function to connect to DB
def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Return dict-like rows
    # Enable datetime parsing
    conn.execute("PRAGMA table_info(messages)")
    return conn

# Initialize database with all required tables
def init_db():
    conn = sqlite3.connect(DB_PATH)
    
    # Users table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            first_name TEXT NOT NULL,
            middle_name TEXT,
            last_name TEXT NOT NULL,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone_number TEXT UNIQUE NOT NULL,
            date_of_birth DATE NOT NULL,
            profession TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Groups table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            invite_link TEXT UNIQUE NOT NULL,
            max_users INTEGER DEFAULT 50,
            created_by INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES users (id)
        )
    """)
    
    # Group members table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS group_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES groups (id),
            FOREIGN KEY (user_id) REFERENCES users (id),
            UNIQUE(group_id, user_id)
        )
    """)
    
    # Messages table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES groups (id),
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)
    
    conn.commit()
    conn.close()
    print("Database initialized successfully!")

# Helper function to check if user is logged in
def login_required(f):
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

# Helper function to generate invite link
def generate_invite_link():
    return secrets.token_urlsafe(16)

# -------------------
# HTML Routes
# -------------------
@app.route("/")

def home():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template("index.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email_or_phone = request.form["email_or_phone"]
        password = request.form["password"]
        
        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE email = ? OR phone_number = ?", 
            (email_or_phone, email_or_phone)
        ).fetchone()
        conn.close()
        
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['first_name'] = user['first_name']
            session['last_name'] = user['last_name']
            return redirect(url_for('dashboard'))
        else:
            return render_template("login.html", error="Invalid credentials")
    
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        # Get form data
        first_name = request.form["first_name"]
        middle_name = request.form.get("middle_name", "")
        last_name = request.form["last_name"]
        username = request.form["username"]
        email = request.form["email"]
        phone_number = request.form["phone_number"]
        date_of_birth = request.form["date_of_birth"]
        profession = request.form["profession"]
        password = request.form["password"]
        
        # Validate required fields
        if not all([first_name, last_name, username, email, phone_number, date_of_birth, profession, password]):
            return render_template("register.html", error="All required fields must be filled")
        
        # Hash password
        password_hash = generate_password_hash(password)
        
        try:
            conn = get_db_connection()
            conn.execute("""
                INSERT INTO users (first_name, middle_name, last_name, username, email, 
                                 phone_number, date_of_birth, profession, password_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (first_name, middle_name, last_name, username, email, 
                  phone_number, date_of_birth, profession, password_hash))
            conn.commit()
            conn.close()
            
            flash("Registration successful! Please login.", "success")
            return redirect(url_for('login'))
            
        except sqlite3.IntegrityError as e:
            error_msg = "Username, email, or phone number already exists"
            return render_template("register.html", error=error_msg)
    
    return render_template("register.html")

@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", username=session['first_name'])

@app.route("/profile")
@login_required
def profile():
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    conn.close()
    return render_template("profile.html", user=user)

@app.route("/edit_profile", methods=["GET", "POST"])
@login_required
def edit_profile():
    if request.method == "POST":
        # Get form data
        first_name = request.form["first_name"]
        middle_name = request.form.get("middle_name", "")
        last_name = request.form["last_name"]
        username = request.form["username"]
        email = request.form["email"]
        phone_number = request.form["phone_number"]
        date_of_birth = request.form["date_of_birth"]
        profession = request.form["profession"]
        
        # Validate required fields
        if not all([first_name, last_name, username, email, phone_number, date_of_birth, profession]):
            conn = get_db_connection()
            user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
            conn.close()
            return render_template("edit_profile.html", user=user, error="All required fields must be filled")
        
        try:
            conn = get_db_connection()
            
            # Check if username, email, or phone already exists for other users
            existing_user = conn.execute("""
                SELECT id FROM users 
                WHERE (username = ? OR email = ? OR phone_number = ?) AND id != ?
            """, (username, email, phone_number, session['user_id'])).fetchone()
            
            if existing_user:
                user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
                conn.close()
                return render_template("edit_profile.html", user=user, error="Username, email, or phone number already exists for another user")
            
            # Update user information
            conn.execute("""
                UPDATE users 
                SET first_name = ?, middle_name = ?, last_name = ?, username = ?, 
                    email = ?, phone_number = ?, date_of_birth = ?, profession = ?
                WHERE id = ?
            """, (first_name, middle_name, last_name, username, email, 
                  phone_number, date_of_birth, profession, session['user_id']))
            
            conn.commit()
            conn.close()
            
            # Update session data
            session['username'] = username
            session['first_name'] = first_name
            session['last_name'] = last_name
            
            flash("Profile updated successfully!", "success")
            return redirect(url_for('profile'))
            
        except sqlite3.IntegrityError as e:
            conn = get_db_connection()
            user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
            conn.close()
            return render_template("edit_profile.html", user=user, error="Username, email, or phone number already exists")
    
    # GET request - show edit form
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    conn.close()
    return render_template("edit_profile.html", user=user)

@app.route("/create_group", methods=["GET", "POST"])
@login_required
def create_group():
    if request.method == "POST":
        group_name = request.form["group_name"]
        max_users = request.form.get("max_users", 50)
        
        if not group_name:
            return render_template("create_group.html", error="Group name is required")
        
        invite_link = generate_invite_link()
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Create group
        cursor.execute("""
            INSERT INTO groups (name, invite_link, max_users, created_by)
            VALUES (?, ?, ?, ?)
        """, (group_name, invite_link, max_users, session['user_id']))
        
        group_id = cursor.lastrowid
        
        # Add creator as first member
        cursor.execute("""
            INSERT INTO group_members (group_id, user_id)
            VALUES (?, ?)
        """, (group_id, session['user_id']))
        
        conn.commit()
        conn.close()
        
        flash("Group created successfully!", "success")
        return redirect(url_for('chat_time'))
    
    return render_template("create_group.html")

@app.route("/join_group", methods=["GET", "POST"])
@login_required
def join_group():
    if request.method == "POST":
        invite_link = request.form["invite_link"]
        
        conn = get_db_connection()
        
        # Find group by invite link
        group = conn.execute("SELECT * FROM groups WHERE invite_link = ?", (invite_link,)).fetchone()
        
        if not group:
            conn.close()
            return render_template("join_group.html", error="Invalid invite link")
        
        # Check if user is already a member
        existing_member = conn.execute("""
            SELECT * FROM group_members WHERE group_id = ? AND user_id = ?
        """, (group['id'], session['user_id'])).fetchone()
        
        if existing_member:
            conn.close()
            return render_template("join_group.html", error="You are already a member of this group")
        
        # Check if group is full
        member_count = conn.execute("""
            SELECT COUNT(*) as count FROM group_members WHERE group_id = ?
        """, (group['id'],)).fetchone()['count']
        
        if member_count >= group['max_users']:
            conn.close()
            return render_template("join_group.html", error="Group is full")
        
        # Add user to group
        conn.execute("""
            INSERT INTO group_members (group_id, user_id)
            VALUES (?, ?)
        """, (group['id'], session['user_id']))
        
        conn.commit()
        conn.close()
        
        flash("Successfully joined the group!", "success")
        return redirect(url_for('chat_time'))
    
    return render_template("join_group.html")

@app.route("/chat_time")
@login_required
def chat_time():
    conn = get_db_connection()
    
    # Get user's groups with member count
    groups = conn.execute("""
        SELECT g.*, COUNT(gm.user_id) as member_count
        FROM groups g
        JOIN group_members gm ON g.id = gm.group_id
        WHERE g.id IN (
            SELECT group_id FROM group_members WHERE user_id = ?
        )
        GROUP BY g.id
        ORDER BY g.created_at DESC
    """, (session['user_id'],)).fetchall()
    
    conn.close()
    return render_template("chat_time.html", groups=groups)

@app.route("/chat/<int:group_id>")
@login_required
def chat(group_id):
    conn = get_db_connection()
    
    # Check if user is member of this group
    member = conn.execute("""
        SELECT * FROM group_members WHERE group_id = ? AND user_id = ?
    """, (group_id, session['user_id'])).fetchone()
    
    if not member:
        conn.close()
        flash("You are not a member of this group", "error")
        return redirect(url_for('chat_time'))
    
    # Get group info
    group = conn.execute("SELECT * FROM groups WHERE id = ?", (group_id,)).fetchone()
    
    # Get messages with user info
    messages = conn.execute("""
        SELECT m.*, u.first_name, u.last_name
        FROM messages m
        JOIN users u ON m.user_id = u.id
        WHERE m.group_id = ?
        ORDER BY m.created_at ASC
    """, (group_id,)).fetchall()
    
    conn.close()
    
    return render_template("chat.html", 
                         group=group, 
                         messages=messages, 
                         current_user_id=session['user_id'])

@app.route("/send_message", methods=["POST"])
@login_required
def send_message():
    data = request.json
    group_id = data.get("group_id")
    message_text = data.get("message")
    
    if not group_id or not message_text:
        return jsonify({"success": False, "error": "Missing data"}), 400
    
    conn = get_db_connection()
    
    # Check if user is member of this group
    member = conn.execute("""
        SELECT * FROM group_members WHERE group_id = ? AND user_id = ?
    """, (group_id, session['user_id'])).fetchone()
    
    if not member:
        conn.close()
        return jsonify({"success": False, "error": "Not a member of this group"}), 403
    
    # Insert message
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO messages (group_id, user_id, message)
        VALUES (?, ?, ?)
    """, (group_id, session['user_id'], message_text))
    
    message_id = cursor.lastrowid
    
    # Get the inserted message with user info
    message = conn.execute("""
        SELECT m.*, u.first_name, u.last_name
        FROM messages m
        JOIN users u ON m.user_id = u.id
        WHERE m.id = ?
    """, (message_id,)).fetchone()
    
    conn.commit()
    conn.close()
    
    return jsonify({
        "success": True,
        "message": {
            "id": message['id'],
            "group_id": message['group_id'],
            "user_id": message['user_id'],
            "message": message['message'],
            "created_at": message['created_at'],
            "first_name": message['first_name'],
            "last_name": message['last_name']
        }
    })

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for('home'))

# -------------------
# API Routes (for additional functionality)
# -------------------
@app.route("/api/users", methods=["GET"])
@login_required
def get_users():
    conn = get_db_connection()
    users = conn.execute("SELECT id, username, first_name, last_name, email FROM users").fetchall()
    conn.close()
    return jsonify([dict(row) for row in users])

@app.route("/api/groups/<int:group_id>/messages", methods=["GET"])
@login_required
def get_messages(group_id):
    conn = get_db_connection()
    
    # Check if user is member of this group
    member = conn.execute("""
        SELECT * FROM group_members WHERE group_id = ? AND user_id = ?
    """, (group_id, session['user_id'])).fetchone()
    
    if not member:
        conn.close()
        return jsonify({"error": "Not a member of this group"}), 403
    
    messages = conn.execute("""
        SELECT m.*, u.first_name, u.last_name
        FROM messages m
        JOIN users u ON m.user_id = u.id
        WHERE m.group_id = ?
        ORDER BY m.created_at ASC
    """, (group_id,)).fetchall()
    
    conn.close()
    return jsonify([dict(row) for row in messages])

# -------------------
# Run
# -------------------
if __name__ == "__main__":
    # Initialize database
    init_db()
    app.run(debug=True)
