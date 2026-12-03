"""วิเคราะห์สุขภาพด้วย AI (OpenAI) หรือกฎพื้นฐานเมื่อไม่มี API key"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from apps.accounts.ai_config import get_openai_api_key, get_openai_model

from apps.nutrition.blood_pressure_advice import get_blood_pressure_advice
from apps.nutrition.blood_sugar_advice import get_blood_sugar_food_advice

from .health_summary import build_health_snapshot

logger = logging.getLogger(__name__)

DISCLAIMER = (
    "คำแนะนำนี้เป็นเพียงข้อมูลเบื้องต้นเพื่อการดูแลสุขภาพ ไม่ใช่การวินิจฉัยทางการแพทย์ "
    "หากมีอาการผิดปกติหรือค่าสุขภาพสูงผิดปกติ ควรปรึกษาแพทย์หรือบุคลากรสาธารณสุข"
)


def _section(title: str, status: str, summary: str, recommendations: list[str]) -> dict:
    return {
        "title": title,
        "status": status,
        "summary": summary,
        "recommendations": recommendations,
    }


def _rule_based_analysis(snapshot: dict) -> dict:
    sections: list[dict] = []
    general: list[str] = []
    concerns: list[str] = []

    counts = snapshot["record_counts"]
    if counts["blood_pressure"] + counts["weight"] + counts["blood_sugar"] == 0:
        return {
            "overall_summary": (
                "ยังไม่มีข้อมูลสุขภาพเพียงพอสำหรับการวิเคราะห์ "
                "เริ่มบันทึกความดัน น้ำหนัก หรือน้ำตาลในเลือดเพื่อรับคำแนะนำที่เหมาะสม"
            ),
            "sections": [],
            "general_recommendations": [
                "บันทึกค่าสุขภาพอย่างน้อยสัปดาห์ละ 2-3 ครั้ง",
                "วัดความดันและน้ำตาลในเวลาเดิมเพื่อเปรียบเทียบได้ง่าย",
            ],
            "food_advice": get_blood_sugar_food_advice(),
            "bp_advice": get_blood_pressure_advice(),
            "medical_disclaimer": DISCLAIMER,
        }

    bp = snapshot["blood_pressure"]
    if bp["systolic"]:
        sys_latest = bp["systolic"]["latest"]
        dia_latest = bp["diastolic"]["latest"] if bp["diastolic"] else None
        recs: list[str] = []
        if sys_latest >= 140 or (dia_latest and dia_latest >= 90):
            status, summary = "เฝ้าระวัง", (
                f"ความดันล่าสุด {int(sys_latest)}/{int(dia_latest)} mmHg อยู่ในเกณฑ์สูง "
                f"ค่าเฉลี่ย systolic {bp['systolic']['avg']} mmHg"
            )
            recs = [
                "ลดโซเดียม งดอาหารหวานเค็ม",
                "ออกกำลังกายสม่ำเสมอ 30 นาที/วัน",
                "วัดความดันทุกวันในเวลาเดิม",
                "ปรึกษาแพทยนหากค่าสูงต่อเนื่อง",
            ]
            concerns.append("ความดันโลหิตสูง")
        elif sys_latest >= 130:
            status, summary = "เฝ้าระวัง", (
                f"ความดันล่าสุด {int(sys_latest)}/{int(dia_latest)} mmHg สูงกว่าปกติเล็กน้อย"
            )
            recs = ["ลดเค็ม นอนพักผ่อนเพียงพอ", "ติดตามความดันสัปดาห์ละ 3-4 ครั้ง"]
        else:
            status, summary = "ปกติ", (
                f"ความดันล่าสุด {int(sys_latest)}/{int(dia_latest)} mmHg อยู่ในเกณฑ์ดี"
            )
            recs = ["รักษารูปแบบการกินและออกกำลังกายปัจจุบัน"]
        if bp["pulse_bpm"]:
            summary += f" ชีพจรเฉลี่ย {bp['pulse_bpm']['avg']} bpm"
        sections.append(_section("ความดันโลหิต", status, summary, recs))

    wt = snapshot["weight"]
    if wt["kg"]:
        latest_kg = wt["kg"]["latest"]
        recs = ["ชั่งน้ำหนักสัปดาห์ละ 1-2 ครั้งในเวลาเดิม"]
        trend = wt.get("trend")
        if trend == "เพิ่มขึ้น":
            status, summary = "เฝ้าระวัง", f"น้ำหนักล่าสุด {latest_kg} kg มีแนวโน้มเพิ่มขึ้นในช่วง 30 วัน"
            recs += ["ควบคุมแคลอรี่ เพิ่มผักและโปรตีน", "เดินหรือออกกำลังกายเบาๆ ทุกวัน"]
            concerns.append("น้ำหนักเพิ่มขึ้น")
        elif trend == "ลดลง":
            status, summary = "ปกติ", f"น้ำหนักล่าสุด {latest_kg} kg มีแนวโน้มลดลง"
            recs.append("รักษาการลดน้ำหนักอย่างค่อยเป็นค่อยไป หลีกเลี่ยงการอดอาหารรุนแรง")
        else:
            status, summary = "ปกติ", f"น้ำหนักล่าสุด {latest_kg} kg ค่อนข้างคงที่"
        if wt["body_fat_percent"]:
            summary += f" ไขมันในร่างกายเฉลี่ย {wt['body_fat_percent']['avg']}%"
        sections.append(_section("น้ำหนัก", status, summary, recs))

    bs = snapshot["blood_sugar"]
    if bs["mg_dl"]:
        latest = bs["mg_dl"]["latest"]
        if latest >= 126:
            status, summary, recs = "เฝ้าระวัง", (
                f"น้ำตาลล่าสุด {int(latest)} mg/dL สูง ควรติดตามอย่างใกล้ชิด"
            ), [
                "ลดน้ำตาลและแป้งขัดขาว",
                "วัดน้ำตาลก่อนอาหารและหลังอาหาร 2 ชม.",
                "ปรึกษาแพทยนเพื่อตรวจเพิ่มเติม",
            ]
            concerns.append("น้ำตาลในเลือดสูง")
        elif latest >= 100:
            status, summary, recs = "เฝ้าระวัง", (
                f"น้ำตาลล่าสุด {int(latest)} mg/dL สูงกว่าปกติเล็กน้อย"
            ), ["ลดของหวาน", "เพิ่มการเคลื่อนไหวหลังมื้ออาหาร"]
        else:
            status, summary, recs = "ปกติ", (
                f"น้ำตาลล่าสุด {int(latest)} mg/dL อยู่ในเกณฑ์ดี"
            ), ["รักษาพฤติกรรมการกินปัจจุบัน"]
        sections.append(_section("น้ำตาลในเลือด", status, summary, recs))

    profile = snapshot["profile"]
    if profile.get("age") and profile["age"] >= 40:
        general.append("อายุ 40 ปีขึ้นไป ควรตรวจสุขภาพประจำปีและคัดกรองความดัน/น้ำตาลเป็นประจำ")
    if concerns:
        overall = (
            f"จากข้อมูล 30 วันล่าสุด พบประเด็นที่ควรเฝ้าระวัง: {', '.join(concerns)} "
            "แนะนำปรับพฤติกรรมและติดตามค่าสุขภาพอย่างสม่ำเสมอ"
        )
        general.append("บันทึกค่าสุขภาพต่อเนื่องเพื่อดูแนวโน้มก่อนพบแพทย์")
    else:
        overall = (
            "ภาพรวมค่าสุขภาพในช่วงที่ผ่านมาอยู่ในเกณฑ์ที่ดี "
            "ควรรักษาการบันทึกข้อมูลและพฤติกรรมสุขภาพปัจจุบัน"
        )
        general.append("ออกกำลังกายอย่างน้อย 150 นาที/สัปดาห์")
        general.append("ดื่มน้ำเพียงพอและนอนพักผ่อน 7-8 ชั่วโมง")

    return {
        "overall_summary": overall,
        "sections": sections,
        "general_recommendations": general,
        "food_advice": _food_advice_for_snapshot(snapshot),
        "bp_advice": _bp_advice_for_snapshot(snapshot),
        "medical_disclaimer": DISCLAIMER,
    }


def _food_advice_for_snapshot(snapshot: dict) -> dict:
    latest = None
    bs = snapshot.get("blood_sugar", {})
    if bs.get("mg_dl"):
        latest = int(bs["mg_dl"]["latest"])
    return get_blood_sugar_food_advice(latest_glucose=latest)


def _bp_advice_for_snapshot(snapshot: dict) -> dict:
    systolic = diastolic = None
    bp = snapshot.get("blood_pressure", {})
    if bp.get("systolic"):
        systolic = int(bp["systolic"]["latest"])
    if bp.get("diastolic"):
        diastolic = int(bp["diastolic"]["latest"])
    return get_blood_pressure_advice(
        latest_systolic=systolic,
        latest_diastolic=diastolic,
    )


def _call_openai(snapshot: dict) -> dict:
    api_key = get_openai_api_key()
    model = get_openai_model()
    if not api_key:
        raise ValueError("OPENAI_API_KEY not configured")

    system_prompt = """คุณเป็นที่ปรึกษาสุขภาพเบื้องต้น วิเคราะห์ข้อมูลสุขภาพและให้คำแนะนำเป็นภาษาไทย
ตอบเป็น JSON เท่านั้น รูปแบบ:
{
  "overall_summary": "สรุปภาพรวม 2-3 ประโยค",
  "sections": [
    {
      "title": "ชื่อหัวข้อ เช่น ความดันโลหิต",
      "status": "ปกติ|เฝ้าระวัง|เสี่ยง",
      "summary": "สรุปสั้นๆ",
      "recommendations": ["คำแนะนำ 1", "คำแนะนำ 2"]
    }
  ],
  "general_recommendations": ["คำแนะนำทั่วไป"],
  "food_advice": {
    "intro": "สรุปคำแนะนำอาหารลดน้ำตาล",
    "meal_tips": ["เคล็ดลับการกิน"],
    "recommended": [{"name": "ชื่ออาหาร", "reason": "เหตุผล"}],
    "avoid": [{"name": "ชื่ออาหาร", "reason": "เหตุผล"}]
  },
  "bp_advice": {
    "intro": "สรุปคำแนะนำควบคุมความดัน",
    "lifestyle_tips": ["การดูแลตนเอง"],
    "meal_tips": ["หลักการกิน"],
    "recommended": [{"name": "ชื่ออาหาร", "reason": "เหตุผล"}],
    "avoid": [{"name": "ชื่ออาหาร", "reason": "เหตุผล"}]
  },
  "medical_disclaimer": "ข้อความปฏิเสธความรับผิดทางการแพทย์"
}
ห้ามวินิจฉัยโรค ให้คำแนะนำเพื่อการดูแลตนเองและแนะนำพบแพทยนเมื่อจำเป็น"""

    user_prompt = f"วิเคราะห์ข้อมูลสุขภาพต่อไปนี้:\n{json.dumps(snapshot, ensure_ascii=False, indent=2)}"

    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.4,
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
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode())

    content = data["choices"][0]["message"]["content"]
    result = json.loads(content)
    result.setdefault("medical_disclaimer", DISCLAIMER)
    if "food_advice" not in result:
        result["food_advice"] = _food_advice_for_snapshot(snapshot)
    if "bp_advice" not in result:
        result["bp_advice"] = _bp_advice_for_snapshot(snapshot)
    return result


def analyze_health(user, *, days: int = 30) -> tuple[dict, str]:
    """Return (analysis_dict, source) where source is 'ai' or 'rules'."""
    snapshot = build_health_snapshot(user, days=days)

    api_key = get_openai_api_key()
    if api_key:
        try:
            return _call_openai(snapshot), "ai"
        except (urllib.error.URLError, urllib.error.HTTPError, KeyError, json.JSONDecodeError, ValueError) as exc:
            logger.warning("AI analysis failed, using rules: %s", exc)

    return _rule_based_analysis(snapshot), "rules"
