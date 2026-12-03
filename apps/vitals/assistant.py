"""ผู้ช่วยถาม-ตอบสุขภาพ — ใช้ OpenAI ถ้ามีคีย์ ไม่เช่นนั้นตอบจากเกณฑ์มาตรฐาน"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from apps.accounts.ai_config import get_openai_api_key, get_openai_model
from apps.nutrition.blood_pressure_advice import get_blood_pressure_advice
from apps.nutrition.blood_sugar_advice import get_blood_sugar_food_advice
from apps.nutrition.knowledge import (
    BMI_ASIAN,
    BMI_EXPLANATION,
    BP_EXPLANATION,
    BP_MEDICINES,
    BP_RANGES,
    FBS_EXPLANATION,
    FBS_RANGES,
    HERB_TIPS,
    HERBS,
    MEDICINES,
    classify_bmi,
    classify_bp,
    classify_fbs,
)
from apps.vitals.bmi import calc_bmi
from apps.vitals.health_summary import build_health_snapshot

logger = logging.getLogger(__name__)

DISCLAIMER = (
    "ข้อมูลนี้เพื่อการดูแลตนเองเบื้องต้น ไม่ใช่การวินิจฉัยหรือใบสั่งแพทย์ "
    "ห้ามเริ่ม หยุด หรือปรับยาเอง หากมีอาการผิดปกติควรปรึกษาแพทย์"
)

MAX_QUESTION_LEN = 500
HISTORY_LIMIT = 8

FOOD_WORDS = (
    "อาหาร", "กิน", "ทาน", "เมนู", "ข้าว", "ผลไม้", "เค็ม", "หวาน", "หลีกเลี่ยง",
    "โซเดียม", "คาร์บ", "มื้อ", "ของว่าง", "เครื่องดื่ม", "ผัก", "โปรตีน",
)
MED_WORDS = (
    "ยา", "สมุนไพร", "metformin", "เมทฟอร์มิน", "อินซูลิน", "insulin", "herb",
    "amlodipine", "losartan", "ยาความดัน", "ยาเบาหวาน", "ยาลดน้ำตาล", "ยาลดความดัน",
    "มะระ", "อบเชย", "ใบหม่อน", "ผักเชียงดา",
)
SUGAR_WORDS = ("น้ำตาล", "fbs", "glucose", "เบาหวาน", "น้ำตาลในเลือด")
BP_WORDS = ("ความดัน", "bp", "ซิสโตลิก", "ไดแอสโตลิก", "โลหิต", "เค็ม", "โซเดียม")
BMI_WORDS = ("bmi", "น้ำหนัก", "อ้วน", "ดัชนี")


def _compact_food(advice: dict) -> dict:
    return {
        "intro": advice.get("intro", ""),
        "meal_tips": advice.get("meal_tips", [])[:6],
        "lifestyle_tips": advice.get("lifestyle_tips", [])[:4],
        "recommended": [
            {"name": item["name"], "reason": item.get("reason", "")}
            for item in advice.get("recommended", [])[:8]
        ],
        "avoid": [
            {"name": item["name"], "reason": item.get("reason", "")}
            for item in advice.get("avoid", [])[:8]
        ],
        "sample_meals": advice.get("sample_meals", [])[:3],
    }


def _latest_values(user) -> dict:
    snap = build_health_snapshot(user, days=30)
    bp = snap["blood_pressure"]
    bs = snap["blood_sugar"]
    wt = snap["weight"]
    systolic = int(bp["systolic"]["latest"]) if bp.get("systolic") else None
    diastolic = int(bp["diastolic"]["latest"]) if bp.get("diastolic") else None
    glucose = int(bs["mg_dl"]["latest"]) if bs.get("mg_dl") else None
    weight = wt["kg"]["latest"] if wt.get("kg") else None
    bmi = None
    if user.height_cm and weight:
        bmi = calc_bmi(float(weight), float(user.height_cm))
    sugar_food = _compact_food(get_blood_sugar_food_advice(latest_glucose=glucose))
    bp_food = _compact_food(
        get_blood_pressure_advice(latest_systolic=systolic, latest_diastolic=diastolic)
    )
    return {
        "snapshot": snap,
        "systolic": systolic,
        "diastolic": diastolic,
        "glucose": glucose,
        "bmi": bmi,
        "weight": weight,
        "height_cm": float(user.height_cm) if user.height_cm else None,
        "bp_band": classify_bp(systolic, diastolic),
        "fbs_band": classify_fbs(glucose),
        "bmi_band": classify_bmi(bmi),
        "sugar_food": sugar_food,
        "bp_food": bp_food,
        "medicines": MEDICINES,
        "bp_medicines": BP_MEDICINES,
        "herbs": HERBS,
        "herb_tips": HERB_TIPS,
    }


def _fmt_ranges(rows: list[dict], unit: str) -> str:
    parts = []
    for row in rows:
        if "systolic" in row:
            parts.append(f"- {row['label']}: บน {row['systolic']} / ล่าง {row['diastolic']}")
        else:
            high = row.get("max")
            low = row.get("min")
            if low is not None and high is not None:
                parts.append(f"- {row['label']}: {low}–{high} {unit}")
            else:
                parts.append(f"- {row['label']}: {row.get('range', '')}")
    return "\n".join(parts)


def _fmt_food(title: str, advice: dict) -> str:
    lines = [title, advice.get("intro", "")]
    tips = advice.get("meal_tips") or []
    if tips:
        lines.append("หลักการกิน:")
        lines.extend(f"- {tip}" for tip in tips[:5])
    rec = advice.get("recommended") or []
    if rec:
        lines.append("อาหารที่แนะนำ:")
        lines.extend(f"- {item['name']}: {item.get('reason', '')}" for item in rec[:6])
    avoid = advice.get("avoid") or []
    if avoid:
        lines.append("ควรหลีกเลี่ยง/ลด:")
        lines.extend(f"- {item['name']}: {item.get('reason', '')}" for item in avoid[:6])
    meals = advice.get("sample_meals") or []
    if meals:
        lines.append("ตัวอย่างเมนู:")
        for meal in meals:
            items = ", ".join(meal.get("items", [])[:4])
            lines.append(f"- {meal.get('meal', '')}: {items}")
    return "\n".join(line for line in lines if line)


def _fmt_meds(title: str, rows: list[dict]) -> str:
    lines = [title]
    for row in rows:
        lines.append(
            f"- {row['name']} ({row['klass']}): {row['how']} ข้อควรรู้: {row['note']}"
        )
    return "\n".join(lines)


def _rule_answer(question: str, ctx: dict) -> str:
    q = question.lower()
    bits: list[str] = []
    about_sugar = any(w in q for w in SUGAR_WORDS)
    about_bp = any(w in q for w in BP_WORDS)
    about_bmi = any(w in q for w in BMI_WORDS)
    about_food = any(w in q for w in FOOD_WORDS)
    about_med = any(w in q for w in MED_WORDS)

    if about_food:
        if about_bp and not about_sugar:
            bits.append(_fmt_food("อาหารสำหรับควบคุมความดัน", ctx["bp_food"]))
        else:
            bits.append(_fmt_food("อาหารสำหรับควบคุมน้ำตาล", ctx["sugar_food"]))
            if about_bp:
                bits.append(_fmt_food("อาหารสำหรับควบคุมความดัน", ctx["bp_food"]))

    if about_med:
        want_bp_med = about_bp or "ความดัน" in q
        want_sugar_med = about_sugar or "เบาหวาน" in q or "น้ำตาล" in q or not want_bp_med
        if want_sugar_med:
            bits.append(_fmt_meds("ยาที่ใช้ลดน้ำตาลตามแพทย์สั่ง (ห้ามซื้อกินเอง)", ctx["medicines"]))
            bits.append("สมุนไพรเป็นส่วนเสริม ไม่แทนยา:\n" + "\n".join(ctx["herb_tips"][:3]))
            bits.extend(
                f"- {h['name']}: {h['how']} ข้อควรระวัง: {h['caution']}"
                for h in ctx["herbs"][:6]
            )
        if want_bp_med:
            bits.append(_fmt_meds("ยาความดันที่ใช้ตามแพทย์สั่ง (ห้ามหยุดเอง)", ctx["bp_medicines"]))

    if about_sugar and not about_food:
        bits.append("เกณฑ์น้ำตาลขณะอดอาหาร (FBS, mg/dL):\n" + _fmt_ranges(FBS_RANGES, "mg/dL"))
        bits.append("\n".join(FBS_EXPLANATION[:3]))
        if ctx["glucose"] is not None:
            band = ctx["fbs_band"]
            label = band["label"] if band else "—"
            bits.append(f"ค่าน้ำตาลล่าสุดของคุณคือ {ctx['glucose']} mg/dL ({label})")
            if band:
                bits.append(band["meaning"])

    if about_bp and not about_food and not about_med:
        bits.append("เกณฑ์ความดันโลหิต (mmHg):\n" + _fmt_ranges(BP_RANGES, "mmHg"))
        bits.append("\n".join(BP_EXPLANATION[:3]))
        if ctx["systolic"] is not None:
            band = ctx["bp_band"]
            label = band["label"] if band else "—"
            bits.append(
                f"ความดันล่าสุดของคุณคือ {ctx['systolic']}/{ctx['diastolic']} mmHg ({label})"
            )
            if band:
                bits.append(band["meaning"])

    if about_bmi:
        bits.append(
            "เกณฑ์ BMI เอเชีย:\n"
            + "\n".join(f"- {row['label']}: {row['min']}–{row['max']}" for row in BMI_ASIAN)
        )
        bits.append("\n".join(BMI_EXPLANATION[:2]))
        if ctx["bmi"] is not None:
            band = ctx["bmi_band"]
            label = band["label"] if band else "—"
            bits.append(f"BMI ล่าสุดของคุณคือ {ctx['bmi']} ({label})")
            if band:
                bits.append(band["meaning"])
        elif not ctx["height_cm"]:
            bits.append("กรอกส่วนสูงที่แดชบอร์ดและบันทึกน้ำหนัก เพื่อคำนวณ BMI")

    if not bits:
        bits = [
            "ถามได้เรื่องเกณฑ์น้ำตาล ความดัน BMI รวมถึงอาหารที่ควรกิน/ควรเลี่ยง และยาหรือสมุนไพร",
            "ตัวอย่าง: “กินอะไรลดน้ำตาล” / “อาหารลดความดัน” / “ยา metformin ทำงานอย่างไร” / “สมุนไพรอะไรช่วย FBS”",
        ]
        if ctx["glucose"] is not None:
            bits.append(f"น้ำตาลล่าสุด {ctx['glucose']} mg/dL")
        if ctx["systolic"] is not None:
            bits.append(f"ความดันล่าสุด {ctx['systolic']}/{ctx['diastolic']} mmHg")
        if ctx["bmi"] is not None:
            bits.append(f"BMI ล่าสุด {ctx['bmi']}")

    bits.append(DISCLAIMER)
    return "\n\n".join(bits)


def _call_openai(question: str, history: list[dict], ctx: dict) -> str:
    api_key = get_openai_api_key()
    if not api_key:
        raise ValueError("OPENAI_API_KEY not configured")

    catalogs = {
        "sugar_food": ctx["sugar_food"],
        "bp_food": ctx["bp_food"],
        "diabetes_medicines": ctx["medicines"],
        "bp_medicines": ctx["bp_medicines"],
        "herbs": ctx["herbs"],
        "herb_tips": ctx["herb_tips"],
    }
    system = (
        "คุณเป็นผู้ช่วยสุขภาพของแอป Healthbook ตอบเป็นภาษาไทย กระชับ ชัดเจน "
        "ตอบได้ทั้งเกณฑ์ FBS ความดัน BMI อาหารที่แนะนำ/ควรเลี่ยง เมนูตัวอย่าง "
        "และความรู้เรื่องยากับสมุนไพรจากข้อมูลที่ให้มา "
        "ห้ามวินิจฉัยโรค ห้ามสั่งเริ่ม หยุด หรือปรับขนาดยา "
        "ถ้าถามเรื่องยาให้อธิบายกลไกและข้อควรรู้ แล้วย้ำว่าต้องใช้ตามใบสั่งแพทย์ "
        "ถ้าถามเรื่องอาหาร ให้ยกตัวอย่างเมนูและอาหารเลี่ยงจากข้อมูลที่ให้ "
        "ปิดท้ายว่าข้อมูลนี้ไม่ใช่คำแนะนำทางการแพทย์\n\n"
        f"ข้อมูลสุขภาพ 30 วันล่าสุดของผู้ใช้:\n{json.dumps(ctx['snapshot'], ensure_ascii=False)}\n\n"
        f"คลังอาหารและยาในแอป:\n{json.dumps(catalogs, ensure_ascii=False)}"
    )
    messages = [{"role": "system", "content": system}]
    for item in history[-HISTORY_LIMIT:]:
        role = item.get("role")
        content = (item.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content[:2000]})
    messages.append({"role": "user", "content": question})

    body = json.dumps({
        "model": get_openai_model(),
        "messages": messages,
        "temperature": 0.4,
        "max_tokens": 900,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode())
    return data["choices"][0]["message"]["content"].strip()


def answer_question(user, question: str, history: list[dict] | None = None) -> tuple[str, str]:
    """Return (answer, source) where source is 'ai' or 'rules'."""
    text = (question or "").strip()
    if not text:
        return "กรุณาพิมพ์คำถาม เช่น กินอะไรลดน้ำตาล หรือยา metformin ทำงานอย่างไร", "rules"
    if len(text) > MAX_QUESTION_LEN:
        text = text[:MAX_QUESTION_LEN]

    ctx = _latest_values(user)
    history = history or []
    if get_openai_api_key():
        try:
            return _call_openai(text, history, ctx), "ai"
        except (
            urllib.error.URLError,
            urllib.error.HTTPError,
            KeyError,
            json.JSONDecodeError,
            ValueError,
            TimeoutError,
        ) as exc:
            logger.warning("AI assistant failed, using rules: %s", exc)
    return _rule_answer(text, ctx), "rules"
