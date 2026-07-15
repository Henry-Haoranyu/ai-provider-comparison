from flask import Flask, request, session, redirect, url_for, render_template, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from google.cloud import ndb
from g4f.client import Client
from g4f.Provider import Yqcloud, PollinationsAI, OperaAria
import os
import secrets
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

app = Flask(__name__)
PROVIDERS = {
    "Yqcloud": {
        "provider": Yqcloud,
        "model": "gpt-4"
    },
    "PollinationsAI": {
        "provider": PollinationsAI,
        "model": "openai"
    },
    "OperaAria": {
        "provider": OperaAria,
        "model": "aria"
    }
}

app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(16))

# Initialize NDB client
ndb_client = ndb.Client()

# Main Class
class User(ndb.Model):
    """User model for storing user credentials"""
    username = ndb.StringProperty(required=True)
    email = ndb.StringProperty(required=True)
    password_hash = ndb.StringProperty(required=True)
    created_at = ndb.DateTimeProperty(auto_now_add=True)

def get_user_by_username(username):
    """Get user by username"""
    with ndb_client.context():
        return User.query(User.username == username).get()

def get_user_by_email(email):
    """Get user by email"""
    with ndb_client.context():
        return User.query(User.email == email).get()

def create_user(username, email, password):
    """Create new user"""
    with ndb_client.context():
        user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password)
        )
        user.put()
        return user

@app.route('/')
def home():
    """Home page"""
    if 'user_id' in session:
        with ndb_client.context():
            user = User.get_by_id(session['user_id'])
            return render_template('dashboard.html', user=user)
    return render_template('home.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form['email'].strip()
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        # Validation
        if not username or not email or not password:
            flash('All fields are required', 'error')
            return render_template('register.html')
        
        if password != confirm_password:
            flash('Passwords do not match', 'error')
            return render_template('register.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters', 'error')
            return render_template('register.html')
        
        # Check if user already exists
        if get_user_by_username(username):
            flash('Username already exists', 'error')
            return render_template('register.html')
        
        if get_user_by_email(email):
            flash('Email already registered', 'error')
            return render_template('register.html')
        
        # Create user
        try:
            user = create_user(username, email, password)
            session['user_id'] = user.key.id()
            flash('Registration successful! Welcome!', 'success')
            return redirect(url_for('home'))
        except Exception as e:
            flash('Registration failed. Please try again.', 'error')
            return render_template('register.html')
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        
        if not username or not password:
            flash('Username and password are required', 'error')
            return render_template('login.html')
        
        user = get_user_by_username(username)
        
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.key.id()
            flash('Login successful!', 'success')
            return redirect(url_for('home'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    """User logout"""
    session.pop('user_id', None)
    flash('You have been logged out', 'info')
    return redirect(url_for('home'))

@app.route('/profile')
def profile():
    """User profile page"""
    if 'user_id' not in session:
        flash('Please login to view your profile', 'error')
        return redirect(url_for('login'))
    
    with ndb_client.context():
        user = User.get_by_id(session['user_id'])
        if not user:
            session.pop('user_id', None)
            flash('User not found', 'error')
            return redirect(url_for('login'))
        
        return render_template('profile.html', user=user)


def call_provider(provider_name, provider_config, prompt):
    """Call one g4f provider and return a standardized result."""
    start_time = time.perf_counter()

    try:
        client = Client(provider=provider_config["provider"])

        response = client.chat.completions.create(
            model=provider_config["model"],
            messages=[
                {"role": "user", "content": prompt}
            ],
            timeout=60
        )

        elapsed = time.perf_counter() - start_time
        answer = response.choices[0].message.content

        return {
            "provider": provider_name,
            "model": provider_config["model"],
            "success": True,
            "answer": answer,
            "response_time": round(elapsed, 2),
            "error": None
        }

    except Exception as error:
        elapsed = time.perf_counter() - start_time

        return {
            "provider": provider_name,
            "model": provider_config["model"],
            "success": False,
            "answer": None,
            "response_time": round(elapsed, 2),
            "error": f"{type(error).__name__}: {error}"
        }


@app.route("/ask", methods=["POST"])
def ask():
    if "user_id" not in session:
        return jsonify({"error": "Please login"}), 401

    data = request.get_json(silent=True) or {}
    prompt = data.get("message", "").strip()

    if not prompt:
        return jsonify({"error": "Empty message"}), 400

    results = {}

    # Call all providers at the same time instead of waiting sequentially.
    with ThreadPoolExecutor(max_workers=len(PROVIDERS)) as executor:
        futures = {
            executor.submit(
                call_provider,
                provider_name,
                provider_config,
                prompt
            ): provider_name
            for provider_name, provider_config in PROVIDERS.items()
        }

        for future in as_completed(futures):
            provider_name = futures[future]

            try:
                results[provider_name] = future.result()
            except Exception as error:
                results[provider_name] = {
                    "provider": provider_name,
                    "model": PROVIDERS[provider_name]["model"],
                    "success": False,
                    "answer": None,
                    "response_time": None,
                    "error": f"{type(error).__name__}: {error}"
                }

    # Preserve a consistent display order.
    ordered_results = [
        results[name]
        for name in PROVIDERS
        if name in results
    ]

    return jsonify({
        "message": prompt,
        "results": ordered_results
    })


if __name__ == '__main__':
    app.run(debug=True)