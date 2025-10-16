import google.generativeai as genai
import json
genai.configure(api_key="AIzaSyCMa6yUxSND4q_wmMqN9_M4C0yKRvRgmr4")
model = genai.GenerativeModel("gemini-2.0-flash")

def classify_text_travel(text):
    prompt = f"""
    Classify the following text into one of the categories: 
    'oneway_travel', 'twoway_travel', or 'Other'. 

    - 'oneway_travel': means a one-way trip (e.g., "ฉันอยากไปเชียงใหม่")
    - 'twoway_travel': means a round trip (e.g., "กรุงเทพ-เชียงใหม่" or "ฉันอยากแวะ ชลบุรี-นนทบุรี")
    - 'Other': means unrelated text

    Provide JSON output in this format:
    {{"category": "<oneway_travel|twoway_travel|Other>", "explanation": "<brief reason>"}}

    Text: "{text}"
    """

    response = model.generate_content(prompt)
    return response.text


def classify_text_cooking(text):
    prompt = f"""
    Classify the following text into one of the categories: 
    'cook', 'miss_material', 'create_menu' or 'Other'. 

    - 'cook': means the user wants to cook a dish (e.g., "ฉันอยากทำแกงเขียวหวาน")
    - 'miss_material': means the user is missing ingredient or material (e.g., "ฉันไม่มีน้ำปลา, ฉันไม่มีหมู" )
    - 'create_menu': means the user wants to create a menu (e.g., "ช่วยสร้างเมนู จาก ไก่ ซอสบาบีคิว, ช่ายทำอาหารจาก หมู คะน้า")
    - 'Other': means unrelated text

    Provide JSON output in this format:
    {{"category": "<cook|miss_material|create_menu|Other>", "explanation": "<brief reason>"}}

    Text: "{text}"
    """

    response = model.generate_content(prompt)
    return response.text

if __name__ == "__main__":
    # test_texts = [
    #     "ฉันอยากไปเชียงใหม่",
    #     "กรุงเทพ-โคราช",
    #     "ฉันอยากแวะ สมุทรสาคร นนทบุรี",
    #     "Hello, how are you?"
    # ]
    test_texts = [
        "ฉันอยากทำแกงไก่",
        "ฉันไม่มีปลา",
        "ช่วยทำอาหารจาก ไก่ ซอสบาบีคิว",
        "Hello, how are you?"
    ]


    for text in test_texts:
        # result = classify_text_travel(text)
        result = classify_text_cooking(text)
        # print(f"Text: {text}\nClassification: {result}\n category: {result['category']}\n")

        # Clean the response text
        clean_result = result.strip("` \n")
        if clean_result.startswith("json"):
            clean_result = clean_result[4:].strip()

        # Convert JSON string → Python dict
        parsed = json.loads(clean_result)

        print(f"Text: {text}\nClassification: {result}\n category: {parsed['category']}\n")