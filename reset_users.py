import sqlite3

# เชื่อมต่อไปที่ฐานข้อมูล
conn = sqlite3.connect("db.sqlite3")
c = conn.cursor()

# ลบข้อมูลผู้ใช้ทั้งหมด
c.execute("DELETE FROM Users")

# ถ้าต้องการลบวัตถุดิบของผู้ใช้ทั้งหมดด้วย ให้เปิดคอมเมนต์บรรทัดนี้
# c.execute("DELETE FROM Ingredients")

conn.commit()
conn.close()

print("✅ ลบข้อมูล Users เรียบร้อยแล้ว!")
