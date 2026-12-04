from . import database

def maintenance_mode_enabled(value):
    if isinstance(value, str):
        return value.strip().casefold() in {
            "1",
            "true",
            "yes",
            "on",
            "under",
            "maint",
        }
    return bool(value)

def get_current_occupancy(include_inactive=False):
    conn = database.get_db_connection()
    cursor = conn.cursor(dictionary=True)
    active_filter = "" if include_inactive else "WHERE am.is_active = TRUE"

    cursor.execute(f"""
        SELECT
            am.amenity_id,
            am.amenity_name AS purpose,
            am.max_capacity,
            am.maintenance_mode,
            am.is_active,
            COUNT(a.id) AS count
        FROM amenities am
        LEFT JOIN attendance a
            ON (
                a.amenity_id = am.amenity_id
                OR (
                    a.amenity_id IS NULL
                    AND LOWER(TRIM(a.purpose)) = LOWER(TRIM(am.amenity_name))
                )
            )
            AND a.out_time IS NULL
        {active_filter}
        GROUP BY
            am.amenity_id,
            am.amenity_name,
            am.max_capacity,
            am.maintenance_mode,
            am.is_active
        ORDER BY am.amenity_name
    """)

    occupancy = cursor.fetchall()
    for amenity in occupancy:
        amenity["maintenance_mode"] = maintenance_mode_enabled(
            amenity["maintenance_mode"]
        )
        amenity["emoji"] = get_amenity_emoji(amenity["purpose"])

    cursor.close()
    conn.close()

    return occupancy

def get_amenity_emoji(amenity_name):
    name = str(amenity_name or "").strip().casefold()

    if "table tennis" in name or "ping pong" in name:
        return "🏓"
    if "tennis" in name:
        return "🎾"
    if "badminton" in name:
        return "🏸"
    if "pool" in name or "swim" in name:
        return "🏊"
    if "gym" in name or "fitness" in name:
        return "🏋️"
    if "carrom" in name or "chess" in name:
        return "♟"
    if "basketball" in name:
        return "🏀"
    if "football" in name or "soccer" in name:
        return "⚽"
    if "cricket" in name:
        return "🏏"
    if "yoga" in name:
        return "🧘"
    if "garden" in name or "park" in name:
        return "🌳"
    return "🏢"

def get_amenity_checkin_error(amenity_name=None, amenity_id=None):
    if amenity_id is None and (
        not isinstance(amenity_name, str) or not amenity_name.strip()
    ):
        return "Select a valid amenity."

    try:
        amenity_id = int(amenity_id) if amenity_id is not None else None
    except (TypeError, ValueError):
        return "Select a valid amenity."

    if amenity_id is not None:
        amenity = next(
            (
                item for item in get_current_occupancy()
                if item["amenity_id"] == amenity_id
            ),
            None,
        )
    else:
        if not isinstance(amenity_name, str):
            return "Select a valid amenity."
        amenity = next(
            (
                item for item in get_current_occupancy()
                if item["purpose"].strip().casefold() == amenity_name.strip().casefold()
            ),
            None,
        )
    if amenity is None:
        return "This amenity is not available."
    if amenity["maintenance_mode"]:
        return "This amenity is under maintenance. Check-in is disabled."
    if amenity["max_capacity"] is None or amenity["max_capacity"] < 1:
        return "Capacity is not configured for this amenity. Please contact the admin."
    if amenity["count"] >= amenity["max_capacity"]:
        return "This amenity is at capacity. Please wait for someone to check out."
    return None

def update_amenity_settings(amenity_id, max_capacity, maintenance_mode):
    conn = database.get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE amenities
        SET max_capacity = %s, maintenance_mode = %s
        WHERE amenity_id = %s
    """, (max_capacity, maintenance_mode, amenity_id))

    conn.commit()
    cursor.close()
    conn.close()

def add_amenity(amenity_name, max_capacity):
    conn = database.get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT amenity_id
        FROM amenities
        WHERE LOWER(TRIM(amenity_name)) = LOWER(%s)
        LIMIT 1
    """, (amenity_name,))
    if cursor.fetchone():
        cursor.close()
        conn.close()
        return False

    cursor.execute("""
        INSERT INTO amenities (amenity_name, max_capacity)
        VALUES (%s, %s)
    """, (amenity_name, max_capacity))
    conn.commit()
    cursor.close()
    conn.close()
    return True

def get_active_amenity_id(amenity_name):
    conn = database.get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT amenity_id
        FROM amenities
        WHERE is_active = TRUE
            AND LOWER(TRIM(amenity_name)) = LOWER(TRIM(%s))
        LIMIT 1
    """, (amenity_name,))
    result = cursor.fetchone()

    cursor.close()
    conn.close()
    return result[0] if result else None

def set_amenity_active(amenity_id, is_active):
    conn = database.get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE amenities
        SET is_active = %s
        WHERE amenity_id = %s
    """, (is_active, amenity_id))

    conn.commit()
    cursor.close()
    conn.close()

def get_amenities():
    conn = database.get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT amenity_id, amenity_name, max_capacity, maintenance_mode
        FROM amenities
        WHERE is_active = TRUE
        ORDER BY amenity_name
    """)

    amenities = cursor.fetchall()
    for amenity in amenities:
        amenity["emoji"] = get_amenity_emoji(amenity["amenity_name"])

    cursor.close()
    conn.close()

    return amenities

def get_amenity_details(amenity_id):
    conn = database.get_db_connection()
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
