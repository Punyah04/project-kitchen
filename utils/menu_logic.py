import sqlite3
import json
import os

# path to project root (one level up from this utils folder)
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
#RECIPES_PATH2 = os.path.join(BASE_DIR, 'data', 'recipes2.json')
RECIPES_PATH = os.path.join(BASE_DIR, 'data', 'recipes.json')


def load_recipes():
    """Load recipes.json using a path relative to the project package.

    This avoids FileNotFoundError when the process current working
    directory is not the project root.
    """
    if not os.path.exists(RECIPES_PATH):
        return []
    with open(RECIPES_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_recipes(recipes):
    """Write recipes list to the recipes.json file (creates folder if needed)."""
    os.makedirs(os.path.dirname(RECIPES_PATH), exist_ok=True)
    with open(RECIPES_PATH, 'w', encoding='utf-8') as f:
        json.dump(recipes, f, ensure_ascii=False, indent=2)
        print(f"Saved {len(recipes)} recipes to {RECIPES_PATH}")  
        print(recipes[0])
        
# 🔍 คำนวณว่าทำได้กี่ portion สูงสุด
def max_portions(user_ingredients, recipe_ingredients):
    min_ratio = float('inf')

    for item in recipe_ingredients:
        req_name = item["name"]
        req_qty = item["quantity"]
        req_unit = item["unit"]

        matched = next((u for u in user_ingredients if u[0] == req_name and u[2] == req_unit), None)

        if matched:
            ratio = matched[1] / req_qty
            min_ratio = min(min_ratio, ratio)
        else:
            return 0  # ขาดวัตถุดิบ

    return int(min_ratio)

# 🔢 แนะนำเมนูจากวัตถุดิบใน DB
def suggest_recipes(user_id, include_missing=False):
    conn = sqlite3.connect("db.sqlite3")
    c = conn.cursor()
    c.execute("SELECT name, quantity, unit FROM Ingredients WHERE user_id=?", (user_id,))
    user_ingredients = c.fetchall()
    conn.close()

    available = []
    recipes = load_recipes()

    for recipe in recipes:
        portions = max_portions(user_ingredients, recipe["ingredients"])
        if portions > 0 or include_missing:
            data = {
                "name": recipe["name"],
                "portions": portions,
                "kcal": recipe["kcal"],
            }
            if include_missing:
                data["missing"] = check_missing_ingredients(user_ingredients, recipe["ingredients"])
            available.append(data)

    return available

# 🔍 ตรวจสอบวัตถุดิบที่ขาด
def check_missing_ingredients(user_ingredients, recipe_ingredients):
    missing = []
    for item in recipe_ingredients:
        matched = next((u for u in user_ingredients if u[0] == item["name"] and u[2] == item["unit"]), None)
        if matched:
            if matched[1] < item["quantity"]:
                missing.append({
                    "name": item["name"],
                    "quantity": round(item["quantity"] - matched[1], 2),
                    "unit": item["unit"]
                })
        else:
            missing.append({
                "name": item["name"],
                "quantity": item["quantity"],
                "unit": item["unit"]
            })
    return missing

# 🔢 คำนวณแคลอรี่รวม
def calculate_kcal(recipe, portions):
    return recipe["kcal"] * portions
