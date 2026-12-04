from . import database

def approve_resident(resident_id, society_id=None):

    conn = database.get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE residents
        SET status = 'approved'
        WHERE resident_id = %s
            AND status = 'pending'
            AND (%s IS NULL OR society_id = %s)
    """,
    (resident_id, society_id, society_id))
    approved = cursor.rowcount > 0

    conn.commit()

    cursor.close()
    conn.close()
    return approved

def reject_resident(resident_id, society_id=None):
    conn = database.get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE residents
        SET status = 'rejected'
        WHERE resident_id = %s AND status = 'pending'
            AND (%s IS NULL OR society_id = %s)
    """, (resident_id, society_id, society_id))

    updated = cursor.rowcount > 0
    conn.commit()
    cursor.close()
    conn.close()

    return updated

def get_profile_details(resident_id):

    conn = database.get_db_connection()

    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT r.*, s.society_name
        FROM residents r
        LEFT JOIN societies s ON s.society_id = r.society_id
        WHERE r.resident_id = %s
    """, (resident_id,))

    resident = cursor.fetchone()

    cursor.close()
    conn.close()

    return resident

def get_residents():
    conn = database.get_db_connection()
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

    conn = database.get_db_connection()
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

def get_resident_details(resident_id):
    conn = database.get_db_connection()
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

def get_pending_residents(society_id=None):

    conn = database.get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT r.*, r.created_at AS requested_at, s.society_name
        FROM residents r
        LEFT JOIN societies s ON s.society_id = r.society_id
        WHERE r.status = 'pending'
            AND (%s IS NULL OR r.society_id = %s)
        ORDER BY requested_at DESC
    """, (society_id, society_id))

    residents = cursor.fetchall()

    cursor.close()
    conn.close()

    return residents

def get_family_members(resident_id):

    conn = database.get_db_connection()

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
