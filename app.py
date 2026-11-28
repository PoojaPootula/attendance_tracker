from flask import Flask, request, render_template, redirect
from openpyxl import Workbook, load_workbook
from datetime import datetime
from dateutil.relativedelta import relativedelta
from dotenv import load_dotenv
import os, mysql.connector

load_dotenv()

app = Flask(__name__)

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


@app.route('/')
def home():
    months = get_last_n_months(n=12)
    residents = get_residents()

    return render_template(
        'home.html',
        months=months,
        residents=residents
    )


@app.route('/attendance', methods=['GET', 'POST'])
def get_details():
    results = []
    
    # get details to write to excel
    if request.method == "POST":
        resident_id = request.form.get("resident_id")
        purpose = request.form.get("purpose")
        action = request.form.get("action")

        if not all([resident_id, purpose, action]):
            return "Missing form data", 400

        resident = get_resident_details(resident_id)

        name = resident["name"]
        flat = resident["flat"]
        member_id = resident["resident_id"]

        now = datetime.now()
        date = now.date()
        time = now.time()

    # Existing insert/update logic
        
        # if action == 'in':
        #     row = [name, flat, id, purpose, date_str, time_str, ""]
        #     write_to_sheet(row)
        #     return render_template('templates/success.html', amenity=f'{purpose} - Checked In')      
        # elif action == 'out':
        #     updated = update_out_time(name, flat, id, purpose, date_str, time_str)
        #     if updated:
        #         return render_template('templates/success.html', amenity=f'{purpose} - Checked Out')
        #     else:
        #         return "No matching check-in found for today."

        if action == 'in':
            row = [name, flat, member_id, purpose, date, time]
            write_to_sheet(row_data=row)
        elif action == 'out':
            row = [time, name, flat, member_id, purpose, date]
            update_out_time(row_data=row)
                           
            
    # get details to search the excel
    query = request.args.get('query')
    amenity = request.args.get('amenity')
    month = request.args.get('month')

    if query and amenity and month:
        results = search_in_sheet(query, amenity, month)
        months = get_last_n_months(n=12)
        residents = get_residents()

        return render_template('home.html',results=results,
            months=months, residents=residents )


def get_residents():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT resident_id, name
        FROM residents
        ORDER BY name
    """)

    residents = cursor.fetchall()

    cursor.close()
    conn.close()

    return residents

def get_resident_details(resident_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT *
        FROM residents
        WHERE resident_id = %s
        """,
        (resident_id,)
    )

    resident = cursor.fetchone()

    cursor.close()
    conn.close()

    return resident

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
        WHERE name = %s AND flat = %s AND member_id = %s AND purpose = %s AND date = %s AND out_time IS NULL
        """, row_data)
    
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

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000) 