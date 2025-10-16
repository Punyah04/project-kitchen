import sqlite3
from utils.menu_logic import suggest_recipes


def chatbot_reply(user_id, message):
    message = message.lower().strip()

    if message.startswith("เพิ่มวัตถุดิบ:"):
        return add_ingredient(user_id, message)

    elif message.startswith("ลบวัตถุดิบ:"):
        return remove_ingredient(user_id, message)

    elif "เหลืออะไร" in message or "วัตถุดิบ" in message:
        return show_ingredients(user_id)

    elif "อยากกิน" in message or "เมนูแนะนำ" in message:
        return suggest_menu(user_id)

    elif "ต้องซื้อ" in message or "ของขาด" in message:
        return check_missing_items(user_id)

    elif "กี่จาน" in message or "ทำได้กี่ที่" in message:
        return portion_info(user_id)

    elif "กี่แคล" in message or "แคลอรี่" in message:
        return kcal_info(user_id)

    else:
        return (
            "🤖 คำสั่งที่คุณใช้ได้:\n"
            "- เพิ่มวัตถุดิบ: ไข่ 3 ฟอง\n"
            "- ลบวัตถุดิบ: น้ำมัน\n"
            "- อยากกินอะไร\n"
            "- เหลืออะไรในตู้\n"
            "- ของขาด\n"
            "- เมนูนี้กี่จาน / กี่แคล"
        )

# เพิ่มวัตถุดิบเข้า Ingredients DB
def add_ingredient(user_id, message):
    try:
        text = message.replace("เพิ่มวัตถุดิบ:", "").strip()
        name, quantity_unit = text.split(" ", 1)
        quantity, unit = quantity_unit.split(" ", 1)

        conn = sqlite3.connect("db.sqlite3")
        c = conn.cursor()
        c.execute(
            "INSERT INTO Ingredients (user_id, name, quantity, unit, expire_date) VALUES (?, ?, ?, ?, ?)",
            (user_id, name.strip(), float(quantity), unit.strip(), "ไม่ระบุ"),
        )
        conn.commit()
        conn.close()
        return f"✅ เพิ่ม {name} {quantity} {unit} เรียบร้อยแล้ว"
    except:
        return "❌ รูปแบบไม่ถูกต้อง กรุณาพิมพ์ว่า: เพิ่มวัตถุดิบ: ไข่ 3 ฟอง"

# ลบวัตถุดิบจาก Ingredients
def remove_ingredient(user_id, message):
    try:
        name = message.replace("ลบวัตถุดิบ:", "").strip()

        conn = sqlite3.connect("db.sqlite3")
        c = conn.cursor()
        c.execute("DELETE FROM Ingredients WHERE user_id=? AND name LIKE ?", (user_id, name))
        conn.commit()
        conn.close()
        return f"🗑️ ลบวัตถุดิบ {name} เรียบร้อยแล้ว"
    except:
        return "❌ ไม่สามารถลบวัตถุดิบได้"

# แสดงรายการวัตถุดิบ
def show_ingredients(user_id):
    conn = sqlite3.connect("db.sqlite3")
    c = conn.cursor()
    c.execute("SELECT name, quantity, unit FROM Ingredients WHERE user_id=?", (user_id,))
    items = c.fetchall()
    conn.close()

    if not items:
        return "📦 คุณยังไม่มีวัตถุดิบ ลองพิมพ์ว่า 'เพิ่มวัตถุดิบ: ไข่ 3 ฟอง'"
    
    lines = [f"- {name} {quantity} {unit}" for name, quantity, unit in items]
    return "วัตถุดิบของคุณ:\n" + "\n".join(lines)

# แนะนำเมนูที่ทำได้จากของที่มี
def suggest_menu(user_id):
    recipes = suggest_recipes(user_id)
    if not recipes:
        return "😢 ไม่มีเมนูที่สามารถทำได้จากวัตถุดิบที่มี"

    lines = [f"🍽️ {r['name']} - ทำได้ {r['portions']} ที่ ({r['kcal']} kcal/ที่)" for r in recipes]
    return "เมนูที่คุณสามารถทำได้:\n" + "\n".join(lines)

# ตรวจสอบของที่ต้องซื้อเพิ่ม
def check_missing_items(user_id):
    recipes = suggest_recipes(user_id, include_missing=True)
    if not recipes:
        return "ไม่สามารถคำนวณเมนูหรือของที่ขาดได้"

    reply = ""
    for r in recipes:
        if r.get("missing"):
            missing = ", ".join([f"{m['name']} {m['quantity']} {m['unit']}" for m in r["missing"]])
            reply += f"🍳 {r['name']} - ขาด: {missing}\n"
    return reply if reply else "✅ คุณมีของครบทุกอย่างสำหรับเมนูที่ทำได้"

# คำนวณกี่จาน (portion) ได้
def portion_info(user_id):
    recipes = suggest_recipes(user_id)
    if not recipes:
        return "ไม่มีเมนูที่ทำได้จากของที่มี"

    return "\n".join([f"{r['name']}: ทำได้ {r['portions']} ที่" for r in recipes])

# คำนวณกี่แคล
def kcal_info(user_id):
    recipes = suggest_recipes(user_id)
    if not recipes:
        return "ไม่มีเมนูที่ทำได้"

    return "\n".join([f"{r['name']}: {r['kcal']} kcal ต่อที่" for r in recipes])
