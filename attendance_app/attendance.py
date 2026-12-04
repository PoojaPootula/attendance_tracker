from . import database

def write_to_sheet(row_data):
    conn = database.get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO attendance
            (name, flat, member_id, purpose, `date`, in_time, amenity_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, row_data)
    
    conn.commit()
    cursor.close()
    conn.close()

def update_out_time(out_time, member_id, purpose, name, amenity_id=None):
    conn = database.get_db_connection()
    cursor = conn.cursor()

    if amenity_id is None:
        cursor.execute("""
            UPDATE attendance SET out_time = %s
            WHERE member_id = %s AND purpose = %s AND name = %s AND out_time IS NULL
        """, (out_time, member_id, purpose, name))
    else:
        cursor.execute("""
            UPDATE attendance SET out_time = %s
            WHERE member_id = %s AND name = %s
                AND (
                    amenity_id = %s
                    OR (
                        amenity_id IS NULL
                        AND LOWER(TRIM(purpose)) = LOWER(TRIM(%s))
                    )
                )
                AND out_time IS NULL
        """, (out_time, member_id, name, amenity_id, purpose))
    print("Rows updated:", cursor.rowcount)
    
    conn.commit()  
    cursor.close()
    conn.close()

def close_open_attendance_by_id(attendance_id, out_time):
    conn = database.get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE attendance
        SET out_time = %s
        WHERE id = %s AND out_time IS NULL
    """, (out_time, attendance_id))
    closed = cursor.rowcount == 1

    conn.commit()
    cursor.close()
    conn.close()
    return closed

def search_in_sheet(query, amenity, month):
    conn = database.get_db_connection()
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

def is_checked_in(resident_id, amenity_name, amenity_id=None):
    conn = database.get_db_connection()
    cursor = conn.cursor()

    if amenity_id is None:
        cursor.execute("""
            SELECT * FROM attendance
            WHERE member_id = %s AND purpose = %s AND out_time IS NULL
            LIMIT 1
        """, (resident_id, amenity_name))
    else:
        cursor.execute("""
            SELECT * FROM attendance
            WHERE member_id = %s
                AND (amenity_id = %s OR (
                    amenity_id IS NULL
                    AND LOWER(TRIM(purpose)) = LOWER(TRIM(%s))
                ))
                AND out_time IS NULL
            LIMIT 1
        """, (resident_id, amenity_id, amenity_name))

    result = cursor.fetchone()

    cursor.close()
    conn.close()

    return result is not None

def get_family_activity_insights(resident_id):
    conn = database.get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            a.name,
            COALESCE(am.amenity_name, a.purpose) AS purpose,
            COUNT(*) AS visits_30_days,
            SUM(
                CASE
                    WHEN a.`date` >= DATE_SUB(CURDATE(), INTERVAL 6 DAY) THEN 1
                    ELSE 0
                END
            ) AS visits_this_week,
            SUM(
                CASE
                    WHEN a.`date` >= DATE_SUB(CURDATE(), INTERVAL 6 DAY) THEN
                        GREATEST(
                            0,
                            CASE
                                WHEN out_time IS NULL THEN TIMESTAMPDIFF(
                                    MINUTE,
                                    TIMESTAMP(a.`date`, a.in_time),
                                    CURRENT_TIMESTAMP
                                )
                                WHEN out_time < in_time THEN TIMESTAMPDIFF(
                                    MINUTE,
                                    TIMESTAMP(a.`date`, a.in_time),
                                    TIMESTAMP(
                                        DATE_ADD(a.`date`, INTERVAL 1 DAY),
                                        a.out_time
                                    )
                                )
                                ELSE TIMESTAMPDIFF(
                                    MINUTE,
                                    TIMESTAMP(a.`date`, a.in_time),
                                    TIMESTAMP(a.`date`, a.out_time)
                                )
                            END
                        )
                    ELSE 0
                END
            ) AS minutes_this_week
        FROM attendance a
        LEFT JOIN amenities am ON am.amenity_id = a.amenity_id
        WHERE a.member_id = %s
            AND a.`date` >= DATE_SUB(CURDATE(), INTERVAL 29 DAY)
        GROUP BY a.name, COALESCE(am.amenity_name, a.purpose)
    """,
    (resident_id,))

    usage_rows = cursor.fetchall()

    cursor.execute("""
        SELECT
            a.name,
            COALESCE(am.amenity_name, a.purpose) AS purpose,
            a.date,
            a.in_time,
            a.out_time
        FROM attendance a
        LEFT JOIN amenities am ON am.amenity_id = a.amenity_id
        WHERE a.member_id = %s
        ORDER BY a.`date` DESC, a.in_time DESC
        LIMIT 1
    """, (resident_id,))
    latest_visit = cursor.fetchone()

    member_visits = {}
    amenity_visits = {}
    visits_this_week = 0
    minutes_this_week = 0
    visits_30_days = 0
    for row in usage_rows:
        member_name = row["name"] or "Resident"
        amenity_name = row["purpose"] or "Amenity"
        visit_count = int(row["visits_30_days"] or 0)
        member_visits[member_name] = member_visits.get(member_name, 0) + visit_count
        amenity_visits[amenity_name] = amenity_visits.get(amenity_name, 0) + visit_count
        visits_30_days += visit_count
        visits_this_week += int(row["visits_this_week"] or 0)
        minutes_this_week += int(row["minutes_this_week"] or 0)

    most_active_member = None
    if member_visits:
        name, visit_count = sorted(
            member_visits.items(),
            key=lambda item: (-item[1], item[0]),
        )[0]
        most_active_member = {"name": name, "visits": visit_count}

    popular_amenity = None
    if amenity_visits:
        name, visit_count = sorted(
            amenity_visits.items(),
            key=lambda item: (-item[1], item[0]),
        )[0]
        popular_amenity = {"name": name, "visits": visit_count}

    cursor.close()
    conn.close()
    return {
        "visits_this_week": visits_this_week,
        "minutes_this_week": minutes_this_week,
        "visits_30_days": visits_30_days,
        "most_active_member": most_active_member,
        "popular_amenity": popular_amenity,
        "latest_visit": latest_visit,
    }

def get_active_members(
    resident_id,
    amenity_name,
    amenity_id=None,
):

    conn = database.get_db_connection()

    cursor = conn.cursor(dictionary=True)

    if amenity_id is None:
        cursor.execute("""
            SELECT DISTINCT name FROM attendance
            WHERE member_id = %s AND purpose = %s
                AND out_time IS NULL
        """, (resident_id, amenity_name))
    else:
        cursor.execute("""
            SELECT DISTINCT name FROM attendance
            WHERE member_id = %s
                AND (amenity_id = %s OR (
                    amenity_id IS NULL
                    AND LOWER(TRIM(purpose)) = LOWER(TRIM(%s))
                ))
                AND out_time IS NULL
        """, (resident_id, amenity_id, amenity_name))

    members = cursor.fetchall()

    cursor.close()
    conn.close()

    return members
