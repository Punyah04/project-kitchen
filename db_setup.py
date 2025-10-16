import sqlite3

conn = sqlite3.connect("db.sqlite3")
c = conn.cursor()

# Add the 'role' column to the Users table if it doesn't exist
c.execute("""
    ALTER TABLE Users
    ADD COLUMN role TEXT DEFAULT 'user'
""")

conn.commit()
conn.close()
