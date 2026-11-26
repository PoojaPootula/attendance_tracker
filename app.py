from flask import Flask, request, render_template, redirect
from openpyxl import Workbook, load_workbook
from datetime import datetime
from dateutil.relativedelta import relativedelta
import os, mysql.connector


app = Flask(__name__)

db_config = {
    'host': 'ivy-db-server.mysql.database.azure.com',
    'user': 'ivyadmin',
    'password': 'Coll@bora7e',
    'database': 'attendance_db',
    'ssl_ca': 'DigiCertGlobalRootCA.crt.pem' 
}

conn = mysql.connector.connect(**db_config)
cursor = conn.cursor()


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
    return render_template('home.html', months=months)


@app.route('/attendance', methods=['GET', 'POST'])
def get_details():
    results = []
    # get details to write to excel
    if request.method == 'POST':
        name = request.form.get('name')
        flat = request.form.get('flat')
        member_id = request.form.get('id')
        purpose = request.form.get('purpose')
        action = request.form.get('action')

        if not all([name, flat, id, purpose, action]):
            return "Missing form data. Please fill all fields.", 400
        
        now = datetime.datetime.now()
        date = now.date()
        time = now.time()
        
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

    return render_template('templates/home.html', results=results)

def write_to_sheet(row_data):
    cursor.execute("""
        INSERT INTO attendance (name, flat, member_id, purpose, date, in_time)
        VALUES (%s, %s, %s, %s, %s, %s)
        """, row_data)
    
    conn.commit()
    cursor.close()
    conn.close()


def update_out_time(row_data):
    cursor.execute("""
        UPDATE attendance SET out_time = %s
        WHERE name = %s AND flat = %s AND member_id = %s AND purpose = %s AND date = %s AND out_time IS NULL
        """, row_data)
    
    conn.commit()
    cursor.close()
    conn.close()

def search_in_sheet(query, amenity, month):
    cursor.execute(""" SELECT * FROM attendance
                   WHERE name=? OR flat=?, (query, query)
                   """)
    results = cursor.fetchall()

    return results                 

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)