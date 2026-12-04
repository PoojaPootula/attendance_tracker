from . import database

def get_admin_analytics():
    conn = database.get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            (
                SELECT COUNT(*)
                FROM attendance
                WHERE `date` = CURDATE()
            ) AS todays_checkins,
            (
                SELECT COALESCE(am.amenity_name, a.purpose)
                FROM attendance a
                LEFT JOIN amenities am ON am.amenity_id = a.amenity_id
                GROUP BY COALESCE(am.amenity_name, a.purpose)
                ORDER BY COUNT(*) DESC, COALESCE(am.amenity_name, a.purpose) ASC
                LIMIT 1
            ) AS most_popular_amenity,
            (
                SELECT COUNT(*)
                FROM residents
                WHERE status = 'approved'
            ) AS active_residents
    """)

    analytics = cursor.fetchone()

    cursor.close()
    conn.close()

    return analytics

def get_attendance_dashboard(period, start_date=None, end_date=None, amenity_filter=None):
    date_conditions = {
        "today": "a.`date` = CURDATE()",
        "last_7_days": (
            "a.`date` BETWEEN DATE_SUB(CURDATE(), INTERVAL 6 DAY) AND CURDATE()"
        ),
        "last_30_days": (
            "a.`date` BETWEEN DATE_SUB(CURDATE(), INTERVAL 29 DAY) AND CURDATE()"
        ),
        "custom": "a.`date` BETWEEN %s AND %s",
    }
    date_condition = date_conditions[period]
    date_parameters = (start_date, end_date) if period == "custom" else ()

    conn = database.get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT amenity_id, amenity_name
        FROM amenities
        ORDER BY amenity_name
    """)
    amenities = cursor.fetchall()
    amenity_by_name = {
        row["amenity_name"].casefold(): row
        for row in amenities
    }

    if amenity_filter is None:
        selected = amenity_by_name.get("gym")
        amenity_error = None
    elif not amenity_filter.strip():
        selected = None
        amenity_error = None
    else:
        selected = amenity_by_name.get(amenity_filter.strip().casefold())
        amenity_error = (
            "The selected amenity is not available."
            if selected is None
            else None
        )
    selected_amenity = selected["amenity_name"] if selected else None
    selected_amenity_id = selected["amenity_id"] if selected else None

    cursor.execute("""
        SELECT
            COUNT(CASE WHEN `date` = CURDATE() THEN 1 END) AS today_checkins,
            COUNT(
                CASE
                    WHEN `date` BETWEEN DATE_SUB(CURDATE(), INTERVAL 6 DAY) AND CURDATE()
                    THEN 1
                END
            ) AS last_7_days_checkins,
            COUNT(
                CASE
                    WHEN `date` BETWEEN DATE_SUB(CURDATE(), INTERVAL 29 DAY) AND CURDATE()
                    THEN 1
                END
            ) AS last_30_days_checkins
        FROM attendance
    """)
    summary = cursor.fetchone()

    cursor.execute(f"""
        SELECT am.amenity_name, COUNT(a.id) AS checkins
        FROM amenities am
        LEFT JOIN attendance a
            ON (
                a.amenity_id = am.amenity_id
                OR (
                    a.amenity_id IS NULL
                    AND LOWER(TRIM(a.purpose)) = LOWER(TRIM(am.amenity_name))
                )
            )
            AND {date_condition}
        GROUP BY am.amenity_id, am.amenity_name
        ORDER BY checkins ASC, am.amenity_name ASC
    """, date_parameters)
    underutilized_amenities = cursor.fetchall()

    activity_amenity_condition = ""
    activity_parameters = list(date_parameters)
    if selected_amenity:
        activity_amenity_condition = """
            AND (
                a.amenity_id = %s
                OR (
                    a.amenity_id IS NULL
                    AND LOWER(TRIM(a.purpose)) = LOWER(TRIM(%s))
                )
            )
        """
        activity_parameters.extend([selected_amenity_id, selected_amenity])

    cursor.execute(f"""
        SELECT
            a.name,
            a.flat,
            COALESCE(am.amenity_name, a.purpose) AS purpose,
            a.`date`,
            a.in_time,
            a.out_time
        FROM attendance a
        LEFT JOIN amenities am ON am.amenity_id = a.amenity_id
        WHERE {date_condition}
        {activity_amenity_condition}
        ORDER BY a.`date` DESC, a.in_time DESC
        LIMIT 50
    """, tuple(activity_parameters))
    recent_activity = cursor.fetchall()

    if selected_amenity:
        leaderboard_amenity_condition = """
            AND (
                a.amenity_id = %s
                OR (
                    a.amenity_id IS NULL
                    AND LOWER(TRIM(a.purpose)) = LOWER(TRIM(%s))
                )
            )
        """
        leaderboard_parameters = list(date_parameters) + [
            selected_amenity_id,
            selected_amenity,
        ]
    else:
        leaderboard_amenity_condition = ""
        leaderboard_parameters = list(date_parameters)

    cursor.execute(f"""
        SELECT a.name, a.flat, COUNT(*) AS checkins
        FROM attendance a
        WHERE {date_condition}
        {leaderboard_amenity_condition}
        GROUP BY a.name, a.flat
        ORDER BY checkins DESC, a.name ASC, a.flat ASC
        LIMIT 5
    """, tuple(leaderboard_parameters))
    most_active_residents = cursor.fetchall()

    cursor.execute("""
        SELECT
            a.id,
            a.name,
            a.flat,
            COALESCE(am.amenity_name, a.purpose) AS purpose,
            a.`date`,
            a.in_time,
            GREATEST(
                0,
                TIMESTAMPDIFF(
                    MINUTE,
                    TIMESTAMP(a.`date`, a.in_time),
                    CURRENT_TIMESTAMP
                )
            ) AS minutes_open
        FROM attendance a
        LEFT JOIN amenities am ON am.amenity_id = a.amenity_id
        WHERE a.out_time IS NULL
        ORDER BY a.`date` DESC, a.in_time DESC
    """)
    currently_inside = cursor.fetchall()

    cursor.close()
    conn.close()

    return {
        "amenities": amenities,
        "selected_amenity": selected_amenity,
        "amenity_error": amenity_error,
        "summary": summary,
        "underutilized_amenities": underutilized_amenities,
        "recent_activity": recent_activity,
        "most_active_residents": most_active_residents,
        "currently_inside": currently_inside,
        "period": period,
        "start_date": start_date or "",
        "end_date": end_date or "",
    }
