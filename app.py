# app.py
from flask import Flask, render_template, request, redirect, session, jsonify
import sqlite3, os, threading, webbrowser, re
import google.generativeai as genai
from dotenv import load_dotenv
from init_db import init_db
import utils.menu_logic as menu_logic



app = Flask(__name__)
app.secret_key = "smartkitchen-secret-key"

# ---------- Gemini API Setup ----------
# Load .env if exists
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
if GEMINI_API_KEY and GEMINI_API_KEY != "PUT_YOUR_GEMINI_API_KEY_HERE":
    genai.configure(api_key=GEMINI_API_KEY)

def gemini_chat(prompt):
    try:
        model = genai.GenerativeModel('gemini-2.0-flash')
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        return f"[Gemini Error] {e}"

# ---------- Utilities ----------
def get_db():
    return sqlite3.connect("db.sqlite3")

def get_user(user_id):
    con = get_db(); c = con.cursor()
    c.execute("""SELECT id, username, email, role, is_verified,
                        height_cm, weight_kg, age, sex, activity_level
                 FROM Users WHERE id=?""", (user_id,))
    row = c.fetchone(); con.close()
    return row

def bmr_mifflin_st_jeor(sex, weight_kg, height_cm, age):
    if None in (sex, weight_kg, height_cm, age): return None
    if sex == "male":
        return 10*weight_kg + 6.25*height_cm - 5*age + 5
    return 10*weight_kg + 6.25*height_cm - 5*age - 161

def tdee(bmr, activity):
    if bmr is None: return None
    factors = {"sedentary":1.2, "light":1.375, "moderate":1.55, "active":1.725, "very":1.9}
    return round(bmr * factors.get(activity or "sedentary", 1.2))

# ---------- Index ----------
@app.route("/")
def index():
    # ถ้า login แล้วให้ไป chat เลย
    if "user_id" in session:
        return redirect("/chat")
    return redirect("/login")

# ---------- Login ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()

        con = get_db(); c = con.cursor()
        c.execute("SELECT id, role FROM Users WHERE username=? AND password=?", (username, password))
        user = c.fetchone(); con.close()

        if user:
            session["user_id"] = user[0]
            session["role"] = user[1]
            return redirect("/chat")
        return render_template("login.html", error="ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง")
    return render_template("login.html")

# ---------- Register ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()
        email    = (request.form.get("email") or "").strip() or None

        con = get_db(); c = con.cursor()
        c.execute("SELECT id FROM Users WHERE username=?", (username,))
        if c.fetchone():
            con.close()
            return render_template("register.html", error="Username นี้มีอยู่แล้ว")

        c.execute("INSERT INTO Users (username, password, email, role) VALUES (?,?,?,?)",
                  (username, password, email, "user"))
        con.commit(); con.close()
        return redirect("/login")
    return render_template("register.html")

# ---------- Logout ----------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# ---------- Chat (UI) ----------
@app.route("/chat", methods=["GET"])
def chat_page():
    if "user_id" not in session: return redirect("/login")
    con = get_db(); c = con.cursor()
    c.execute("SELECT name, quantity, unit FROM Ingredients WHERE user_id=?", (session["user_id"],))
    items = c.fetchall(); con.close()
    def fmt_qty(q):
        try:
            if float(q) == int(float(q)):
                return str(int(float(q)))
            return str(q)
        except:
            return str(q)
    storage_items = [ {"name":n, "qty":fmt_qty(q), "unit":u} for n,q,u in items ]
    # ดึง chat history จาก session (ถ้ามี)
    chat_history = session.get("chat_history", [])
    return render_template("chat.html", storage_items=storage_items, chat_history=chat_history, pending_menu=session.get("pending_menu"))


    # if intent == "Cook" or (msg.startswith("อยากกิน")):
    #     # ...existing code for อยากกิน...
    #     menu_name = msg.replace("อยากกิน","",1).strip()
    #     recipes = menu_logic.load_recipes()
    #     recipe = next((r for r in recipes if r["name"] == menu_name), None)
    #     if recipe:
    #         # แสดงวัตถุดิบที่ต้องใช้
    #         lines = [f"- {i['name']} {i['quantity']} {i['unit']}" for i in recipe["ingredients"]]
    #         reply = f"<b>เมนู {menu_name} ต้องใช้วัตถุดิบ:</b>\n" + "\n".join(lines)
    #         reply += f"\n\nหากต้องการทำเมนูนี้ พิมพ์: confirm:{menu_name}"
    #         # เก็บ pending menu ใน session
    #         session["pending_menu"] = {"name": menu_name, "ingredients": recipe["ingredients"]}
    #     else:
    #         # ใช้ Gemini API สร้างสูตรเมนูใหม่
    #         if GEMINI_API_KEY and GEMINI_API_KEY != "PUT_YOUR_GEMINI_API_KEY_HERE":
    #             import json, re
    #             def extract_json(text):
    #                 start = text.find('{')
    #                 if start == -1:
    #                     return None
    #                 depth = 0
    #                 for i in range(start, len(text)):
    #                     if text[i] == '{':
    #                         depth += 1
    #                     elif text[i] == '}':
    #                         depth -= 1
    #                         if depth == 0:
    #                             end = i+1
    #                             break
    #                 else:
    #                     return None
    #                 s = text[start:end]
    #                 s = re.sub(r'(\"quantity\"\s*:\s*)(\d+\s*/\s*\d+)', r'\1"\2"', s)
    #                 try:
    #                     return json.loads(s)
    #                 except Exception:
    #                     try:
    #                         s2 = re.sub(r"'([^\"]*?)'", r'"\1"', s)
    #                         s2 = re.sub(r',\s*([}\]])', r'\1', s2)
    #                         return json.loads(s2)
    #                     except Exception:
    #                         return None
    #                 return None
    #             prompt = (
    #                 f"ขอสูตรอาหารสำหรับเมนู '{menu_name}' โดยขอรายละเอียดดังนี้:\n"
    #                 "- รายการวัตถุดิบ (ชื่อ, จำนวน (only one number), หน่วย)\n"
    #                 "- แคลอรี่โดยประมาณ\n"
    #                 "- ถ้ามีวิธีทำหรือหมายเหตุ ให้ใส่มาด้วย\n"
    #                 "ตอบกลับเป็น JSON format เช่น\n"
    #                 "{'name':'...', 'ingredients':[{'name':'...','quantity':...,'unit':'...'},...], 'kcal':..., 'instructions':['...'], 'notes':'...'}\n"
    #                 "สามารถใช้ภาษาธรรมชาติหรือปรับรูปแบบ JSON ได้ตามความเหมาะสม"
    #             )
    #             ai_reply = gemini_chat(prompt)
    #             ai_recipe = extract_json(ai_reply)
    #             if ai_recipe:
    #                 name = ai_recipe.get("name") or menu_name
    #                 ingredients = ai_recipe.get("ingredients")
    #                 kcal = ai_recipe.get("kcal", 0)
    #                 if name and ingredients and isinstance(ingredients, list):
    #                     def fmt_qty(q):
    #                         try:
    #                             if isinstance(q, (int, float)):
    #                                 return str(q)
    #                             if isinstance(q, str):
    #                                 if '/' in q:
    #                                     num, denom = q.split('/')
    #                                     return str(round(float(num)/float(denom),2))
    #                                 return q
    #                         except:
    #                             return str(q)
    #                         return str(q)
    #                     lines = []
    #                     for i in ingredients:
    #                         name_i = i.get('name','')
    #                         qty_i = fmt_qty(i.get('quantity',''))
    #                         unit_i = i.get('unit','')
    #                         if not name_i or not qty_i:
    #                             continue
    #                         if unit_i in [None, '', 'null']:
    #                             line = f"- {name_i} {qty_i}"
    #                         else:
    #                             line = f"- {name_i} {qty_i} {unit_i}"
    #                         lines.append(line)
    #                     reply = f"<b>[AI] เมนู {name} (สร้างใหม่) ต้องใช้วัตถุดิบ:</b><br>" + "<br>".join(lines)
    #                     reply += f"<br><br><b>แคลอรี่โดยประมาณ:</b> {kcal} kcal"
    #                     instructions = ai_recipe.get('instructions')
    #                     if instructions and isinstance(instructions, list):
    #                         reply += "<br><br><b>วิธีทำ:</b><br>" + "<br>".join(instructions)
    #                     notes = ai_recipe.get('notes') or ai_recipe.get('หมายเหตุ')
    #                     if notes:
    #                         reply += f"<br><br><b>หมายเหตุ:</b> {notes}"
    #                     reply += f"<br><br>หากต้องการทำเมนูนี้ พิมพ์: confirm:{name} หรือพิมพ์: save:{name} เพื่อบันทึกเมนูนี้ลงระบบ"
    #                     session["pending_menu"] = {"name": name, "ingredients": ingredients, "kcal": kcal}
    #                 else:
    #                     reply = f"<b>[AI] ไม่สามารถสร้างสูตรเมนู {menu_name} ได้ กรุณาลองใหม่</b>"
    #             else:
    #                 reply = f"<b>[AI] ไม่สามารถเข้าใจสูตรที่สร้าง กรุณาลองใหม่</b>\n\n{ai_reply}"
    #         else:
    #             reply = f"<b>ไม่พบเมนู {menu_name} ในระบบ และไม่สามารถใช้ AI สร้างสูตรได้ (ยังไม่ได้ตั้งค่า Gemini API Key)</b>"
    #     session["chat_history"].append({"role": "bot", "content": reply})
    #     session["chat_history"] = session["chat_history"][-10:]
    #     return jsonify({"reply":reply})

    # if intent == "Save" or (msg.lower().startswith("save:")):
    #         # --- ดึงชื่อเมนูอย่างปลอดภัย ---
    #         parts = msg.split(":", 1)
    #         menu_name = parts[1].strip() if len(parts) == 2 else ""
    #         if not menu_name:
    #             reply = "<b>กรุณาระบุชื่อเมนูหลังคำสั่ง save:</b>"
    #             session["chat_history"].append({"role": "bot", "content": reply})
    #             session["chat_history"] = session["chat_history"][-10:]
    #             return jsonify({"reply": reply})

    #         # --- เทียบชื่อแบบ normalize ---
    #         norm = lambda s: s.strip().casefold()

    #         pending = session.get("pending_menu")
    #         if pending and norm(pending.get("name", "")) == norm(menu_name):
    #             recipes = menu_logic.load_recipes()
    #             exists = any(norm(r.get("name", "")) == norm(menu_name) for r in recipes)
    #             if exists:
    #                 reply = (
    #                     f"<b>มีเมนู {menu_name} อยู่ในระบบแล้ว</b>"
    #                     f"<br><a href='/recipes' style='text-decoration:none'>📘 ดูเมนูที่บันทึกไว้</a>"
    #                 )
    #             else:
    #                 recipes.append({
    #                     "name": pending.get("name", menu_name).strip(),
    #                     "ingredients": pending.get("ingredients", []),
    #                     "kcal": pending.get("kcal", 0),
    #                 })
    #                 menu_logic.save_recipes(recipes)
    #                 reply = (
    #                     f"<b>บันทึกเมนู {menu_name} ลงระบบเรียบร้อยแล้ว ✅</b>"
    #                     f"<br><a href='/recipes' style='text-decoration:none'>📘 ดูเมนูที่บันทึกไว้</a>"
    #                 )
    #                 session.pop("pending_menu", None)
    #         else:
    #             reply = "<b>ไม่มีเมนูที่รอการบันทึก หรือชื่อเมนูไม่ตรง</b>"

    #         session["chat_history"].append({"role": "bot", "content": reply})
    #         session["chat_history"] = session["chat_history"][-10:]
    #         return jsonify({"reply": reply})



    # # ถ้าไม่เข้าเงื่อนไข intent ใดเลย
    # reply = "<b>ไม่เข้าใจคำสั่ง กรุณาลองใหม่</b>"
    # session["chat_history"].append({"role": "bot", "content": reply})
    # session["chat_history"] = session["chat_history"][-10:]
    # return jsonify({"reply": reply})

    # # เพิ่มฟีเจอร์ save:<ชื่อเมนู> เพื่อบันทึกเมนู AI ลง recipes.json
    # if msg.lower().startswith("save:"):
    #     menu_name = msg.split(":",1)[1].strip()
    #     pending = session.get("pending_menu")
    #     if pending and pending.get("name") == menu_name:
    #         import json
    #         recipes = menu_logic.load_recipes()
    #         # ตรวจสอบซ้ำ
    #         if any(r["name"]==menu_name for r in recipes):
    #             reply = f"<b>เมนู {menu_name} มีอยู่ในระบบแล้ว</b>"
    #         else:
    #             # เพิ่มเมนูใหม่
    #             recipes.append({"name": menu_name, "ingredients": pending["ingredients"], "kcal": pending.get("kcal",0)})
    #             # ใช้ helper เพื่อบันทึก (path จะถูกจัดการโดย utils.menu_logic)
    #             menu_logic.save_recipes(recipes)
    #             reply = f"<b>บันทึกเมนู {menu_name} ลงระบบเรียบร้อยแล้ว ✅</b>"
    #             session.pop("pending_menu")
    #     else:
    #         reply = "<b>ไม่มีเมนูที่รอการบันทึก หรือชื่อเมนูไม่ตรง</b>"
    #     session["chat_history"].append({"role": "bot", "content": reply})
    #     session["chat_history"] = session["chat_history"][-10:]
    #     return jsonify({"reply":reply})

    # # ถ้า Gemini API Key พร้อม ให้ใช้ Gemini ตอบ (เดิม)
    # if GEMINI_API_KEY and GEMINI_API_KEY != "PUT_YOUR_GEMINI_API_KEY_HERE":
    #     con = get_db(); c = get_db().cursor()
    #     c.execute("SELECT name, quantity, unit FROM Ingredients WHERE user_id=?", (session["user_id"],))
    #     items = c.fetchall(); con.close()
    #     ingredient_list = "\n".join([f"- {n} {q} {u}" for n,q,u in items])
    #     history = session["chat_history"]
    #     history_text = "\n".join([
    #         ("User: " + h["content"]) if h["role"]=="user" else ("Bot: " + h["content"]) for h in history
    #     ])
    #     full_prompt = f"{history_text}\n\nวัตถุดิบในตู้เย็นของฉัน:\n{ingredient_list}\n\nตอบเป็นภาษาไทย:"
    #     reply = gemini_chat(full_prompt)
    #     # เน้นหัวข้อถ้า Gemini ตอบกลับที่ขึ้นต้นด้วยหัวข้อ
    #     if reply:
    #         reply = re.sub(r"^(.*?:)", r"<b>\\1</b>", reply, flags=re.MULTILINE)
    #     session["chat_history"].append({"role": "bot", "content": reply})
    #     session["chat_history"] = session["chat_history"][-10:]
    #     return jsonify({"reply":reply})

    # # Fallback: ตอบแบบเดิม
    # if "อยากกิน" in msg:
    #     reply = "<b>ลองทำไข่เจียวหรือข้าวผัดไหมครับ 🍳</b>"
    # else:
    #     if "เหลืออะไร" in msg or "วัตถุดิบ" in msg:
    #         con = get_db(); c = con.cursor()
    #         c.execute("SELECT name, quantity, unit FROM Ingredients WHERE user_id=?", (session["user_id"],))
    #         items = c.fetchall(); con.close()
    #         if items:
    #             lines = [f"- {n} {q} {u}" for n,q,u in items]
    #             reply = "<b>วัตถุดิบของคุณ:</b>\n" + "\n".join(lines)
    #         else:
    #             reply = "<b>คุณยังไม่มีวัตถุดิบ</b> ลองเพิ่มจากคำสั่ง 'เพิ่มวัตถุดิบ: ไข่,2,ฟอง' ก็ได้ครับ"
    #     elif msg.startswith("เพิ่มวัตถุดิบ:"):
    #         try:
    #             body = msg.replace("เพิ่มวัตถุดิบ:","").strip()
    #             name, qty, unit = [x.strip() for x in body.split(",", 2)]
    #             con = get_db(); c = con.cursor()
    #             c.execute("""INSERT INTO Ingredients (user_id, name, quantity, unit, expire_date)
    #                          VALUES (?,?,?,?,?)""", (session["user_id"], name, float(qty), unit, None))
    #             con.commit(); con.close()
    #             reply = f"<b>เพิ่ม {name} {qty} {unit} สำเร็จ ✅</b>"
    #         except Exception:
    #             reply = "<b>รูปแบบไม่ถูกต้อง</b> (ตัวอย่าง: เพิ่มวัตถุดิบ: ไข่, 2, ฟอง)"
    #     elif msg.startswith("ใช้:"):
    #         try:
    #             body = msg.replace("ใช้:","").strip()
    #             name, qty, unit = [x.strip() for x in body.split(",", 2)]
    #             con = get_db(); c = con.cursor()
    #             c.execute("SELECT id, quantity FROM Ingredients WHERE user_id=? AND name=? AND unit=?", (session["user_id"], name, unit))
    #             row = c.fetchone()
    #             if row:
    #                 ing_id, old_qty = row
    #                 if float(old_qty) >= float(qty):
    #                     new_qty = float(old_qty) - float(qty)
    #                     if new_qty > 0:
    #                         c.execute("UPDATE Ingredients SET quantity=? WHERE id=?", (new_qty, ing_id))
    #                         reply = f"<b>ตัด {name} ออก {qty} {unit} เหลือ {new_qty} {unit}</b>"
    #                     else:
    #                         c.execute("DELETE FROM Ingredients WHERE id=?", (ing_id,))
    #                         reply = f"<b>ตัด {name} ออก {qty} {unit} (หมดแล้ว)</b>"
    #                     con.commit()
    #                 else:
    #                     reply = f"<b>วัตถุดิบ {name} มีไม่พอ (เหลือ {old_qty} {unit})</b>"
    #             else:
    #                 reply = f"<b>ไม่พบ {name} ในตู้เย็น</b>"
    #             con.close()
    #         except Exception:
    #             reply = "<b>รูปแบบไม่ถูกต้อง</b> (ตัวอย่าง: ใช้: ไข่, 2, ฟอง)"
    #     else:
    #         reply = "<b>ลองพิมพ์:</b> 'อยากกินอะไร', 'เหลืออะไร', 'เพิ่มวัตถุดิบ: ไข่,2,ฟอง' ดูครับ 🤖"

    # return jsonify({"reply":reply})

@app.route("/add-storage", methods=["POST"])
def add_storage():
    if "user_id" not in session:
        return ("", 401)
    name = (request.form.get("name") or "").strip()
    qty = (request.form.get("qty") or "").strip()
    unit = (request.form.get("unit") or "").strip()
    if not name or not qty or not unit:
        return ("", 400)
    try:
        q = float(qty)
        con = get_db(); c = con.cursor()
        # ถ้ามีรายการเดิมชื่อเดียวกันและหน่วยเดียวกันให้บวกเพิ่ม
        c.execute("SELECT id, quantity FROM Ingredients WHERE user_id=? AND name=? AND unit=?",
                  (session["user_id"], name, unit))
        row = c.fetchone()
        if row:
            new_qty = float(row[1]) + q
            c.execute("UPDATE Ingredients SET quantity=? WHERE id=?", (new_qty, row[0]))
        else:
            c.execute("INSERT INTO Ingredients (user_id, name, quantity, unit, expire_date) VALUES (?,?,?,?,NULL)",
                      (session["user_id"], name, q, unit))
        con.commit()
        # คืนค่าลิสต์ล่าสุด
        c.execute("SELECT name, quantity, unit FROM Ingredients WHERE user_id=?", (session["user_id"],))
        items = c.fetchall(); con.close()
        def fmt_qty(q):
            try:
                if float(q) == int(float(q)):
                    return str(int(float(q)))
                return str(q)
            except:
                return str(q)
        storage_items = [ {"name":n, "qty":fmt_qty(q), "unit":u} for n,q,u in items ]
        return jsonify({"ok": True, "items": storage_items})
    except Exception:
        return ("", 500)

# ---------- Account (โปรไฟล์ + คำนวณแคล) ----------
@app.route("/account", methods=["GET","POST"])
def account():
    if "user_id" not in session: return redirect("/login")

    if request.method == "POST":
        height_cm = request.form.get("height_cm") or None
        weight_kg = request.form.get("weight_kg") or None
        age       = request.form.get("age") or None
        sex       = request.form.get("sex") or None
        activity  = request.form.get("activity_level") or "sedentary"

        height_cm = float(height_cm) if height_cm else None
        weight_kg = float(weight_kg) if weight_kg else None
        age       = int(age) if age else None
        if sex not in ("male","female"): sex = None

        con = get_db(); c = con.cursor()
        c.execute("""UPDATE Users SET height_cm=?, weight_kg=?, age=?, sex=?, activity_level=?
                     WHERE id=?""",
                  (height_cm, weight_kg, age, sex, activity, session["user_id"]))
        con.commit(); con.close()
        return redirect("/account")

    u = get_user(session["user_id"])
    profile = {
        "username": u[1], "email": u[2], "is_verified": bool(u[4]),
        "height_cm": u[5], "weight_kg": u[6], "age": u[7],
        "sex": u[8], "activity_level": u[9] or "sedentary"
    }
    bmr   = bmr_mifflin_st_jeor(profile["sex"], profile["weight_kg"], profile["height_cm"], profile["age"])
    daily = tdee(bmr, profile["activity_level"])
    return render_template("account.html", profile=profile, bmr=bmr, daily=daily)


# ---------- Storage (Fridge) ----------
@app.route("/storage", methods=["GET"])
def storage():
    if "user_id" not in session:
        return redirect("/login")
    con = get_db(); c = con.cursor()
    c.execute("SELECT name, quantity, unit FROM Ingredients WHERE user_id=?", (session["user_id"],))
    items = c.fetchall(); con.close()
    def fmt_qty(q):
        try:
            if float(q) == int(float(q)):
                return str(int(float(q)))
            return str(q)
        except:
            return str(q)
    storage_items = [ {"name":n, "qty":fmt_qty(q), "unit":u} for n,q,u in items ]
    return render_template("storage.html", storage_items=storage_items)

# ---------- Chat (reply API) ----------
@app.route("/chat", methods=["POST"])
def chat_api():
    if "user_id" not in session:
        return jsonify({"reply":"กรุณาเข้าสู่ระบบก่อนนะครับ 🙏"})
    msg = (request.json or {}).get("message","").strip()
    # --- เก็บประวัติแชทใน session ---
    if "chat_history" not in session:
        session["chat_history"] = []
    session["chat_history"].append({"role": "user", "content": msg})
    session["chat_history"] = session["chat_history"][-10:]

    import utils.menu_logic as menu_logic

    # --- Intent Classification ด้วย LLM ---
    intent = None
    if GEMINI_API_KEY and GEMINI_API_KEY != "PUT_YOUR_GEMINI_API_KEY_HERE":
        prompt_intent = f"""ข้อความ: '{msg}'\nช่วยแยก intent ของข้อความนี้ เช่น Recommend, Cook, AddMissing, Confirm, Save, AdvancedRecipe, Other\nตอบกลับเป็น JSON เช่น  {{'intent': 'Cook'}}"""
        import re, json
        def extract_json(text):
            start = text.find('{')
            if start == -1:
                return None
            depth = 0
            for i in range(start, len(text)):
                if text[i] == '{':
                    depth += 1
                elif text[i] == '}':
                    depth -= 1
                    if depth == 0:
                        end = i+1
                        break
            else:
                return None
            s = text[start:end]
            try:
                return json.loads(s)
            except Exception:
                return None
        ai_reply_intent = gemini_chat(prompt_intent)
        result = extract_json(ai_reply_intent)
        if result and "intent" in result:
            intent = result["intent"]

    # --- "กินอะไรดี" => แสดงช้อยส์ให้เลือก (สูงสุด 10 รายการ) ---
    # รองรับรูปแบบหลากหลายของ "กินอะไรดี" เช่น มีช่องว่าง/เครื่องหมายคำถาม/พิมพ์ว่า กินไรดี
    _m = (msg or "").strip().lower()
    _norm = re.sub(r"[\s\?\!\.,~]+", "", _m)
    if ("กินอะไรดี" in _norm) or ("กินไรดี" in _norm):
        import json as _json, random as _random
        # ชื่อเมนูที่มีอยู่แล้ว (เพื่อหลีกเลี่ยงซ้ำกับที่บันทึก)
        saved = {r.get('name') for r in (menu_logic.load_recipes() or []) if r.get('name')}

        names = []
        seen = set()
        # หากมี AI ให้สุ่มเสนอเมนูใหม่ทั้งหมดทุกครั้ง (ไม่ซ้ำ saved)
        if GEMINI_API_KEY and GEMINI_API_KEY != "PUT_YOUR_GEMINI_API_KEY_HERE":
            con = get_db(); c = con.cursor()
            c.execute("SELECT name, quantity, unit FROM Ingredients WHERE user_id=?", (session["user_id"],))
            items = c.fetchall(); con.close()
            ingredient_list = "\n".join([f"- {n} {q} {u}" for n,q,u in items])
            avoid_list = list(saved)[:50]
            prompt = (
                "โปรดสุ่มแนะนำชื่อเมนูอาหาร 10 รายการที่น่าสนใจทั้งหมดเป็นเมนูใหม่ ไม่ซ้ำกับรายการต่อไปนี้ (ถ้ามี):\n" +
                _json.dumps(avoid_list, ensure_ascii=False) +
                "\nสามารถอิงจากวัตถุดิบที่มีแต่ไม่จำเป็นต้องจำกัดอยู่เท่านั้น:\n" + ingredient_list +
                "\nตอบกลับเป็น JSON เท่านั้น เช่น {\"menus\":[\"ข้าวผัดกิมจิชีส\", "
                "\"พาสต้าเขียวหวาน\", ...]} ห้ามมีข้อความอื่นนอกจาก JSON และสุ่มใหม่ทุกครั้ง"
            )
            ai = gemini_chat(prompt)
            try:
                data = _json.loads(ai)
                for n in data.get('menus', []):
                    if not n: continue
                    if n in saved or n in seen: continue
                    names.append({"name": n, "kcal": None})
                    seen.add(n)
                    if len(names) >= 10:
                        break
            except Exception:
                pass

        # fallback แบบสุ่ม local ถ้ายังไม่ครบ 10 หรือไม่มี AI
        if len(names) < 10:
            bases = ["ข้าวผัด", "ผัดกะเพรา", "ผัดซีอิ๊ว", "สลัด", "พาสต้า", "ราเมน", "แกงกะหรี่", "ทาโก้", "เบอร์เกอร์", "ก๋วยเตี๋ยว"]
            twists = ["กิมจิชีส", "ทรัฟเฟิล", "ต้มยำ", "มะเขือเทศอบแห้ง", "ซอสเพสโต้", "หมาล่า", "ซอสมิโสะ", "เขียวหวาน", "พะแนง", "คั่วกลิ้ง"]
            proteins = ["ไก่", "หมู", "กุ้ง", "ปลา", "เต้าหู้", "เห็ด"]
            while len(names) < 10:
                s = f"{_random.choice(bases)}{_random.choice([' ', ' '])}{_random.choice(twists)} {_random.choice(proteins)}"
                if s not in saved and s not in seen:
                    names.append({"name": s, "kcal": None})
                    seen.add(s)

        names = names[:10]
        # สร้างปุ่มให้คลิกเลือก ส่งต่อไปเป็น 'อยากกิน <ชื่อเมนู>'
        if not names:
            reply = "<b>ยังไม่มีเมนูให้เลือก</b> — ลองรันใหม่อีกครั้ง"
        else:
            btns = []
            for r in names:
                label_show = r['name']
                safe_name = _json.dumps(r['name'])
                btns.append(f"<button class='btn' style='margin:6px 8px 0 0;' onclick='chooseMenu({safe_name})'>🍽️ {label_show}</button>")
            reply = "<b>เลือกเมนูที่อยากกินได้เลย (สุ่มใหม่ทุกครั้ง):</b><br>" + "".join(btns)
        session["chat_history"].append({"role": "bot", "content": reply})
        session["chat_history"] = session["chat_history"][-10:]
        return jsonify({"reply": reply})

    # --- Handle cooking intent (อยากกิน ... / Cook) ---
    if intent == "Cook" or msg.startswith("อยากกิน"):
        # กรณีถามทั่วไป: "อยากกินอะไร" -> แนะนำเมนูจากของที่มี
        generic_phrases = {"อยากกินอะไร", "อยากกิน อะไร", "อยากกินอะไรดี", "อยากกินอะไรได้บ้าง"}
        if msg.strip() in generic_phrases:
            sugg = menu_logic.suggest_recipes(session["user_id"], include_missing=True)
            if not sugg:
                reply = "<b>ยังไม่มีเมนูในระบบ หรือของในตู้เย็นว่างเปล่า</b> ลองเพิ่มวัตถุดิบก่อนนะครับ"
            else:
                lines = []
                for r in sugg:
                    line = f"🍽️ {r['name']} - ทำได้ {r['portions']} ที่"
                    if r.get('kcal'):
                        line += f" ({r['kcal']} kcal/ที่)"
                    if r.get('missing'):
                        miss_txt = ", ".join([f"{m['name']} {m['quantity']} {m['unit']}" for m in r['missing']])
                        line += f" — ขาด: {miss_txt}"
                    lines.append(line)
                reply = "<b>เมนูที่แนะนำจากวัตถุดิบของคุณ:</b><br>" + "<br>".join(lines)
            session["chat_history"].append({"role": "bot", "content": reply})
            session["chat_history"] = session["chat_history"][-10:]
            return jsonify({"reply": reply})

        # ตัดชื่อเมนูจากข้อความ เช่น "อยากกิน ผัดกะเพรา"
        menu_name = msg.replace("อยากกิน", "", 1).strip() or msg.strip()
        recipes = menu_logic.load_recipes()
        norm = lambda s: (s or "").strip().casefold()
        # หาเมนูแบบยืดหยุ่น: ตรงชื่อ, หรือมีคำค้นอยู่ในชื่อ
        recipe = next((r for r in recipes if norm(r.get("name")) == norm(menu_name)), None)
        if not recipe:
            recipe = next((r for r in recipes if norm(menu_name) and (norm(menu_name) in norm(r.get("name")) or norm(r.get("name")) in norm(menu_name))), None)
        if recipe:
            # แสดงวัตถุดิบและตั้ง pending_menu
            lines = [f"- {i['name']} {i['quantity']} {i['unit']}" for i in recipe.get("ingredients", [])]
            reply = (f"<b>เมนู {menu_name} ต้องใช้วัตถุดิบ:</b><br>" + "<br>".join(lines))
            reply += f"<br><br>หากต้องการทำเมนูนี้ พิมพ์: confirm:{menu_name}"
            session["pending_menu"] = {"name": menu_name, "ingredients": recipe.get("ingredients", []), "kcal": recipe.get("kcal", 0)}
        else:
            # ใช้ Gemini API สร้างสูตรหากมีคีย์
            if GEMINI_API_KEY and GEMINI_API_KEY != "PUT_YOUR_GEMINI_API_KEY_HERE":
                import json, re
                def extract_json(text):
                    start = text.find('{')
                    if start == -1:
                        return None
                    depth = 0
                    for i in range(start, len(text)):
                        if text[i] == '{':
                            depth += 1
                        elif text[i] == '}':
                            depth -= 1
                            if depth == 0:
                                end = i+1
                                break
                    else:
                        return None
                    s = text[start:end]
                    s = re.sub(r'(\"quantity\"\s*:\s*)(\d+\s*/\s*\d+)', r'\1"\2"', s)
                    try:
                        return json.loads(s)
                    except Exception:
                        try:
                            s2 = re.sub(r"'([^\"]*?)'", r'"\1"', s)
                            s2 = re.sub(r',\s*([}\]])', r'\1', s2)
                            return json.loads(s2)
                        except Exception:
                            return None
                prompt = (
                    f"ขอสูตรอาหารสำหรับเมนู '{menu_name}' โดยขอรายละเอียดดังนี้:\n"
                    "- รายการวัตถุดิบ (ชื่อ, จำนวน (only one number), หน่วย)\n"
                    "- แคลอรี่โดยประมาณ\n"
                    "- ถ้ามีวิธีทำหรือหมายเหตุ ให้ใส่มาด้วย\n"
                    "ตอบกลับเป็น JSON format เช่น\n"
                    "{'name':'...', 'ingredients':[{'name':'...','quantity':...,'unit':'...'},...], 'kcal':..., 'instructions':['...'], 'notes':'...'}\n"
                    "สามารถใช้ภาษาธรรมชาติหรือปรับรูปแบบ JSON ได้ตามความเหมาะสม"
                )
                ai_reply = gemini_chat(prompt)
                ai_recipe = extract_json(ai_reply or "")
                if ai_recipe:
                    name = ai_recipe.get("name") or menu_name
                    ingredients = ai_recipe.get("ingredients")
                    kcal = ai_recipe.get("kcal", 0)
                    def fmt_qty(q):
                        try:
                            if isinstance(q, (int, float)):
                                return str(q)
                            if isinstance(q, str):
                                if '/' in q:
                                    num, denom = q.split('/')
                                    return str(round(float(num)/float(denom),2))
                                return q
                        except:
                            return str(q)
                        return str(q)
                    lines = []
                    if ingredients and isinstance(ingredients, list):
                        for i in ingredients:
                            name_i = i.get('name','')
                            qty_i = fmt_qty(i.get('quantity',''))
                            unit_i = i.get('unit','')
                            if not name_i or not qty_i:
                                continue
                            if unit_i in [None, '', 'null']:
                                line = f"- {name_i} {qty_i}"
                            else:
                                line = f"- {name_i} {qty_i} {unit_i}"
                            lines.append(line)
                    reply = f"<b>[AI] เมนู {name} (สร้างใหม่) ต้องใช้วัตถุดิบ:</b><br>" + "<br>".join(lines)
                    reply += f"<br><br><b>แคลอรี่โดยประมาณ:</b> {kcal} kcal"
                    instructions = ai_recipe.get('instructions')
                    if instructions and isinstance(instructions, list):
                        reply += "<br><br><b>วิธีทำ:</b><br>" + "<br>".join(instructions)
                    notes = ai_recipe.get('notes') or ai_recipe.get('หมายเหตุ')
                    if notes:
                        reply += f"<br><br><b>หมายเหตุ:</b> {notes}"
                    reply += f"<br><br>หากต้องการทำเมนูนี้ พิมพ์: confirm:{name} หรือพิมพ์: save:{name} เพื่อบันทึกเมนูนี้ลงระบบ"
                    session["pending_menu"] = {"name": name, "ingredients": ingredients or [], "kcal": kcal}
                else:
                    reply = f"<b>[AI] ไม่สามารถเข้าใจสูตรที่สร้าง กรุณาลองใหม่</b>"
            else:
                reply = f"<b>ไม่พบเมนู {menu_name} ในระบบ และไม่สามารถใช้ AI สร้างสูตรได้ (ยังไม่ได้ตั้งค่า Gemini API Key)</b>"
        session["chat_history"].append({"role": "bot", "content": reply})
        session["chat_history"] = session["chat_history"][-10:]
        return jsonify({"reply": reply})

    # --- Save generated recipe to file ---
    if intent == "Save" or msg.lower().startswith("save:"):
        parts = msg.split(":", 1)
        menu_name = parts[1].strip() if len(parts) == 2 else ""
        if not menu_name:
            reply = "<b>กรุณาระบุชื่อเมนูหลังคำสั่ง save:</b>"
            session["chat_history"].append({"role": "bot", "content": reply})
            session["chat_history"] = session["chat_history"][-10:]
            return jsonify({"reply": reply})

        norm = lambda s: s.strip().casefold()
        pending = session.get("pending_menu")
        if pending and norm(pending.get("name", "")) == norm(menu_name):
            recipes = menu_logic.load_recipes()
            exists = any(norm(r.get("name", "")) == norm(menu_name) for r in recipes)
            if exists:
                reply = (
                    f"<b>มีเมนู {menu_name} อยู่ในระบบแล้ว</b>"
                    f"<br><a href='/recipes' style='text-decoration:none'>📘 ดูเมนูที่บันทึกไว้</a>"
                )
            else:
                recipes.append({
                    "name": pending.get("name", menu_name).strip(),
                    "ingredients": pending.get("ingredients", []),
                    "kcal": pending.get("kcal", 0),
                })
                menu_logic.save_recipes(recipes)
                reply = (
                    f"<b>บันทึกเมนู {menu_name} ลงระบบเรียบร้อยแล้ว ✅</b>"
                    f"<br><a href='/recipes' style='text-decoration:none'>📘 ดูเมนูที่บันทึกไว้</a>"
                )
                session.pop("pending_menu", None)
        else:
            reply = "<b>ไม่มีเมนูที่รอการบันทึก หรือชื่อเมนูไม่ตรง</b>"
        session["chat_history"].append({"role": "bot", "content": reply})
        session["chat_history"] = session["chat_history"][-10:]
        return jsonify({"reply": reply})

    # --- เลือก logic ตาม intent ที่ได้จาก LLM ---
    if intent == "Confirm" or (msg.lower().startswith("confirm:")):
        # ...existing code for confirm menu...
        menu_name = msg.split(":",1)[1].strip()
        pending = session.get("pending_menu")
        if pending and pending.get("name") == menu_name:
            con = get_db(); c = con.cursor()
            c.execute("SELECT name, quantity, unit FROM Ingredients WHERE user_id=?", (session["user_id"],))
            user_ingredients = c.fetchall()
            missing = []
            for item in pending["ingredients"]:
                matched = next((u for u in user_ingredients if u[0]==item["name"] and u[2]==item["unit"]), None)
                if not matched or matched[1] < item["quantity"]:
                    missing.append(item)
            if missing:
                lines = [f"- {i['name']} {i['quantity']} {i['unit']}" for i in missing]
                reply = "<b>วัตถุดิบต่อไปนี้ไม่เพียงพอหรือไม่มีในตู้เย็น:</b>\n" + "\n".join(lines)
                reply += "\n\nพิมพ์: addmissing เพื่อเพิ่มวัตถุดิบที่ขาดทั้งหมดลงตู้เย็น"
                session["missing_ingredients"] = missing
            else:
                # ตัดวัตถุดิบ
                for item in pending["ingredients"]:
                    c.execute("SELECT id, quantity FROM Ingredients WHERE user_id=? AND name=? AND unit=?", (session["user_id"], item["name"], item["unit"]))
                    row = c.fetchone()
                    if row:
                        ing_id, old_qty = row
                        new_qty = float(old_qty) - float(item["quantity"])
                        if new_qty > 0:
                            c.execute("UPDATE Ingredients SET quantity=? WHERE id=?", (new_qty, ing_id))
                        else:
                            c.execute("DELETE FROM Ingredients WHERE id=?", (ing_id,))
                con.commit(); con.close()
                reply = f"<b>ตัดวัตถุดิบสำหรับเมนู {menu_name} เรียบร้อยแล้ว ✅</b>"
                session.pop("pending_menu")
                if "missing_ingredients" in session:
                    session.pop("missing_ingredients")
        else:
            reply = "<b>ไม่มีเมนูที่รอการยืนยัน หรือชื่อเมนูไม่ตรง</b>"
        session["chat_history"].append({"role": "bot", "content": reply})
        session["chat_history"] = session["chat_history"][-10:]
        return jsonify({"reply":reply})

    if intent == "AddMissing" or (msg.lower().strip() == "addmissing"):
        # ...existing code for addmissing...
        missing = session.get("missing_ingredients")
        if missing:
            con = get_db(); c = con.cursor()
            for item in missing:
                c.execute("SELECT id, quantity FROM Ingredients WHERE user_id=? AND name=? AND unit=?", (session["user_id"], item["name"], item["unit"]))
                row = c.fetchone()
                if row:
                    new_qty = float(row[1]) + float(item["quantity"])
                    c.execute("UPDATE Ingredients SET quantity=? WHERE id=?", (new_qty, row[0]))
                else:
                    c.execute("INSERT INTO Ingredients (user_id, name, quantity, unit, expire_date) VALUES (?,?,?,?,NULL)", (session["user_id"], item["name"], float(item["quantity"]), item["unit"]))
            con.commit(); con.close()
            reply = "<b>เพิ่มวัตถุดิบที่ขาดทั้งหมดลงตู้เย็นเรียบร้อยแล้ว ✅</b>"
            session.pop("missing_ingredients")
        else:
            reply = "<b>ไม่มีวัตถุดิบที่ขาดหรือได้เพิ่มไปแล้ว</b>"
        session["chat_history"].append({"role": "bot", "content": reply})
        session["chat_history"] = session["chat_history"][-10:]
        return jsonify({"reply":reply})
    
    if intent == "Recommend" :
        # ...existing code for recommend menu from prompt...
        # create menu from prompt
        prompt = f"แนะนำเมนูอาหารจาก {msg} โดยให้ตอบเป็นชื่อเมนูอย่างเดียว และเป็น list เช่น ผัดผักรวมมิตร, ไข่เจียว"
        ai_reply = gemini_chat(prompt)
        import re
        if ai_reply and re.search(r'[A-Za-z]', ai_reply):
            translate_prompt = f"แปลข้อความนี้เป็นภาษาไทย: {ai_reply}"
            ai_reply = gemini_chat(translate_prompt)
        sup_text ="หากอยากทำเมนูไหน พิมพ์: อยากกิน/ทำ ชื่อเมนู เช่น 'อยากกิน ไข่เจียว'"
        reply = f"<b> แนะนำเมนูจาก '{msg}':</b><br>" + ai_reply.replace("\n","<br> ") + f"<br><br>{sup_text}"

        return jsonify({"reply":reply})

    if intent == "AdvancedRecipe" or (msg.strip() == "ขอสูตรอาหารแอดวานซ์"):
        # ...existing code for advanced recipe...
        if GEMINI_API_KEY and GEMINI_API_KEY != "PUT_YOUR_GEMINI_API_KEY_HERE":
            prompt = (
                "ขอสูตรอาหารแอดวานซ์ที่มีความซับซ้อนหรือสร้างสรรค์ พร้อมรายละเอียดวัตถุดิบ (ชื่อ, จำนวน, หน่วย) แคลอรี่โดยประมาณ วิธีทำ และหมายเหตุ ตอบกลับเป็น JSON format เช่น {'name':'...', 'ingredients':[{'name':'...','quantity':...,'unit':'...'},...], 'kcal':..., 'instructions':['...'], 'notes':'...'} สามารถใช้ภาษาธรรมชาติหรือปรับรูปแบบ JSON ได้ตามความเหมาะสม"
            )
            ai_reply = gemini_chat(prompt)
            import re
            if ai_reply and re.search(r'[A-Za-z]', ai_reply):
                translate_prompt = f"แปลข้อความนี้เป็นภาษาไทย: {ai_reply}"
                ai_reply = gemini_chat(translate_prompt)
            import re, json
            def extract_json(text):
                start = text.find('{')
                if start == -1:
                    return None
                depth = 0
                for i in range(start, len(text)):
                    if text[i] == '{':
                        depth += 1
                    elif text[i] == '}':
                        depth -= 1
                        if depth == 0:
                            end = i+1
                            break
                else:
                    return None
                s = text[start:end]
                s = re.sub(r'(\"quantity\"\s*:\s*)(\d+\s*/\s*\d+)', r'\1"\2"', s)
                try:
                    return json.loads(s)
                except Exception:
                    try:
                        s2 = re.sub(r"'([^\"]*?)'", r'"\1"', s)
                        s2 = re.sub(r',\s*([}\]])', r'\1', s2)
                        return json.loads(s2)
                    except Exception:
                        return None
                return None
            ai_recipe = extract_json(ai_reply)
            if ai_recipe:
                name = ai_recipe.get("name") or "อาหารแอดวานซ์"
                ingredients = ai_recipe.get("ingredients")
                kcal = ai_recipe.get("kcal", 0)
                lines = []
                def fmt_qty(q):
                    try:
                        if isinstance(q, (int, float)):
                            return str(q)
                        if isinstance(q, str):
                            if '/' in q:
                                num, denom = q.split('/')
                                return str(round(float(num)/float(denom),2))
                            return q
                    except:
                        return str(q)
                    return str(q)
                if ingredients and isinstance(ingredients, list):
                    for i in ingredients:
                        name_i = i.get('name','')
                        qty_i = fmt_qty(i.get('quantity',''))
                        unit_i = i.get('unit','')
                        if not name_i or not qty_i:
                            continue
                        if unit_i in [None, '', 'null']:
                            line = f"- {name_i} {qty_i}"
                        else:
                            line = f"- {name_i} {qty_i} {unit_i}"
                        lines.append(line)
                reply = f"<b>[AI] เมนู {name} (Advance) ต้องใช้วัตถุดิบ:</b><br>" + "<br>".join(lines)
                reply += f"<br><br><b>แคลอรี่โดยประมาณ:</b> {kcal} kcal"
                instructions = ai_recipe.get('instructions')
                if instructions and isinstance(instructions, list):
                    reply += "<br><br><b>วิธีทำ:</b><br>" + "<br>".join(instructions)
                notes = ai_recipe.get('notes') or ai_recipe.get('หมายเหตุ')
                if notes:
                    reply += f"<br><br><b>หมายเหตุ:</b> {notes}"
            else:
                reply = f"<b>[AI] ไม่สามารถเข้าใจสูตรที่สร้าง กรุณาลองใหม่</b><br>{ai_reply}"
        else:
            reply = "<b>ยังไม่ได้ตั้งค่า Gemini API Key</b>"
        session["chat_history"].append({"role": "bot", "content": reply})
        session["chat_history"] = session["chat_history"][-10:]
        return jsonify({"reply":reply})

@app.route("/delete-storage", methods=["POST"])
def delete_storage():
    if "user_id" not in session:
        return ("", 401)
    name = request.form.get("name", "").strip()
    unit = request.form.get("unit", "").strip()
    if not name or not unit:
        return ("", 400)
    try:
        con = get_db(); c = con.cursor()
        # ดึงจำนวนปัจจุบัน
        c.execute("SELECT id, quantity FROM Ingredients WHERE user_id=? AND name=? AND unit=?", (session["user_id"], name, unit))
        row = c.fetchone()
        if row:
            ing_id, qty = row
            if float(qty) > 1:
                c.execute("UPDATE Ingredients SET quantity=? WHERE id=?", (float(qty)-1, ing_id))
            else:
                c.execute("DELETE FROM Ingredients WHERE id=?", (ing_id,))
            con.commit()
        # ดึงรายการล่าสุดทั้งหมด
        c.execute("SELECT name, quantity, unit FROM Ingredients WHERE user_id=?", (session["user_id"],))
        items = c.fetchall(); con.close()
        def fmt_qty(q):
            try:
                if float(q) == int(float(q)):
                    return str(int(float(q)))
                return str(q)
            except:
                return str(q)
        storage_items = [ {"name":n, "qty":fmt_qty(q), "unit":u} for n,q,u in items ]
        return jsonify({"ok":True, "items":storage_items})
    except Exception:
        return ("", 500)

# ---------- เปิดเบราว์เซอร์ครั้งเดียว ----------
def open_browser_once():
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        webbrowser.open_new("http://127.0.0.1:5000/login")

# ---------- Saved Recipes ----------
@app.route("/recipes", methods=["GET"])
def recipes_page():
    if "user_id" not in session:
        return redirect("/login")
    import utils.menu_logic as menu_logic
    recipes = menu_logic.load_recipes()
    # ถ้าไม่มี template แยก ให้ใช้หน้าเรียบๆ ง่ายๆ
    # แนะนำทำ templates/recipes.html (ดูส่วนที่ 3 ด้านล่าง)
    return render_template("recipes.html", recipes=recipes)

@app.route("/recipes/use", methods=["POST"])
def recipes_use():
    if "user_id" not in session:
        return ("", 401)
    name = (request.form.get("name") or "").strip()
    if not name:
        return jsonify({"ok": False, "error": "no name"}), 400

    import utils.menu_logic as menu_logic
    recipes = menu_logic.load_recipes()
    r = next((x for x in recipes if x.get("name") == name), None)
    if not r:
        return jsonify({"ok": False, "error": "not found"}), 404

    # ตั้งเป็น pending เพื่อให้ผู้ใช้พิมพ์ confirm:<ชื่อเมนู> ได้ทันที
    session["pending_menu"] = {
        "name": r.get("name"),
        "ingredients": r.get("ingredients", []),
        "kcal": r.get("kcal", 0)
    }
    return jsonify({"ok": True})

if __name__ == "__main__":
    init_db()
    threading.Timer(1.0, open_browser_once).start()
    app.run(debug=True)
