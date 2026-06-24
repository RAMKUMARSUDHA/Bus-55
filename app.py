from flask import Flask, render_template, request, redirect, url_for, flash, session
from functools import wraps
from datetime import datetime
import bcrypt
import os

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Initialize the Flask app
app = Flask(__name__, template_folder='templates', static_folder='static')
app.secret_key = os.environ.get('SECRET_KEY', os.urandom(24))

# --- Admin Configuration ---
ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', 'admin@naughty55.com')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'admin123')

# --- Twilio Configuration ---
TWILIO_ACCOUNT_SID = os.environ.get('TWILIO_ACCOUNT_SID')
TWILIO_AUTH_TOKEN = os.environ.get('TWILIO_AUTH_TOKEN')
TWILIO_PHONE_NUMBER = os.environ.get('TWILIO_PHONE_NUMBER')
YOUR_PHONE_NUMBER = os.environ.get('YOUR_PHONE_NUMBER')

twilio_client = None
try:
    from twilio.rest import Client
    if TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN:
        twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        print("[OK] Twilio client initialized successfully.")
    else:
        print("[INFO] Twilio credentials not found. SMS notifications disabled.")
except Exception as e:
    print(f"[WARN] Could not initialize Twilio client: {e}")
# --- End of Twilio Configuration ---


# --- Database Configuration ---
users_collection = None
complaints_collection = None
stops_collection = None
contacts_collection = None
settings_collection = None
db_type = "none"

# Attempt MongoDB connection
MONGO_URI = os.environ.get('MONGO_URI')
DB_NAME = os.environ.get('DB_NAME', 'namma_bus_db')

if MONGO_URI:
    try:
        from pymongo import MongoClient
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        db = client[DB_NAME]
        users_collection = db["users"]
        complaints_collection = db["complaints"]
        stops_collection = db["stops"]
        contacts_collection = db["contacts"]
        settings_collection = db["settings"]
        client.admin.command('ping')
        db_type = "mongodb"
        print("[OK] MongoDB Atlas connection successful.")
    except Exception as e:
        print(f"[WARN] MongoDB not reachable: {e}")
        users_collection = None
        complaints_collection = None
        stops_collection = None
        contacts_collection = None
        settings_collection = None

# Fall back to SQLite if MongoDB failed
if users_collection is None:
    print("[INFO] Switching to local SQLite database...")
    from db_helper import init_sqlite_db, SQLiteCollection
    init_sqlite_db()
    users_collection = SQLiteCollection("users")
    complaints_collection = SQLiteCollection("complaints")
    stops_collection = SQLiteCollection("stops")
    contacts_collection = SQLiteCollection("contacts")
    settings_collection = SQLiteCollection("settings")
    db_type = "sqlite"
    print("[OK] SQLite database ready. App is fully functional!")

print(f"[INFO] Using database: {db_type.upper()}")


# --- Auto-create Admin User & Seed Data ---
def seed_default_data():
    """Create admin account and seed default route/timing/contacts if empty."""
    try:
        # 1. Admin user
        if users_collection.find_one({'email': ADMIN_EMAIL}) is None:
            hashed = bcrypt.hashpw(ADMIN_PASSWORD.encode('utf-8'), bcrypt.gensalt())
            users_collection.insert_one({
                'fullname': 'Admin',
                'email': ADMIN_EMAIL,
                'password': hashed,
                'created_at': datetime.utcnow()
            })
            print(f"[OK] Admin user created: {ADMIN_EMAIL} / {ADMIN_PASSWORD}")
        else:
            print(f"[OK] Admin user exists: {ADMIN_EMAIL}")

        # 2. Stops & Arrival Timings
        if stops_collection.find_one() is None:
            default_stops = [
                {'stop_number': 1, 'stop_name': 'ராமபையலூர்', 'arrival_time': '07:05'},
                {'stop_number': 2, 'stop_name': 'கொளத்துபிரிவு', 'arrival_time': '07:15'},
                {'stop_number': 3, 'stop_name': 'CKP', 'arrival_time': '07:23'},
                {'stop_number': 4, 'stop_name': 'CKP பிரிவு', 'arrival_time': '07:28'},
                {'stop_number': 5, 'stop_name': 'உதயமரத்துமேடு', 'arrival_time': '07:32'},
                {'stop_number': 6, 'stop_name': 'திப்புசுல்தான் ரோடு', 'arrival_time': '07:36'},
                {'stop_number': 7, 'stop_name': 'JKP Mahal', 'arrival_time': '07:37'},
                {'stop_number': 8, 'stop_name': 'Colours Bakery', 'arrival_time': '07:40'},
                {'stop_number': 9, 'stop_name': 'வடக்குப்பேட்டை', 'arrival_time': '07:43'},
                {'stop_number': 10, 'stop_name': 'AK புதூர்', 'arrival_time': '07:48'}
            ]
            for stop in default_stops:
                stops_collection.insert_one(stop)
            print(f"[OK] Seeded {len(default_stops)} default bus stops.")
        else:
            print("[OK] Bus stops table/collection already seeded.")

        # 3. Settings (Trips)
        if settings_collection.find_one({'key': 'morning_trips'}) is None:
            settings_collection.insert_one({'key': 'morning_trips', 'value': '7:00 AM & 8:50 AM'})
            print("[OK] Seeded default morning_trips setting.")
        if settings_collection.find_one({'key': 'evening_trips'}) is None:
            settings_collection.insert_one({'key': 'evening_trips', 'value': '5:00 PM & 7:30 PM'})
            print("[OK] Seeded default evening_trips setting.")

        # 4. Contacts
        if contacts_collection.find_one() is None:
            default_contacts = [
                {
                    'name': 'Mr. Vijayakumar T',
                    'role': 'Bus Driver',
                    'phone': '+91 9952561437',
                    'email': 'naugthy55@gmail.com',
                    'avatar': '🚌',
                    'order_num': 1
                },
                {
                    'name': 'Mr. Ramkumar S',
                    'role': 'Bus Incharge',
                    'phone': '+91 7418519493',
                    'email': 'naugthy55@gmail.com',
                    'avatar': '👤',
                    'order_num': 2
                },
                {
                    'name': 'Mr. Jeeva S',
                    'role': 'Bus Incharge',
                    'phone': '+91 8667569824',
                    'email': 'naugthy55@gmail.com',
                    'avatar': '👤',
                    'order_num': 3
                }
            ]
            for contact in default_contacts:
                contacts_collection.insert_one(contact)
            print(f"[OK] Seeded {len(default_contacts)} default contacts.")
        else:
            print("[OK] Contacts table/collection already seeded.")

    except Exception as e:
        print(f"[WARN] Error seeding database: {e}")

seed_default_data()
# --- End of Database Configuration ---


# --- Decorators ---
def login_required(f):
    """Decorator to protect routes that require authentication."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'email' not in session:
            flash("Please log in to access this page.", "error")
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Decorator to protect admin-only routes."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'email' not in session or not session.get('is_admin') or session.get('email') != ADMIN_EMAIL:
            flash("Access denied. Administrator privileges required.", "error")
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function


# --- Context Processor ---
@app.context_processor
def inject_user():
    """Make current_user, is_admin, and admin_email available in all templates."""
    if 'email' in session and users_collection is not None:
        try:
            user = users_collection.find_one({'email': session['email']})
            is_admin = session.get('is_admin', False)
            return {'current_user': user, 'is_admin': is_admin, 'admin_email': ADMIN_EMAIL}
        except Exception:
            pass
    return {'current_user': None, 'is_admin': False, 'admin_email': ADMIN_EMAIL}


# ===== Public Routes =====

@app.route('/')
def index():
    """Landing/Login page."""
    if 'email' in session:
        if session.get('is_admin'):
            return redirect(url_for('admin_panel'))
        return redirect(url_for('home'))
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Handle user login."""
    if request.method == 'POST':
        email = request.form.get('username', '').strip()
        password = request.form.get('password', '').encode('utf-8')

        if email == ADMIN_EMAIL:
            flash("Admin logins are restricted on this page. Please use the admin portal.", "error")
            return redirect(url_for('index'))

        try:
            user = users_collection.find_one({'email': email})
        except Exception as e:
            flash("Database error. Please try again.", "error")
            return redirect(url_for('index'))

        if user and bcrypt.checkpw(password, user['password']):
            session['email'] = user['email']
            session['fullname'] = user.get('fullname', 'User')
            session['is_admin'] = False
            flash(f"Welcome back, {user.get('fullname', 'User')}!", "success")
            return redirect(url_for('home'))
        else:
            flash("Invalid email or password. Please try again.", "error")
            return redirect(url_for('index'))
    return render_template('index.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    """Handle new user registration."""
    if request.method == 'POST':
        fullname = request.form.get('fullname', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').encode('utf-8')

        if email == ADMIN_EMAIL:
            flash("Cannot register an administrator account.", "error")
            return redirect(url_for('register'))

        try:
            if users_collection.find_one({'email': email}):
                flash("An account with this email already exists.", "error")
                return redirect(url_for('register'))

            hashed_password = bcrypt.hashpw(password, bcrypt.gensalt())
            users_collection.insert_one({
                'fullname': fullname,
                'email': email,
                'password': hashed_password,
                'created_at': datetime.utcnow()
            })
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for('index'))
        except Exception as e:
            print(f"[ERROR] Registration failed: {e}")
            flash("Registration failed. Please try again.", "error")
            return redirect(url_for('register'))

    return render_template('register.html')


@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    """Handle administrator login."""
    if session.get('is_admin') and session.get('email') == ADMIN_EMAIL:
        return redirect(url_for('admin_panel'))

    if request.method == 'POST':
        email = request.form.get('username', '').strip()
        password = request.form.get('password', '').encode('utf-8')

        if email != ADMIN_EMAIL:
            flash("Only the system administrator is allowed to log in here.", "error")
            return redirect(url_for('index', role='admin'))

        try:
            admin_user = users_collection.find_one({'email': ADMIN_EMAIL})
            if admin_user and bcrypt.checkpw(password, admin_user['password']):
                session['email'] = ADMIN_EMAIL
                session['fullname'] = 'Administrator'
                session['is_admin'] = True
                flash("Welcome back, Administrator!", "success")
                return redirect(url_for('admin_panel'))
            else:
                flash("Invalid administrator credentials.", "error")
        except Exception as e:
            print(f"[ERROR] Admin login failed: {e}")
            flash("Authentication error. Please try again.", "error")

        return redirect(url_for('index', role='admin'))

    return redirect(url_for('index', role='admin'))


@app.route('/home')
@login_required
def home():
    """Main dashboard page."""
    try:
        stops = list(stops_collection.find().sort('stop_number', 1))
        
        # Get trip settings
        morning_setting = settings_collection.find_one({'key': 'morning_trips'})
        evening_setting = settings_collection.find_one({'key': 'evening_trips'})
        morning_trips = morning_setting['value'] if morning_setting else '7:00 AM & 8:50 AM'
        evening_trips = evening_setting['value'] if evening_setting else '5:00 PM & 7:30 PM'

        # Get first contact (driver)
        driver = contacts_collection.find_one({'order_num': 1})
        if not driver:
            # Fallback to any contact if order_num 1 doesn't exist
            driver = contacts_collection.find_one()
            
    except Exception as e:
        print(f"[ERROR] Home dashboard load failed: {e}")
        stops = []
        morning_trips = '7:00 AM & 8:50 AM'
        evening_trips = '5:00 PM & 7:30 PM'
        driver = None

    return render_template(
        'home.html',
        stops=stops,
        morning_trips=morning_trips,
        evening_trips=evening_trips,
        driver=driver
    )


@app.route('/logout')
def logout():
    """Log out the current user."""
    session.clear()
    flash("You have been logged out successfully.", "success")
    return redirect(url_for('index'))


@app.route('/submit_complaint', methods=['POST'])
@login_required
def submit_complaint():
    """Handle complaint submission with optional Twilio SMS notification."""
    name = request.form.get('name', '')
    complaint_text = request.form.get('complaint', '')

    try:
        complaints_collection.insert_one({
            'name': name,
            'complaint': complaint_text,
            'submitted_by': session.get('email'),
            'created_at': datetime.utcnow(),
            'status': 'Pending'
        })

        if twilio_client and TWILIO_PHONE_NUMBER and YOUR_PHONE_NUMBER:
            try:
                message_body = f"New Bus Complaint from: {name}\n\nComplaint: {complaint_text}"
                message = twilio_client.messages.create(
                    body=message_body,
                    from_=TWILIO_PHONE_NUMBER,
                    to=YOUR_PHONE_NUMBER
                )
                print(f"[SMS] Sent! SID: {message.sid}")
                flash("Your complaint has been submitted and a notification has been sent!", "success")
            except Exception as e:
                print(f"[WARN] Error sending SMS: {e}")
                flash("Your complaint was submitted, but the SMS notification could not be sent.", "warning")
        else:
            flash("Your complaint has been submitted successfully!", "success")
    except Exception as e:
        print(f"[ERROR] Complaint submission failed: {e}")
        flash("Could not submit complaint. Please try again.", "error")

    return redirect(url_for('home'))


@app.route('/my_complaints')
@login_required
def my_complaints():
    """Show the logged-in user's submitted complaints."""
    try:
        user_complaints = list(complaints_collection.find(
            {'submitted_by': session.get('email')}
        ).sort('created_at', -1))
    except Exception as e:
        print(f"[ERROR] Could not fetch complaints: {e}")
        user_complaints = []

    return render_template('my_complaints.html', complaints=user_complaints)


@app.route('/route')
@login_required
def route_page():
    """Bus route stops page."""
    try:
        stops = list(stops_collection.find().sort('stop_number', 1))
    except Exception as e:
        print(f"[ERROR] Could not fetch stops: {e}")
        stops = []
    return render_template('route.html', stops=stops)


@app.route('/timing')
@login_required
def timing():
    """Bus timing/timetable page."""
    try:
        stops = list(stops_collection.find().sort('stop_number', 1))
        morning_setting = settings_collection.find_one({'key': 'morning_trips'})
        evening_setting = settings_collection.find_one({'key': 'evening_trips'})
        morning_trips = morning_setting['value'] if morning_setting else '7:00 AM & 8:50 AM'
        evening_trips = evening_setting['value'] if evening_setting else '5:00 PM & 7:30 PM'
    except Exception as e:
        print(f"[ERROR] Could not fetch timings or settings: {e}")
        stops = []
        morning_trips = '7:00 AM & 8:50 AM'
        evening_trips = '5:00 PM & 7:30 PM'
    return render_template('timing.html', stops=stops, morning_trips=morning_trips, evening_trips=evening_trips)


@app.route('/contact')
@login_required
def contact():
    """Contact information page."""
    try:
        contacts = list(contacts_collection.find().sort('order_num', 1))
    except Exception as e:
        print(f"[ERROR] Could not fetch contacts: {e}")
        contacts = []
    return render_template('contact.html', contacts=contacts)


# ===== Admin Routes =====

@app.route('/admin')
@admin_required
def admin_panel():
    """Admin dashboard - manage users, complaints, routes, timings, and contacts."""
    try:
        all_users = list(users_collection.find())
        all_complaints = list(complaints_collection.find().sort('created_at', -1))
        all_stops = list(stops_collection.find().sort('stop_number', 1))
        all_contacts = list(contacts_collection.find().sort('order_num', 1))
        
        morning_setting = settings_collection.find_one({'key': 'morning_trips'})
        evening_setting = settings_collection.find_one({'key': 'evening_trips'})
        morning_trips = morning_setting['value'] if morning_setting else '7:00 AM & 8:50 AM'
        evening_trips = evening_setting['value'] if evening_setting else '5:00 PM & 7:30 PM'

        stats = {
            'total_users': len(all_users),
            'total_complaints': len(all_complaints),
            'pending': len([c for c in all_complaints if c.get('status') == 'Pending']),
            'resolved': len([c for c in all_complaints if c.get('status') == 'Resolved'])
        }
    except Exception as e:
        print(f"[ERROR] Admin dashboard load failed: {e}")
        all_users, all_complaints, all_stops, all_contacts = [], [], [], []
        morning_trips, evening_trips = '7:00 AM & 8:50 AM', '5:00 PM & 7:30 PM'
        stats = {'total_users': 0, 'total_complaints': 0, 'pending': 0, 'resolved': 0}

    return render_template(
        'admin.html',
        users=all_users,
        complaints=all_complaints,
        stops=all_stops,
        contacts=all_contacts,
        morning_trips=morning_trips,
        evening_trips=evening_trips,
        stats=stats
    )


@app.route('/admin/update_status', methods=['POST'])
@admin_required
def update_complaint_status():
    """Update a complaint's status (Pending/Resolved)."""
    complaint_id = request.form.get('complaint_id')
    new_status = request.form.get('status')

    try:
        if db_type == "mongodb":
            from bson.objectid import ObjectId
            complaints_collection.update_one(
                {'_id': ObjectId(complaint_id)},
                {'$set': {'status': new_status}}
            )
        else:
            complaints_collection.update_one(
                {'id': int(complaint_id)},
                {'$set': {'status': new_status}}
            )
        flash(f"Complaint status updated to '{new_status}'.", "success")
    except Exception as e:
        print(f"[ERROR] Status update failed: {e}")
        flash("Could not update complaint status.", "error")

    return redirect(url_for('admin_panel'))


@app.route('/admin/delete_user', methods=['POST'])
@admin_required
def delete_user():
    """Delete a user account."""
    email = request.form.get('email')

    if email == ADMIN_EMAIL:
        flash("Cannot delete the admin account.", "error")
    else:
        try:
            users_collection.delete_one({'email': email})
            flash(f"User '{email}' has been deleted.", "success")
        except Exception as e:
            print(f"[ERROR] User deletion failed: {e}")
            flash("Could not delete user.", "error")

    return redirect(url_for('admin_panel'))


@app.route('/admin/update_settings', methods=['POST'])
@admin_required
def update_trip_settings():
    """Update trip summaries (morning & evening)."""
    morning = request.form.get('morning_trips', '').strip()
    evening = request.form.get('evening_trips', '').strip()
    
    try:
        settings_collection.update_one({'key': 'morning_trips'}, {'$set': {'value': morning}})
        settings_collection.update_one({'key': 'evening_trips'}, {'$set': {'value': evening}})
        flash("Trip settings updated successfully.", "success")
    except Exception as e:
        print(f"[ERROR] Settings update failed: {e}")
        flash("Could not update trip settings.", "error")
        
    return redirect(url_for('admin_panel'))


@app.route('/admin/add_stop', methods=['POST'])
@admin_required
def add_stop():
    """Add a new stop."""
    stop_name = request.form.get('stop_name', '').strip()
    arrival_time = request.form.get('arrival_time', '').strip()
    stop_number = request.form.get('stop_number')

    try:
        stop_number = int(stop_number)
        stops_collection.insert_one({
            'stop_name': stop_name,
            'arrival_time': arrival_time,
            'stop_number': stop_number
        })
        flash(f"Stop '{stop_name}' added successfully.", "success")
    except Exception as e:
        print(f"[ERROR] Adding stop failed: {e}")
        flash("Could not add stop. Please check input.", "error")

    return redirect(url_for('admin_panel'))


@app.route('/admin/edit_stop', methods=['POST'])
@admin_required
def edit_stop():
    """Edit an existing stop."""
    stop_id = request.form.get('stop_id')
    stop_name = request.form.get('stop_name', '').strip()
    arrival_time = request.form.get('arrival_time', '').strip()
    stop_number = request.form.get('stop_number')

    try:
        stop_number = int(stop_number)
        if db_type == "mongodb":
            from bson.objectid import ObjectId
            stops_collection.update_one(
                {'_id': ObjectId(stop_id)},
                {'$set': {'stop_name': stop_name, 'arrival_time': arrival_time, 'stop_number': stop_number}}
            )
        else:
            stops_collection.update_one(
                {'id': int(stop_id)},
                {'$set': {'stop_name': stop_name, 'arrival_time': arrival_time, 'stop_number': stop_number}}
            )
        flash("Stop updated successfully.", "success")
    except Exception as e:
        print(f"[ERROR] Editing stop failed: {e}")
        flash("Could not update stop.", "error")

    return redirect(url_for('admin_panel'))


@app.route('/admin/delete_stop', methods=['POST'])
@admin_required
def delete_stop():
    """Delete a stop."""
    stop_id = request.form.get('stop_id')

    try:
        if db_type == "mongodb":
            from bson.objectid import ObjectId
            stops_collection.delete_one({'_id': ObjectId(stop_id)})
        else:
            stops_collection.delete_one({'id': int(stop_id)})
        flash("Stop deleted successfully.", "success")
    except Exception as e:
        print(f"[ERROR] Deleting stop failed: {e}")
        flash("Could not delete stop.", "error")

    return redirect(url_for('admin_panel'))


@app.route('/admin/add_contact', methods=['POST'])
@admin_required
def add_contact():
    """Add a new contact."""
    name = request.form.get('name', '').strip()
    role = request.form.get('role', '').strip()
    phone = request.form.get('phone', '').strip()
    email = request.form.get('email', '').strip()
    avatar = request.form.get('avatar', '').strip() or '👤'
    order_num = request.form.get('order_num')

    try:
        order_num = int(order_num)
        contacts_collection.insert_one({
            'name': name,
            'role': role,
            'phone': phone,
            'email': email,
            'avatar': avatar,
            'order_num': order_num
        })
        flash(f"Contact '{name}' added successfully.", "success")
    except Exception as e:
        print(f"[ERROR] Adding contact failed: {e}")
        flash("Could not add contact. Please check input.", "error")

    return redirect(url_for('admin_panel'))


@app.route('/admin/edit_contact', methods=['POST'])
@admin_required
def edit_contact():
    """Edit an existing contact."""
    contact_id = request.form.get('contact_id')
    name = request.form.get('name', '').strip()
    role = request.form.get('role', '').strip()
    phone = request.form.get('phone', '').strip()
    email = request.form.get('email', '').strip()
    avatar = request.form.get('avatar', '').strip() or '👤'
    order_num = request.form.get('order_num')

    try:
        order_num = int(order_num)
        update_data = {
            'name': name,
            'role': role,
            'phone': phone,
            'email': email,
            'avatar': avatar,
            'order_num': order_num
        }
        if db_type == "mongodb":
            from bson.objectid import ObjectId
            contacts_collection.update_one({'_id': ObjectId(contact_id)}, {'$set': update_data})
        else:
            contacts_collection.update_one({'id': int(contact_id)}, {'$set': update_data})
        flash("Contact updated successfully.", "success")
    except Exception as e:
        print(f"[ERROR] Editing contact failed: {e}")
        flash("Could not update contact.", "error")

    return redirect(url_for('admin_panel'))


@app.route('/admin/delete_contact', methods=['POST'])
@admin_required
def delete_contact():
    """Delete a contact."""
    contact_id = request.form.get('contact_id')

    try:
        if db_type == "mongodb":
            from bson.objectid import ObjectId
            contacts_collection.delete_one({'_id': ObjectId(contact_id)})
        else:
            contacts_collection.delete_one({'id': int(contact_id)})
        flash("Contact deleted successfully.", "success")
    except Exception as e:
        print(f"[ERROR] Deleting contact failed: {e}")
        flash("Could not delete contact.", "error")

    return redirect(url_for('admin_panel'))


if __name__ == '__main__':
    app.run(debug=True)
