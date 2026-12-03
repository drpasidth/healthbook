"""คำแนะนำการดูแลสุขภาพสำหรับควบคุมความดันโลหิต"""

from __future__ import annotations

from apps.nutrition.models import Food

LIFESTYLE_TIPS = [
    "วัดความดันทุกวันในเวลาเดิม (เช้าหลังตื่น ก่อนกินยา หากมี)",
    "ออกกำลังกายเบาๆ 30 นาที/วัน เช่น เดินเร็ว ว่ายน้ำ ปั่นจักรยาน",
    "นอนพักผ่อน 7–8 ชั่วโมง และจัดการความเครียด",
    "งดหรือลดแอลกอฮอล์และบุหรี่",
    "คุมน้ำหนักและลดไขมันท้อง",
    "ทานยาความดันตามแพทย์สั่ง ห้ามหยุดเองโดยไม่ปรึกษาแพทย์",
]

MEAL_TIPS = [
    "ลดเกลือ น้ำปลา ซีอิ๊ว และผงปรุงรส — ใช้มะนาว กระเทียม พริก ผักสดเพิ่มรส",
    "เลือกอาหารสด ปรุงเอง แทนอาหารสำเร็จรูปและอาหารทอด",
    "ทานผักผลไม้ให้ครบ โดยเฉพาะผักใบเขียวและผลไม้สด",
    "เลือกเนื้อสัตว์ไม่ติดมัน ปลา ไก่ ไข่ แทนเนื้อติดมันหรือทอด",
    "อ่านฉลากโภชนาการ หลีกเลี่ยงเมนูที่โซเดียมสูงกว่า 600 mg/มื้อ",
    "ดื่มน้ำเปล่าเพียงพอ ลดเครื่องดื่มหวานและชา/กาแฟเข้มข้น",
]

AVOID_FOODS_STATIC = [
    ("ผัดไทย / ผัดซีอิ๊ว", "โซเดียมและน้ำมันสูง"),
    ("ข้าวขาหมู / ข้าวหมูกรอบ", "เค็มและไขมันสูง"),
    ("ก๋วยเตี๋ยวต้มยำ / น้ำซุปก๋วยเตี๋ยว", "น้ำซุปมีเกลือและผงปรุงรสมาก"),
    ("ส้มตำ / ลาบ / ยำวุ้นเส้น", "น้ำปลาและน้ำตาลปูปริมาณมาก"),
    ("หมูสามชั้นทอด / ไก่ทอด", "ไขมันและโซเดียมสูง"),
    ("อาหารกระป๋อง / หมูยอ / ไส้กรอก", "โซเดียมสูงมากต่อหน่วย"),
]

SAMPLE_MEALS = [
    {
        "meal": "มื้อเช้า",
        "items": ["ข้าวกล้องครึ่งทัพพี", "ไข่ต้ม 1 ฟอง", "แตงกวา / มะเขือเทศ", "กาแฟดำไม่ใส่น้ำตาล"],
    },
    {
        "meal": "มื้อกลางวัน",
        "items": ["ปลาทูนึ่ง / อกไก่ต้ม", "ข้าวกล้อง 1 ทัพพี", "แกงจืดเต้าหู้หมูสับ (ใส่เกลือน้อย)", "ผักลวก"],
    },
    {
        "meal": "มื้อเย็น",
        "items": ["สลัดผัก + น้ำสลัดไม่เค็ม", "เต้าหู้ย่าง / ปลาย่าง", "ข้าวกล้องน้อยลง", "ฝรั่ง / แตงโม"],
    },
]


def _food_to_dict(food: Food, reason: str) -> dict:
    return {
        "name": food.name,
        "sodium_mg": float(food.sodium_mg),
        "protein_g": float(food.protein_g),
        "fiber_g": float(food.fiber_g),
        "calories_kcal": float(food.calories_kcal),
        "reason": reason,
    }


def get_blood_pressure_advice(
    *,
    latest_systolic: int | None = None,
    latest_diastolic: int | None = None,
) -> dict:
    """คืนคำแนะนำสำหรับควบคุมความดัน — ดึงจากฐานข้อมูลอาหารไทยถ้ามี"""
    recommended: list[dict] = []

    db_foods = (
        Food.objects.filter(sodium_mg__lte=120)
        .exclude(name__icontains="ทอด")
        .exclude(name__icontains="ผัด")
        .order_by("sodium_mg", "-fiber_g", "-protein_g")[:12]
    )
    for food in db_foods:
        if food.sodium_mg <= 30:
            reason = "โซเดียมต่ำ เหมาะควบคุมความดัน"
        elif food.fiber_g >= 2:
            reason = "มีใยอาหาร ช่วยสุขภาพหัวใจและหลอดเลือด"
        elif food.protein_g >= 8:
            reason = "โปรตีนดี โซเดียมไม่สูง"
        else:
            reason = "โซเดียมปานกลาง ทานได้ในปริมาณเหมาะสม"
        recommended.append(_food_to_dict(food, reason))

    if not recommended:
        recommended = [
            {"name": "ข้าวกล้อง", "sodium_mg": 2, "protein_g": 2.7, "fiber_g": 1.6, "calories_kcal": 123, "reason": "โซเดียมต่ำ ใยอาหารดีกว่าข้าวขาว"},
            {"name": "อกไก่ต้ม", "sodium_mg": 74, "protein_g": 31, "fiber_g": 0, "calories_kcal": 165, "reason": "โปรตีนไม่ติดมัน โซเดียมไม่สูง"},
            {"name": "ปลาทูนึ่ง", "sodium_mg": 95, "protein_g": 22, "fiber_g": 0, "calories_kcal": 159, "reason": "โปรตีนดี ไขมันพอเหมาะ"},
            {"name": "บรอกโคลีลวก", "sodium_mg": 41, "protein_g": 2.4, "fiber_g": 3.3, "calories_kcal": 35, "reason": "ผักใยอาหารสูง โพแทสเซียมดี"},
            {"name": "เต้าหู้ขาวอ่อน", "sodium_mg": 7, "protein_g": 8.1, "fiber_g": 0.3, "calories_kcal": 76, "reason": "โซเดียมต่ำมาก โปรตีนจากพืช"},
            {"name": "แตงกวา", "sodium_mg": 2, "protein_g": 0.7, "fiber_g": 0.5, "calories_kcal": 15, "reason": "โซเดียมต่ำมาก ทานสดได้"},
            {"name": "ฝรั่ง", "sodium_mg": 2, "protein_g": 2.6, "fiber_g": 5.4, "calories_kcal": 68, "reason": "ใยอาหารสูง โซเดียมต่ำ"},
            {"name": "กาแฟดำไม่ใส่น้ำตาล", "sodium_mg": 5, "protein_g": 0.3, "fiber_g": 0, "calories_kcal": 2, "reason": "ไม่มีน้ำตาล โซเดียมต่ำ"},
        ]

    avoid_db = Food.objects.filter(sodium_mg__gte=450).order_by("-sodium_mg")[:8]
    avoid = [
        {"name": food.name, "reason": f"โซเดียมสูง ({food.sodium_mg} mg/100g)"}
        for food in avoid_db
    ]
    if not avoid:
        avoid = [{"name": name, "reason": reason} for name, reason in AVOID_FOODS_STATIC]

    intro = "คำแนะนำเพื่อช่วยควบคุมความดันโลหิต (ไม่ใช่คำแนะนำทางการแพทย์)"
    if latest_systolic is not None and latest_diastolic is not None:
        if latest_systolic >= 140 or latest_diastolic >= 90:
            intro = (
                f"ความดันล่าสุด {latest_systolic}/{latest_diastolic} mmHg สูง — "
                "ลดเค็ม เพิ่มการเคลื่อนไหว และปรึกษาแพทยน"
            )
        elif latest_systolic >= 130 or latest_diastolic >= 80:
            intro = (
                f"ความดันล่าสุด {latest_systolic}/{latest_diastolic} mmHg สูงกว่าปกติ — "
                "ลดโซเดียมและติดตามค่าอย่างสม่ำเสมอ"
            )
        else:
            intro = (
                f"ความดันล่าสุด {latest_systolic}/{latest_diastolic} mmHg อยู่ในเกณฑ์ดี — "
                "รักษาพฤติกรรมการกินและออกกำลังกายปัจจุบัน"
            )

    return {
        "intro": intro,
        "lifestyle_tips": LIFESTYLE_TIPS,
        "meal_tips": MEAL_TIPS,
        "recommended": recommended[:10],
        "avoid": avoid[:8],
        "sample_meals": SAMPLE_MEALS,
    }
