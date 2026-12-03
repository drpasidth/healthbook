"""ความรู้เกณฑ์สุขภาพ — น้ำตาลขณะอดอาหาร ความดัน BMI ยาและสมุนไพร"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from django.utils import timezone

from apps.vitals.bmi import bmi_category, calc_bmi
from apps.vitals.models import BloodPressure, BloodSugar, BloodSugarContext, WeightLog


def _marker_percent(value: float | None, scale_min: float, scale_max: float) -> float | None:
    if value is None:
        return None
    span = scale_max - scale_min
    if span <= 0:
        return None
    pct = (float(value) - scale_min) / span * 100
    return round(max(0.0, min(100.0, pct)), 1)


def _match_range(value: float | None, ranges: list[dict]) -> dict | None:
    if value is None:
        return None
    numeric = float(value)
    if numeric < ranges[0]["min"]:
        return ranges[0]
    if numeric > ranges[-1]["max"]:
        return ranges[-1]
    for row in ranges:
        if row["min"] <= numeric <= row["max"]:
            return row
    return None


RANGE_COLORS = {
    "range-low": "#0284c7",
    "range-ok": "#059669",
    "range-warn": "#d97706",
    "range-warn-2": "#ea580c",
    "range-danger": "#dc2626",
    "range-crisis": "#7f1d1d",
}


def _segment_widths(ranges: list[dict], scale_min: float, scale_max: float) -> None:
    span = scale_max - scale_min
    for row in ranges:
        row["width"] = round((row["max"] - row["min"]) / span * 100, 1)
        row["color"] = RANGE_COLORS.get(row["css"], "#64748b")
        row["badge"] = {
            "range-low": "badge-warn",
            "range-ok": "badge-ok",
            "range-warn": "badge-warn",
            "range-danger": "badge-danger",
            "range-crisis": "badge-danger",
        }.get(row["css"], "badge-warn")


FBS_SCALE = {"min": 50, "max": 200, "unit": "mg/dL"}

FBS_RANGES = [
    {
        "key": "low",
        "label": "ต่ำเกินไป",
        "min": 50,
        "max": 69,
        "css": "range-low",
        "meaning": "อาจเป็นภาวะน้ำตาลต่ำ (hypoglycemia) — หน้ามืด เหงื่อออก มือสั่น ควรกินคาร์บเร็วและพบแพทย์ถ้าเกิดบ่อย",
    },
    {
        "key": "normal",
        "label": "ปกติ",
        "min": 70,
        "max": 99,
        "css": "range-ok",
        "meaning": "น้ำตาลขณะอดอาหารอยู่ในเกณฑ์ปกติ ควรรักษาการกิน การนอน และการออกกำลังกายแบบนี้ต่อไป",
    },
    {
        "key": "prediabetes",
        "label": "เสี่ยงเบาหวาน",
        "min": 100,
        "max": 125,
        "css": "range-warn",
        "meaning": "เข้าเกณฑ์ prediabetes — ลดของหวาน เพิ่มการเดิน และติดตามค่าเป็นประจำ ปรึกษาแพทย์เรื่องการตรวจยืนยัน",
    },
    {
        "key": "diabetes",
        "label": "เข้าเกณฑ์เบาหวาน",
        "min": 126,
        "max": 200,
        "css": "range-danger",
        "meaning": "ค่า FBS ≥ 126 mg/dL สองครั้ง หรือร่วมกับอาการ อาจเข้าเกณฑ์เบาหวาน — ต้องให้แพทย์วินิจฉัย ไม่ใช่การวินิจฉัยจากแอป",
    },
]

FBS_AFTER_MEAL = [
    {
        "key": "normal",
        "label": "ปกติ",
        "range": "< 140 mg/dL",
        "css": "range-ok",
        "meaning": "หลังกินอาหาร 2 ชั่วโมง ค่าไม่ควรสูงเกิน 140 mg/dL ในผู้ที่ไม่มีเบาหวาน",
    },
    {
        "key": "prediabetes",
        "label": "สูงกว่าปกติ",
        "range": "140 – 199 mg/dL",
        "css": "range-warn",
        "meaning": "น้ำตาลหลังมื้อสูง ควรลดคาร์บเร็ว เดินหลังอาหาร และตรวจซ้ำ",
    },
    {
        "key": "diabetes",
        "label": "สูงมาก",
        "range": "≥ 200 mg/dL",
        "css": "range-danger",
        "meaning": "ร่วมกับอาการ เช่น กระหายน้ำ ปัสสาวะบ่อย น้ำหนักลด ควรพบแพทย์โดยเร็ว",
    },
]

FBS_EXPLANATION = [
    "FBS (Fasting Blood Sugar) คือน้ำตาลในเลือดหลังงดอาหารอย่างน้อย 8 ชั่วโมง โดยมากวัดตอนเช้าก่อนอาหาร",
    "เกณฑ์ที่ใช้ในแอปอ้างอิง ADA: ปกติ < 100, เสี่ยง 100–125, เบาหวาน ≥ 126 mg/dL (ต้องยืนยันโดยแพทย์)",
    "อย่าวินิจฉัยจากค่าครั้งเดียว — ความเครียด การป่วย นอนน้อย และยาบางชนิดทำให้น้ำตาลสูงชั่วคราวได้",
    "ถ้ามีอาการน้ำตาลต่ำ (มือสั่น เหงื่อแตก สับสน) หรือสูงมากร่วมกับอาเจียน/หายใจหอบ ให้พบแพทย์ฉุกเฉิน",
    "HbA1c สะท้อนค่าเฉลี่ย 2–3 เดือน: ปกติ < 5.7%, เสี่ยง 5.7–6.4%, เบาหวาน ≥ 6.5%",
]

MEDICINES = [
    {
        "name": "Metformin (เมทฟอร์มิน)",
        "klass": "Biguanide",
        "how": "ลดการสร้างน้ำตาลในตับ และช่วยให้ร่างกายใช้อินซูลินได้ดีขึ้น",
        "note": "มักเป็นยาตัวแรก ห้ามปรับขนาดเอง โดยเฉพาะถ้ามีโรคไต",
    },
    {
        "name": "Gliclazide / Glipizide",
        "klass": "Sulfonylurea",
        "how": "กระตุ้นตับอ่อนให้อินซูลินมากขึ้น จึงลดน้ำตาลได้เร็ว",
        "note": "เสี่ยงน้ำตาลต่ำ ต้องกินตามมื้ออาหารที่แพทย์กำหนด",
    },
    {
        "name": "Sitagliptin / Linagliptin",
        "klass": "DPP-4 inhibitor",
        "how": "เพิ่มฮอร์โมนอินครีติน ช่วยควบคุมน้ำตาลหลังมื้อโดยไม่ทำให้น้ำหนักขึ้นมาก",
        "note": "ใช้ตามใบสั่งแพทย์ มักทนได้ดี",
    },
    {
        "name": "Empagliflozin / Dapagliflozin",
        "klass": "SGLT2 inhibitor",
        "how": "ขับน้ำตาลออกทางปัสสาวะ ช่วยลดน้ำตาล น้ำหนัก และมีประโยชน์ในบางโรคหัวใจ/ไต",
        "note": "ดื่มน้ำให้พอ ระวังการติดเชื้อทางเดินปัสสาวะและคีโตอะซิโดซิส",
    },
    {
        "name": "Semaglutide / Liraglutide",
        "klass": "GLP-1 receptor agonist",
        "how": "ชะลอการย่อย ลดความอยากอาหาร และกระตุ้นอินซูลินเมื่อน้ำตาลสูง",
        "note": "ยาฉีดหรือยารับประทานตามแพทย์ สังเกตอาการคลื่นไส้",
    },
    {
        "name": "Pioglitazone",
        "klass": "Thiazolidinedione",
        "how": "เพิ่มความไวอินซูลินที่กล้ามเนื้อและไขมัน",
        "note": "อาจบวมหรือน้ำหนักขึ้น ใช้เมื่อแพทย์เห็นว่าเหมาะสม",
    },
    {
        "name": "Insulin (อินซูลิน)",
        "klass": "ฮอร์โมนทดแทน",
        "how": "ทดแทนหรือเสริมอินซูลินของร่างกาย ใช้เมื่อน้ำตาลสูงมากหรือเบาหวานชนิดที่ 1",
        "note": "ขนาดยาต้องปรับโดยแพทย์ เสี่ยงน้ำตาลต่ำถ้าฉีดแล้วไม่กินอาหาร",
    },
]

BP_MEDICINES = [
    {
        "name": "Amlodipine (แอมโลดิพีน)",
        "klass": "Calcium channel blocker",
        "how": "คลายหลอดเลือด ช่วยลดความดัน",
        "note": "อาจบวมข้อเท้า ห้ามหยุดเอง",
    },
    {
        "name": "Losartan / Valsartan",
        "klass": "ARB",
        "how": "บล็อกตัวรับแองจิโอเทนซิน ลดความดันและปกป้องไตในบางราย",
        "note": "ใช้ตามแพทย์ สตรีมีครรภ์ห้ามใช้",
    },
    {
        "name": "Enalapril / Ramipril",
        "klass": "ACE inhibitor",
        "how": "ลดสารที่ทำให้หลอดเลือดหด ช่วยความดันและหัวใจ",
        "note": "อาจไอแห้ง ห้ามใช้ร่วมกับยาบางชนิดโดยไม่ปรึกษาแพทย์",
    },
    {
        "name": "Hydrochlorothiazide",
        "klass": "Thiazide diuretic",
        "how": "ขับเกลือและน้ำ ช่วยลดความดัน",
        "note": "อาจทำให้เกลือแร่ต่ำ ต้องติดตามตามแพทย์",
    },
    {
        "name": "Atenolol / Bisoprolol",
        "klass": "Beta blocker",
        "how": "ชะลอการเต้นของหัวใจและลดแรงบีบ",
        "note": "ห้ามหยุดกะทันหัน โดยเฉพาะถ้ามีโรคหัวใจ",
    },
]

HERBS = [
    {
        "name": "มะระขี้นก",
        "how": "มีสารที่อาจช่วยเพิ่มการใช้กลูโคสของเซลล์ และใช้เป็นอาหารควบคู่ในหลายวัฒนธรรม",
        "caution": "อาจเสริมฤทธิ์ยาลดน้ำตาล — อย่ากินเข้มข้นเป็นยาเอง",
    },
    {
        "name": "ใบหม่อน",
        "how": "ชาใบหม่อนมีสารที่อาจชะลอการดูดซึมคาร์บหลังมื้ออาหาร",
        "caution": "ใช้เป็นเครื่องดื่ม ไม่ทดแทนยาที่แพทย์สั่ง",
    },
    {
        "name": "อบเชย",
        "how": "มีงานวิจัยบางชิ้นว่าอาจช่วยความไวอินซูลินเล็กน้อยเมื่อใช้เป็นเครื่องเทศ",
        "caution": "อบเชย Cassia มีคูมารินสูง อย่ากินเป็นแคปซูลปริมาณมากทุกวัน",
    },
    {
        "name": "ผักเชียงดา",
        "how": "สมุนไพรภาคเหนือที่นิยมเรื่องควบคุมน้ำตาล ใช้เป็นผักหรือชา",
        "caution": "หลักฐานทางคลินิกยังจำกัด ควรบอกแพทย์ถ้ากินประจำ",
    },
    {
        "name": "ลูกซัด (Fenugreek)",
        "how": "เมล็ดมีใยอาหารสูง อาจชะลอการดูดซึมน้ำตาลหลังอาหาร",
        "caution": "อาจมีกลิ่นตัวและท้องอืด ระวังถ้าแพ้ถั่ว",
    },
    {
        "name": "ขมิ้นชัน",
        "how": "เคอร์คูมินมีฤทธิ์ต้านการอักเสบ และอาจช่วยเมตาบอลิซึมเล็กน้อย",
        "caution": "อาหารเครื่องเทศปลอดภัยกว่าผลิตภัณฑ์เข้มข้น ระวังถ้ามีนิ่วในถุงน้ำดี",
    },
    {
        "name": "กระเทียม",
        "how": "ใช้ปรุงอาหาร อาจช่วยไขมันและความดันร่วมด้วย",
        "caution": "กระเทียมสกัดอาจตีกับยาละลายลิ่มเลือด",
    },
    {
        "name": "ชาเขียว",
        "how": "คาเทชินอาจช่วยการเผาผลาญเล็กน้อย และไม่มีน้ำตาลถ้าไม่เติมหวาน",
        "caution": "อย่าเติมน้ำตาลหรือนมข้น หลีกเลี่ยงปริมาณคาเฟอีนสูงตอนดึก",
    },
]

HERB_TIPS = [
    "สมุนไพรเป็นส่วนเสริมของอาหาร ไม่ใช่ยาลดน้ำตาล และไม่สามารถแทนใบสั่งแพทย์ได้",
    "ถ้ากำลังกินยาเบาหวาน การเพิ่มสมุนไพรเข้มข้นอาจทำให้น้ำตาลต่ำเกินไป",
    "เลือกกินเป็นอาหารจริง (มะระ ผักใบ ชาไม่หวาน) ดีกว่าแคปซูลที่ไม่ได้มาตรฐาน",
    "แจ้งแพทย์ทุกครั้งก่อนใช้ผลิตภัณฑ์สมุนไพร โดยเฉพาะถ้ามีโรคไต ตับ หรือตั้งครรภ์",
]

BP_SCALE = {"systolic_min": 80, "systolic_max": 200, "diastolic_min": 40, "diastolic_max": 130}

BP_RANGES = [
    {
        "key": "normal",
        "label": "ปกติ",
        "systolic": "< 120",
        "diastolic": "< 80",
        "css": "range-ok",
        "meaning": "ความดันอยู่ในเกณฑ์ดี ควรวัดต่อเนื่องและรักษาการลดเค็ม การเดิน และการนอนให้พอ",
    },
    {
        "key": "elevated",
        "label": "สูงเล็กน้อย",
        "systolic": "120 – 129",
        "diastolic": "< 80",
        "css": "range-warn",
        "meaning": "เริ่มสูงทางซิสโตลิก — ลดโซเดียม น้ำหนักส่วนเกิน และความเครียด",
    },
    {
        "key": "stage1",
        "label": "สูงระดับ 1",
        "systolic": "130 – 139",
        "diastolic": "80 – 89",
        "css": "range-warn",
        "meaning": "เข้าเกณฑ์ความดันสูงระดับ 1 ควรวัดซ้ำหลายวัน และปรึกษาแพทย์เรื่องการดูแลหรือยา",
    },
    {
        "key": "stage2",
        "label": "สูงระดับ 2",
        "systolic": "≥ 140",
        "diastolic": "≥ 90",
        "css": "range-danger",
        "meaning": "ความดันสูงชัด ควรพบแพทย์ ห้ามหยุดยาความดันเอง",
    },
    {
        "key": "crisis",
        "label": "วิกฤต",
        "systolic": "≥ 180",
        "diastolic": "≥ 120",
        "css": "range-crisis",
        "meaning": "ถ้ามีอาการปวดหัวรุนแรง เจ็บหน้าอก ชา หรือพูดไม่ชัด ให้ไปห้องฉุกเฉินทันที",
    },
]

BP_EXPLANATION = [
    "ความดันซิสโตลิก (ตัวบน) คือแรงตอนหัวใจบีบ ไดแอสโตลิก (ตัวล่าง) คือแรงตอนหัวใจคลาย",
    "เกณฑ์ในหน้านี้ใกล้เคียง ACC/AHA และใช้ร่วมกับการจัดกลุ่มในแดชบอร์ดของแอป",
    "วัดตอนนั่งพัก 5 นาที หลังตื่นหรือก่อนกินยา หลีกเลี่ยงกาแฟและออกกำลังทันทีก่อนวัด",
    "ค่าครั้งเดียวไม่พอ — ดูแนวโน้มหลายวัน และนำกราฟจากแดชบอร์ดไปพบแพทย์ได้",
]

BMI_SCALE = {"min": 15, "max": 40}

BMI_ASIAN = [
    {
        "key": "under",
        "label": "ต่ำกว่าเกณฑ์",
        "min": 15.0,
        "max": 18.4,
        "css": "range-low",
        "meaning": "น้ำหนักน้อย อาจขาดพลังงานหรือมวลกล้ามเนื้อ ควรปรึกษาเรื่องอาหารโปรตีน",
    },
    {
        "key": "normal",
        "label": "ปกติ",
        "min": 18.5,
        "max": 22.9,
        "css": "range-ok",
        "meaning": "ช่วงที่แนะนำสำหรับคนเอเชีย เสี่ยงโรคเมตาบอลิกต่ำกว่ากลุ่มน้ำหนักเกิน",
    },
    {
        "key": "over",
        "label": "น้ำหนักเกิน",
        "min": 23.0,
        "max": 24.9,
        "css": "range-warn",
        "meaning": "เริ่มเสี่ยงความดัน น้ำตาล และไขมัน ควรเพิ่มการเดินและลดของทอด",
    },
    {
        "key": "obese1",
        "label": "อ้วน",
        "min": 25.0,
        "max": 29.9,
        "css": "range-danger",
        "meaning": "เสี่ยงโรคหัวใจ เบาหวาน และข้อเข่า ควรวางเป้าลดน้ำหนักกับแพทย์หรือนักกำหนดอาหาร",
    },
    {
        "key": "obese2",
        "label": "อ้วนมาก",
        "min": 30.0,
        "max": 40.0,
        "css": "range-crisis",
        "meaning": "ควรได้รับการดูแลเป็นระบบ ทั้งอาหาร การเคลื่อนไหว และการตรวจโรคร่วม",
    },
]

BMI_WHO = [
    {"label": "ต่ำกว่าเกณฑ์", "range": "< 18.5", "css": "range-low"},
    {"label": "ปกติ", "range": "18.5 – 24.9", "css": "range-ok"},
    {"label": "น้ำหนักเกิน", "range": "25.0 – 29.9", "css": "range-warn"},
    {"label": "อ้วน", "range": "≥ 30.0", "css": "range-danger"},
]

_segment_widths(FBS_RANGES, FBS_SCALE["min"], FBS_SCALE["max"])
_segment_widths(BMI_ASIAN, BMI_SCALE["min"], BMI_SCALE["max"])
for _row in BP_RANGES:
    _row["color"] = RANGE_COLORS.get(_row["css"], "#64748b")
    _row["badge"] = {
        "range-ok": "badge-ok",
        "range-warn": "badge-warn",
        "range-danger": "badge-danger",
        "range-crisis": "badge-danger",
    }.get(_row["css"], "badge-warn")
for _row in BMI_WHO:
    _row["color"] = RANGE_COLORS.get(_row["css"], "#64748b")
for _row in FBS_AFTER_MEAL:
    _row["color"] = RANGE_COLORS.get(_row["css"], "#64748b")

BMI_EXPLANATION = [
    "BMI = น้ำหนัก (กก.) ÷ ส่วนสูง (เมตร)² — เป็นค่าคัดกรอง ไม่แยกไขมันกับกล้ามเนื้อ",
    "แอปนี้ใช้เกณฑ์เอเชีย: ปกติ 18.5–22.9 เพราะคนเอเชียเสี่ยงโรคเมตาบอลิกที่ BMI ต่ำกว่าเกณฑ์ WHO",
    "นักกีฬาหรือคนกล้ามเนื้อมากอาจมี BMI สูงโดยไขมันไม่สูง ควรดูร่วมกับรอบเอวและ % ไขมัน",
    "รอบเอวที่น่าเป็นห่วงโดยประมาณ: ชาย ≥ 90 ซม. หญิง ≥ 80 ซม.",
]


def classify_fbs(glucose: int | None) -> dict | None:
    return _match_range(glucose, FBS_RANGES)


def classify_bp(systolic: int | None, diastolic: int | None) -> dict | None:
    if systolic is None or diastolic is None:
        return None
    if systolic >= 180 or diastolic >= 120:
        return BP_RANGES[4]
    if systolic >= 140 or diastolic >= 90:
        return BP_RANGES[3]
    if systolic >= 130 or diastolic >= 80:
        return BP_RANGES[2]
    if systolic >= 120 and diastolic < 80:
        return BP_RANGES[1]
    if systolic < 120 and diastolic < 80:
        return BP_RANGES[0]
    return BP_RANGES[2]


def classify_bmi(bmi: float | None) -> dict | None:
    return _match_range(bmi, BMI_ASIAN)


def _history_charts(*, user) -> dict[str, str]:
    since = timezone.now() - timedelta(days=30)
    fbs_qs = (
        BloodSugar.objects.filter(
            user=user,
            context=BloodSugarContext.FASTING,
            measured_at__gte=since,
        ).order_by("measured_at")
    )
    if not fbs_qs.exists():
        fbs_qs = BloodSugar.objects.filter(user=user, measured_at__gte=since).order_by("measured_at")
    bp_qs = BloodPressure.objects.filter(user=user, measured_at__gte=since).order_by("measured_at")
    weight_qs = WeightLog.objects.filter(user=user, measured_at__gte=since).order_by("measured_at")

    fbs_chart = {
        "labels": [timezone.localtime(row.measured_at).strftime("%d/%m %H:%M") for row in fbs_qs],
        "glucose": [row.glucose_mg_dl for row in fbs_qs],
    }
    bp_chart = {
        "labels": [timezone.localtime(row.measured_at).strftime("%d/%m %H:%M") for row in bp_qs],
        "systolic": [row.systolic for row in bp_qs],
        "diastolic": [row.diastolic for row in bp_qs],
    }
    if user.height_cm and weight_qs:
        height = float(user.height_cm)
        bmi_chart = {
            "labels": [timezone.localtime(row.measured_at).strftime("%d/%m") for row in weight_qs],
            "bmi": [calc_bmi(float(row.weight_kg), height) for row in weight_qs],
        }
    else:
        bmi_chart = {"labels": [], "bmi": []}
    return {
        "fbs_chart": json.dumps(fbs_chart),
        "bp_chart": json.dumps(bp_chart),
        "bmi_chart": json.dumps(bmi_chart),
    }


def get_knowledge_context(*, user) -> dict[str, Any]:
    latest_bs = BloodSugar.objects.filter(user=user).first()
    fasting = (
        BloodSugar.objects.filter(user=user, context=BloodSugarContext.FASTING).first()
    )
    fbs_value = fasting.glucose_mg_dl if fasting else (latest_bs.glucose_mg_dl if latest_bs else None)
    latest_bp = user.blood_pressures.first()
    latest_weight = WeightLog.objects.filter(user=user).first()

    latest_bmi = None
    bmi_label = None
    bmi_css = None
    if user.height_cm and latest_weight:
        latest_bmi = calc_bmi(float(latest_weight.weight_kg), float(user.height_cm))
        bmi_label, bmi_css = bmi_category(latest_bmi)

    fbs_band = classify_fbs(fbs_value)
    bp_band = classify_bp(
        latest_bp.systolic if latest_bp else None,
        latest_bp.diastolic if latest_bp else None,
    )
    bmi_band = classify_bmi(latest_bmi)

    return {
        "fbs_scale": FBS_SCALE,
        "fbs_ranges": FBS_RANGES,
        "fbs_after_meal": FBS_AFTER_MEAL,
        "fbs_explanation": FBS_EXPLANATION,
        "fbs_value": fbs_value,
        "fbs_reading": fasting,
        "fbs_band": fbs_band,
        "fbs_marker": _marker_percent(fbs_value, FBS_SCALE["min"], FBS_SCALE["max"]),
        "latest_bs": latest_bs,
        "medicines": MEDICINES,
        "herbs": HERBS,
        "herb_tips": HERB_TIPS,
        "bp_scale": BP_SCALE,
        "bp_ranges": BP_RANGES,
        "bp_explanation": BP_EXPLANATION,
        "latest_bp": latest_bp,
        "bp_band": bp_band,
        "bp_sys_marker": _marker_percent(
            latest_bp.systolic if latest_bp else None,
            BP_SCALE["systolic_min"],
            BP_SCALE["systolic_max"],
        ),
        "bp_dia_marker": _marker_percent(
            latest_bp.diastolic if latest_bp else None,
            BP_SCALE["diastolic_min"],
            BP_SCALE["diastolic_max"],
        ),
        "bmi_scale": BMI_SCALE,
        "bmi_asian": BMI_ASIAN,
        "bmi_who": BMI_WHO,
        "bmi_explanation": BMI_EXPLANATION,
        "latest_weight": latest_weight,
        "latest_bmi": latest_bmi,
        "bmi_category": bmi_label,
        "bmi_category_class": bmi_css,
        "bmi_band": bmi_band,
        "bmi_marker": _marker_percent(latest_bmi, BMI_SCALE["min"], BMI_SCALE["max"]),
        "height_cm": user.height_cm,
        "compare_values": json.dumps({
            "fbs": fbs_value,
            "systolic": latest_bp.systolic if latest_bp else None,
            "diastolic": latest_bp.diastolic if latest_bp else None,
            "bmi": latest_bmi,
        }),
        **_history_charts(user=user),
    }
