"""คำแนะนำอาหารสำหรับควบคุมน้ำตาลในเลือด"""

from __future__ import annotations

from apps.nutrition.models import Food

MEAL_TIPS = [
    "กินอาหารเป็นจังหวะ 3 มื้อหลัก หลีกเลี่ยงของว่างหวาน",
    "เลือกข้าวกล้องหรือข้าวเหนียวกล้องแทนข้าวขาวล้วน",
    "ทานผักใบเขียวและโปรตีน (ไก่ ปลา ไข่ เต้าหู้) ก่อนทานข้าว",
    "หลีกเลี่ยงน้ำตาล น้ำผลไม้ ชา/กาแฟหวาน และของหวานหลังมื้อ",
    "เดินเบาๆ 10–15 นาที หลังมื้ออาหารช่วยลดน้ำตาลหลังกิน",
    "ดื่มน้ำเปล่าแทนเครื่องดื่มหวาน",
]

AVOID_FOODS_STATIC = [
    ("ข้าวเหนียวมะม่วง / ของหวาน", "น้ำตาลและแป้งสูง ทำให้น้ำตาลพุ่งเร็ว"),
    ("ชาไทยเย็น / น้ำอัดลม / น้ำผลไม้", "น้ำตาลสูงมากใน 1 แก้ว"),
    ("ข้าวเหนียว / ข้าวขาวมากเกินไป", "คาร์บสูง ควรลดปริมาณและเลือกข้าวกล้อง"),
    ("ผัดไทยหวาน / ขนมปังทอด", "แป้งขัดขาวและไขมันสูง"),
    ("ผลไม้หวานจัด เช่น ลำไย ทุเรียน ลิ้นจี่", "น้ำตาลธรรมชาติสูง ทานได้เล็กน้อย"),
]

SAMPLE_MEALS = [
    {
        "meal": "มื้อเช้า",
        "items": ["ไข่ต้ม 1–2 ฟอง", "ข้าวกล้องครึ่งทัพพี", "ผักลวก / แตงกวา", "กาแฟดำไม่ใส่น้ำตาล"],
    },
    {
        "meal": "มื้อกลางวัน",
        "items": ["อกไก่ต้ม / ปลานึ่ง", "ข้าวกล้อง 1 ทัพพี", "ต้มยำผัก / แกงจืด", "ผักสด"],
    },
    {
        "meal": "มื้อเย็น",
        "items": ["ปลาย่าง / เต้าหู้", "ข้าวกล้องน้อยลง", "ส้มตำไทย (ลดน้ำตาลปู)", "ฝรั่ง / แตงโม"],
    },
]


def _food_to_dict(food: Food, reason: str) -> dict:
    return {
        "name": food.name,
        "carbs_g": float(food.carbs_g),
        "fiber_g": float(food.fiber_g),
        "protein_g": float(food.protein_g),
        "calories_kcal": float(food.calories_kcal),
        "reason": reason,
    }


def get_blood_sugar_food_advice(*, latest_glucose: int | None = None) -> dict:
    """คืนคำแนะนำอาหาร — ดึงจากฐานข้อมูลอาหารไทยถ้ามี"""
    recommended: list[dict] = []

    db_foods = (
        Food.objects.filter(carbs_g__lte=15)
        .exclude(name__icontains="หวาน")
        .exclude(name__icontains="ชาไทย")
        .order_by("carbs_g", "-fiber_g", "-protein_g")[:12]
    )
    for food in db_foods:
        if food.carbs_g <= 5:
            reason = "คาร์บต่ำ เหมาะควบคุมน้ำตาล"
        elif food.fiber_g >= 2:
            reason = "มีใยอาหาร ช่วยดูดซึมน้ำตาลช้าลง"
        elif food.protein_g >= 8:
            reason = "โปรตีนสูง อิ่มนาน ไม่ทำให้น้ำตาลพุ่ง"
        else:
            reason = "คาร์บปานกลาง ทานได้ในปริมาณเหมาะสม"
        recommended.append(_food_to_dict(food, reason))

    if not recommended:
        recommended = [
            {"name": "อกไก่ต้ม", "carbs_g": 0, "fiber_g": 0, "protein_g": 31, "calories_kcal": 165, "reason": "โปรตีนสูง ไม่มีคาร์บ"},
            {"name": "ข้าวกล้อง", "carbs_g": 25.6, "fiber_g": 1.6, "protein_g": 2.7, "calories_kcal": 123, "reason": "ดัชนีน้ำตาลต่ำกว่าข้าวขาว"},
            {"name": "ปลาทูนึ่ง", "carbs_g": 0, "fiber_g": 0, "protein_g": 22, "calories_kcal": 159, "reason": "โปรตีนดี ไขมันพอเหมาะ"},
            {"name": "บรอกโคลีลวก", "carbs_g": 7.2, "fiber_g": 3.3, "protein_g": 2.4, "calories_kcal": 35, "reason": "ผักใยอาหารสูง"},
            {"name": "เต้าหู้ขาวอ่อน", "carbs_g": 1.9, "fiber_g": 0.3, "protein_g": 8.1, "calories_kcal": 76, "reason": "โปรตีนจากพืช คาร์บต่ำ"},
            {"name": "ฝรั่ง", "carbs_g": 14.3, "fiber_g": 5.4, "protein_g": 2.6, "calories_kcal": 68, "reason": "ผลไม้ที่มีใยอาหารสูง"},
        ]

    avoid_db = (
        Food.objects.filter(carbs_g__gte=20)
        .order_by("-carbs_g")[:6]
    )
    avoid = [
        {"name": food.name, "reason": f"คาร์บสูง ({food.carbs_g} g/100g)"}
        for food in avoid_db
    ]
    if not avoid:
        avoid = [{"name": name, "reason": reason} for name, reason in AVOID_FOODS_STATIC]

    intro = "คำแนะนำอาหารเพื่อช่วยควบคุมน้ำตาลในเลือด (ไม่ใช่คำแนะนำทางการแพทย์)"
    if latest_glucose is not None:
        if latest_glucose >= 126:
            intro = f"น้ำตาลล่าสุด {latest_glucose} mg/dL สูง — ควรเน้นอาหารคาร์บต่ำและปรึกษาแพทยน"
        elif latest_glucose >= 100:
            intro = f"น้ำตาลล่าสุด {latest_glucose} mg/dL สูงกว่าปกติ — ลดของหวานและเลือกอาหารด้านล่าง"
        else:
            intro = f"น้ำตาลล่าสุด {latest_glucose} mg/dL อยู่ในเกณฑ์ดี — รักษาการกินแบบนี้ต่อไป"

    return {
        "intro": intro,
        "meal_tips": MEAL_TIPS,
        "recommended": recommended[:10],
        "avoid": avoid[:8],
        "sample_meals": SAMPLE_MEALS,
    }
