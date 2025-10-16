# init_db.py
import sqlite3

DB_PATH = "db.sqlite3"

def init_db():
    con = sqlite3.connect(DB_PATH)
    c = con.cursor()

    # ตาราง Users (ถ้ายังไม่มีก็สร้าง)
    c.execute("""
    CREATE TABLE IF NOT EXISTS Users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT DEFAULT 'user',
        email TEXT,
        is_verified INTEGER DEFAULT 0,
        otp_code TEXT,
        otp_expires TEXT,
        reset_token TEXT,
        reset_expires TEXT
    )
    """)

    # MIGRATION: เพิ่มคอลัมน์โปรไฟล์ (ถ้ายังไม่มี)
    for col, typ in [
        ("height_cm", "REAL"),
        ("weight_kg", "REAL"),
        ("age", "INTEGER"),
        ("sex", "TEXT"),
        ("activity_level", "TEXT")
    ]:
        try:
            c.execute(f"ALTER TABLE Users ADD COLUMN {col} {typ}")
        except sqlite3.OperationalError:
            pass  # มีคอลัมน์แล้ว ไม่เป็นไร

    # วัตถุดิบ (ถ้าคุณยังใช้อยู่ใน /chat_logic.py)
    c.execute("""
    CREATE TABLE IF NOT EXISTS Ingredients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        name TEXT,
        quantity REAL,
        unit TEXT,
        expire_date TEXT
    )
    """)

    con.commit()
    con.close()
