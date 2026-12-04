from . import database

def get_current_announcement():
    conn = database.get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT announcement_id, title, message, created_by, created_at
        FROM announcements
        WHERE active = TRUE
        ORDER BY created_at DESC, announcement_id DESC
        LIMIT 1
    """)

    announcement = cursor.fetchone()

    cursor.close()
    conn.close()

    return announcement

def save_announcement(title, message, created_by):
    conn = database.get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE announcements
        SET active = FALSE
        WHERE active = TRUE
    """)

    cursor.execute("""
        INSERT INTO announcements (title, message, created_by, active)
        VALUES (%s, %s, %s, TRUE)
    """, (title, message, created_by))

    conn.commit()
    cursor.close()
    conn.close()

def clear_announcement():
    conn = database.get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE announcements
        SET active = FALSE
        WHERE active = TRUE
    """)

    conn.commit()
    cursor.close()
    conn.close()
