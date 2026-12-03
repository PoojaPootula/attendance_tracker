from flask import Flask, request, render_template, redirect, session
from openpyxl import Workbook, load_workbook
from datetime import datetime
from dateutil.relativedelta import relativedelta
from dotenv import load_dotenv
from werkzeug.security import check_password_hash, generate_password_hash
import hmac
import os
import re
import mysql.connector
import uuid

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")

def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT")),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
        #ssl_ca='DigiCertGlobalRootCA.crt.pem'
    )


def get_last_n_months(n):
    today = datetime.today().replace(day=1)
    months = []

    for i in range(n):
        date = today - relativedelta(months=i)
        months.append(date.strftime('%b_%Y'))

    return months

def is_password_hash(stored_password):
    parts = stored_password.split("$")
    return (
        len(parts) == 3
        and parts[0].split(":", 1)[0] in {"scrypt", "pbkdf2"}
    )


def verify_password(stored_password, password):
    if is_password_hash(stored_password):
        return check_password_hash(stored_password, password)

    # Legacy accounts stored plaintext passwords before password hashing.
    return hmac.compare_digest(stored_password, password)


def password_strength_error(password):
    if len(password) < 12:
        return "Use at least 12 characters for your password."
    if len(password) > 128:
        return "Your password must be 128 characters or fewer."

    character_types = (
        re.search(r"[a-z]", password),
        re.search(r"[A-Z]", password),
        re.search(r"[0-9]", password),
        re.search(r"[^A-Za-z0-9]", password),
    )
    if sum(match is not None for match in character_types) < 3:
        return (
            "Include at least 3 of these: lowercase letters, uppercase "
            "letters, numbers, and symbols."
        )

    return None


def authenticate_user(mobile, password):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT resident_id, name, flat, password
            FROM residents
            WHERE mobile = %s AND status = 'approved'
        """, (mobile,))
        users = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    for user in users:
        stored_password = user["password"]
        if not stored_password or not verify_password(stored_password, password):
            continue

        if not is_password_hash(stored_password):
            upgraded_hash = generate_password_hash(password)
            upgrade_conn = get_db_connection()
            upgrade_cursor = upgrade_conn.cursor()
            try:
                upgrade_cursor.execute("""
                    UPDATE residents
                    SET password = %s
                    WHERE resident_id = %s AND password = %s
                """, (upgraded_hash, user["resident_id"], stored_password))
                upgrade_conn.commit()
            finally:
                upgrade_cursor.close()
                upgrade_conn.close()

        return user

    return None

def approve_resident(resident_id):

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE residents
        SET status = 'approved'
        WHERE resident_id = %s
    """,
    (resident_id,))

    conn.commit()

    cursor.close()
    conn.close()

def get_profile_details(resident_id):

    conn = get_db_connection()

    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT * FROM residents WHERE resident_id = %s
    """,
    (resident_id,))

    resident = cursor.fetchone()

    cursor.close()
    conn.close()

    return resident

def get_current_occupancy():
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT purpose, COUNT(*) AS count
        FROM attendance
        WHERE out_time IS NULL
        GROUP BY purpose
    """)

    occupancy = cursor.fetchall()

    cursor.close()
    conn.close()

    return occupancy

def get_max_capacities():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT amenity_name, max_capacity FROM amenities
    """)

    max_capacities = cursor.fetchall()

    cursor.close()
    conn.close()

    return max_capacities

def get_residents():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT resident_id, name
        FROM residents
        WHERE status = 'approved'
        ORDER BY name
    """)

    residents = cursor.fetchall()

    cursor.close()
    conn.close()

    return residents

def get_residents_by_flat(flat):

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT resident_id, name
        FROM residents
        WHERE flat = %s
        AND status = 'approved'
        ORDER BY name
    """,
    (flat,))
    
    residents = cursor.fetchall()

    cursor.close()
    conn.close()

    return residents


def get_amenities():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT amenity_id, amenity_name
        FROM amenities
    """)

    amenities = cursor.fetchall()

    cursor.close()
    conn.close()

    return amenities
    

def get_resident_details(resident_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT * FROM residents
        WHERE resident_id = %s
        """,
        (resident_id,)
    )

    resident = cursor.fetchone()

    cursor.close()
    conn.close()

    return resident

def get_pending_residents():

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT *
        FROM residents
        WHERE status = 'pending'
        ORDER BY name
    """)

    residents = cursor.fetchall()

    cursor.close()
    conn.close()

    return residents

def get_amenity_details(amenity_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT *
        FROM amenities
        WHERE amenity_id = %s
        """,
        (amenity_id,)
    )

    amenity = cursor.fetchone()

    cursor.close()
    conn.close()

    return amenity

def write_to_sheet(row_data):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO attendance (name, flat, member_id, purpose, date, in_time)
        VALUES (%s, %s, %s, %s, %s, %s)
        """, row_data)
    
    conn.commit()
    cursor.close()
    conn.close()


def update_out_time(row_data):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE attendance SET out_time = %s
        WHERE member_id = %s AND purpose = %s AND out_time IS NULL
        """, row_data)
    print("Rows updated:", cursor.rowcount)
    
    conn.commit()  
    cursor.close()
    conn.close()

def search_in_sheet(query, amenity, month):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
            SELECT * FROM attendance
            WHERE name=%s OR flat=%s
            """, (query, query)
            )
    results = cursor.fetchall()

    cursor.close()
    conn.close()

    return results

def is_checked_in(resident_id, amenity_name):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM attendance
        WHERE member_id = %s AND purpose = %s AND out_time IS NULL
        LIMIT 1
    """, (resident_id, amenity_name))

    result = cursor.fetchone()

    cursor.close()
    conn.close()

    return result is not None

def get_recent_activity(resident_id):

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            purpose,
            date,
            in_time,
            out_time
        FROM attendance
        WHERE member_id = %s
        ORDER BY date DESC, in_time DESC
        LIMIT 5
    """,
    (resident_id,))

    activities = cursor.fetchall()

    cursor.close()
    conn.close()
    return activities

def get_family_members(resident_id):

    conn = get_db_connection()

    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT * FROM family_members
        WHERE resident_id = %s
        AND active = TRUE
    """,
    (resident_id,))

    members = cursor.fetchall()

    cursor.close()
    conn.close()
    return members

def get_active_members(
    resident_id,
    amenity_name
):

    conn = get_db_connection()

    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT DISTINCT name FROM attendance
        WHERE member_id = %s AND purpose = %s
        AND out_time IS NULL
    """,
    (
        resident_id,
        amenity_name
    ))

    members = cursor.fetchall()

    cursor.close()
    conn.close()

    return members

@app.route('/')
def home():
    months = get_last_n_months(n=12)
    residents = []
    activities = []
    family_members = []
    flat_search=""
    amenities = get_amenities()
    occupancy = get_current_occupancy()
    logged_in_user = session.get('name')
    logged_in_flat = session.get('flat')
    resident_id=session.get('resident_id')

    max_capacity = get_max_capacities()
    capacity_map = {item['amenity_name']: item['max_capacity'] for item in max_capacity}

    for item in occupancy:
        item['max_capacity'] = capacity_map.get(item['purpose'], 0)
        if resident_id:
            item['checked_in'] = is_checked_in(resident_id, item['purpose'])

    if resident_id:
        activities = get_recent_activity(resident_id)

    if resident_id:
        family_members = get_family_members(resident_id)

    return render_template(
        'home.html',
        months=months,
        residents=residents,
        flat_search=flat_search,
        amenities=amenities,
        occupancy=occupancy,
        capacity_map=capacity_map,
        logged_in_user=logged_in_user,
        logged_in_flat=logged_in_flat,
        recent_activity=activities,
        family_members=family_members
    )

@app.route('/select-member', methods=['POST'])
def select_member():
    resident_id = session.get("resident_id")
    amenity_name = request.form.get("amenity_name")
    action = request.form.get("action")
    print("Action:", action)

    if action == "out":
        family_members = get_active_members(resident_id, amenity_name)
    else:
        family_members = get_family_members(resident_id)

    print(family_members)


    return render_template(
        "select_member.html",
        family_members=family_members,
        amenity_name=amenity_name,
        action=action
    )

@app.route('/family-checkin', methods=['POST'])
def family_checkin():
    selected_member = request.form.get("member")
    amenity_name = request.form.get("amenity_name")
    resident_id = session.get("resident_id")
    action = request.form.get("action")

    resident = get_resident_details(resident_id)
    flat = resident["flat"]
    member_id = resident["resident_id"]

    print(request.form)

    if selected_member == "Me":
        name = resident["name"]
    else:
        name = selected_member

    now = datetime.now()

    if action == "in":
        row = [name, flat, member_id, amenity_name, now.date(), now.time()]
        write_to_sheet(row)
    elif action == "out":
        row = [now.time(), member_id, amenity_name]
        update_out_time(row)

    return redirect("/")

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    flat = request.form.get("flat", "").strip()
    mobile = request.form.get("mobile", "").strip()
    password = request.form.get("password")
    resident_type = request.form.get("resident_type", "").strip()
    errors = []

    if not name:
        errors.append("Enter your full name.")
    elif len(name) > 100:
        errors.append("Your name must be 100 characters or fewer.")

    if not flat:
        errors.append("Enter your flat number.")
    elif len(flat) > 20:
        errors.append("Your flat number must be 20 characters or fewer.")

    if not re.fullmatch(r"[0-9]{7,15}", mobile):
        errors.append("Enter a mobile number with 7 to 15 digits.")

    if password is None:
        errors.append("Enter a password.")
    else:
        password_error = password_strength_error(password)
        if password_error:
            errors.append(password_error)

    if resident_type not in {"Owner", "Tenant"}:
        errors.append("Choose Owner or Tenant as your resident type.")

    if errors:
        return render_template(
            "register.html",
            errors=errors,
            name=name,
            flat=flat,
            mobile=mobile,
            resident_type=resident_type,
        ), 400

    resident_id = str(uuid.uuid4())[:8].upper()
    password_hash = generate_password_hash(password)

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO residents
        (
            resident_id,
            name,
            flat,
            mobile,
            password,
            resident_type,
            status,
            society_id
        )
        VALUES
        (
            %s, %s, %s, %s, %s, %s, %s, %s
        )
    """,
    (
        resident_id,
        name,
        flat,
        mobile,
        password_hash,
        resident_type,
        "pending",
        1
    ))

    conn.commit()

    cursor.close()
    conn.close()

    return render_template("register_success.html", name=name)

@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == "GET":
        return render_template("login.html")

    mobile = request.form.get("mobile")
    password = request.form.get("password")

    user = authenticate_user(mobile, password)

    if user:
        session['resident_id'] = user['resident_id']
        session['name'] = user['name']
        session['flat'] = user['flat']

        return redirect('/')

    return "Invalid Credentials!", 401

@app.route('/profile')
def profile():
    resident_id = session.get('resident_id')

    resident = get_profile_details(resident_id)
    family_members = get_family_members(resident_id)

    return render_template(
        'profile.html',
        resident=resident,
        family_members=family_members
    )


@app.route('/pending-residents')
def pending_residents():
    residents = get_pending_residents()

    return render_template(
        'pending_residents.html',
        residents=residents
    )


@app.route('/approve-resident/<resident_id>', methods=['POST'])
def approve_resident_route(resident_id):
    approve_resident(resident_id)

    return redirect('/pending-residents')


@app.route('/attendance', methods=['GET', 'POST'])
def get_details():
    results = []

    months = get_last_n_months(n=12)
    residents = []
    resident_message=""
    amenities = get_amenities()

    flat_search = request.args.get("flat_search", "").upper()
    if flat_search:
        residents = get_residents_by_flat(flat_search)

        if not residents:
            resident_message = (
                f"No approved residents found for Flat {flat_search}."
                f" Check the flat number or register as a new resident."
                )             

    if request.method == "POST":
        resident_id = request.form.get("resident_id")
        amenity_id = request.form.get("amenity_id")
        action = request.form.get("action")

        if not all([resident_id, amenity_id, action]):
            return "Missing form data", 400

        resident = get_resident_details(resident_id)
        amenity = get_amenity_details(amenity_id)

        name = resident["name"]
        flat = resident["flat"]
        member_id = resident["resident_id"]
        purpose = amenity["amenity_name"]

        now = datetime.now()
        date = now.date()
        time = now.time()

        if action == "in":
            row = [name, flat, member_id, purpose, date, time]
            write_to_sheet(row)
            return redirect("/")

        elif action == "out":
            row = [time, name, flat, member_id, purpose, date]
            update_out_time(row)
            return redirect("/")

    query = request.args.get("query")
    amenity = request.args.get("amenity")
    month = request.args.get("month")

    if query and amenity and month:
        results = search_in_sheet(query, amenity, month)

    return render_template(
        "home.html",
        results=results,
        months=months,
        residents=residents,
        flat_search=flat_search,
        resident_message=resident_message,
        amenities=amenities
    )

@app.route('/quick-checkin', methods=['POST'])
def quick_checkin():
    resident_id = session.get("resident_id")
    purpose = request.form.get("amenity_name")
    action = request.form.get("action")

    #if not resident_id:
    #   return redirect('/login')

    resident = get_resident_details(resident_id)
    name = resident["name"]
    flat = resident["flat"]
    member_id = resident["resident_id"]
    purpose = purpose

    if action == "in":
        now = datetime.now()
        row = [name, flat, member_id, purpose,
                now.date(), now.time()
            ]
        write_to_sheet(row)
    elif action == "out":
        now = datetime.now()
        row = [now.time(), member_id, purpose]
        update_out_time(row)

    return redirect('/')

    
@app.route('/logout')
def logout():

    session.clear()

    return redirect('/')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get("PORT", 5000)), debug=True) 