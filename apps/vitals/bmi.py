"""คำนวณและจัดหมวด BMI (เกณฑ์เอเชีย)"""


def calc_bmi(weight_kg: float, height_cm: float) -> float:
    height_m = height_cm / 100
    return round(weight_kg / (height_m * height_m), 1)


def bmi_category(bmi: float) -> tuple[str, str]:
    if bmi < 18.5:
        return "น้ำหนักต่ำกว่าเกณฑ์", "badge-warn"
    if bmi < 23:
        return "ปกติ", "badge-ok"
    if bmi < 25:
        return "น้ำหนักเกิน", "badge-warn"
    if bmi < 30:
        return "อ้วน", "badge-danger"
    return "อ้วนมาก", "badge-danger"
