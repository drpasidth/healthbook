from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.nutrition.models import Food, FoodSource, Serving

# (name, name_en, kcal, protein, carbs, fat, fiber, sodium_mg) — ทุกค่า "ต่อ 100 g"
# servings: [(label, gram_weight), ...]
THAI_FOODS: list[tuple] = [
    # --- ข้าว / แป้ง ---
    ("ข้าวสวย", "Steamed jasmine rice", 130, 2.7, 28.0, 0.3, 0.4, 1, [("1 ทัพพี", 60)]),
    ("ข้าวเหนียวนึ่ง", "Steamed sticky rice", 181, 3.5, 39.8, 0.4, 0.5, 3, [("1 ก้อน", 90)]),
    ("ข้าวกล้อง", "Brown rice", 123, 2.7, 25.6, 1.0, 1.6, 2, [("1 ทัพพี", 60)]),
    ("ขนมปังโฮลวีต", "Whole wheat bread", 247, 13.0, 41.0, 3.4, 6.8, 450, [("1 แผ่น", 30)]),
    ("เส้นก๋วยเตี๋ยวเส้นเล็กลวก", "Boiled thin rice noodle", 109, 1.8, 24.9, 0.2, 0.9, 25, [("1 ชาม", 150)]),
    ("บะหมี่เหลืองลวก", "Boiled egg noodle", 138, 4.5, 25.0, 2.1, 1.2, 180, [("1 ก้อน", 60)]),

    # --- เนื้อสัตว์ / โปรตีน ---
    ("อกไก่ต้ม (ไม่มีหนัง)", "Boiled chicken breast, skinless", 165, 31.0, 0.0, 3.6, 0.0, 74, [("1 ชิ้น", 120)]),
    ("สะโพกไก่ย่าง", "Grilled chicken thigh", 209, 26.0, 0.0, 10.9, 0.0, 90, [("1 ชิ้น", 100)]),
    ("หมูสันในย่าง", "Grilled pork tenderloin", 143, 26.0, 0.0, 3.5, 0.0, 60, [("1 ชิ้น", 100)]),
    ("หมูสามชั้นทอด", "Fried pork belly", 518, 15.0, 0.5, 50.0, 0.0, 120, [("1 ชิ้น", 30)]),
    ("เนื้อวัวย่าง", "Grilled beef", 217, 26.0, 0.0, 12.0, 0.0, 65, [("1 ชิ้น", 100)]),
    ("ปลาทูนึ่ง", "Steamed short mackerel", 159, 22.0, 0.0, 7.7, 0.0, 95, [("1 ตัว", 70)]),
    ("ปลาแซลมอนย่าง", "Grilled salmon", 208, 22.1, 0.0, 13.4, 0.0, 61, [("1 ชิ้น", 120)]),
    ("กุ้งต้ม", "Boiled shrimp", 99, 24.0, 0.2, 0.3, 0.0, 111, [("1 ตัวกลาง", 15)]),
    ("ไข่ไก่ต้ม", "Boiled chicken egg", 155, 12.6, 1.1, 10.6, 0.0, 124, [("1 ฟอง", 50)]),
    ("ไข่ดาวน้ำมัน", "Fried egg", 196, 13.6, 0.8, 15.3, 0.0, 207, [("1 ฟอง", 55)]),
    ("เต้าหู้ขาวอ่อน", "Soft tofu", 76, 8.1, 1.9, 4.8, 0.3, 7, [("1 หลอด", 120)]),
    ("อกไก่ทอด (มีแป้ง)", "Fried breaded chicken", 290, 22.0, 12.0, 17.0, 0.6, 380, [("1 ชิ้น", 100)]),

    # --- อาหารจานเดียว ---
    ("ข้าวผัดกะเพราหมูสับไข่ดาว", "Pad kaphrao pork with fried egg on rice", 175, 8.5, 20.0, 6.9, 1.0, 480, [("1 จาน", 350)]),
    ("ข้าวมันไก่", "Hainanese chicken rice", 200, 9.0, 24.0, 7.8, 0.6, 420, [("1 จาน", 330)]),
    ("ข้าวขาหมู", "Stewed pork leg on rice", 195, 9.5, 22.0, 7.5, 0.8, 560, [("1 จาน", 350)]),
    ("ข้าวหมูกรอบ", "Crispy pork on rice", 235, 9.0, 23.0, 12.0, 0.7, 520, [("1 จาน", 320)]),
    ("ผัดไทยกุ้งสด", "Pad thai with shrimp", 190, 8.0, 26.0, 6.2, 1.5, 610, [("1 จาน", 300)]),
    ("ผัดซีอิ๊วหมู", "Pad see ew with pork", 185, 7.5, 24.0, 6.5, 1.3, 680, [("1 จาน", 300)]),
    ("ข้าวคลุกกะปิ", "Shrimp paste fried rice", 190, 7.0, 27.0, 6.0, 1.4, 720, [("1 จาน", 300)]),
    ("ก๋วยเตี๋ยวน้ำใสหมู", "Clear pork noodle soup", 60, 4.5, 8.0, 1.2, 0.6, 480, [("1 ชาม", 450)]),
    ("ก๋วยเตี๋ยวต้มยำหมู", "Tom yum noodle with pork", 85, 5.0, 10.5, 2.7, 0.8, 620, [("1 ชาม", 450)]),
    ("ข้าวซอยไก่", "Khao soi with chicken", 145, 6.5, 14.0, 7.2, 1.2, 540, [("1 ชาม", 400)]),
    ("ข้าวราดแกงเขียวหวานไก่", "Green curry chicken on rice", 150, 6.5, 18.0, 6.0, 1.3, 500, [("1 จาน", 350)]),
    ("ข้าวราดพะแนงหมู", "Panang pork on rice", 165, 7.0, 19.0, 7.0, 1.1, 520, [("1 จาน", 350)]),

    # --- กับข้าว / ต้ม-ยำ ---
    ("ต้มยำกุ้งน้ำใส", "Clear tom yum goong", 45, 5.0, 3.0, 1.5, 0.7, 640, [("1 ถ้วย", 250)]),
    ("แกงจืดเต้าหู้หมูสับ", "Clear soup with tofu and pork", 42, 4.0, 2.5, 1.8, 0.4, 420, [("1 ถ้วย", 250)]),
    ("ส้มตำไทย", "Green papaya salad", 55, 1.8, 10.0, 1.0, 2.2, 620, [("1 จาน", 200)]),
    ("ลาบหมู", "Spicy minced pork salad", 145, 15.0, 4.0, 7.5, 1.0, 680, [("1 จาน", 150)]),
    ("ยำวุ้นเส้นทะเล", "Spicy glass noodle salad", 95, 6.0, 13.0, 2.0, 0.8, 700, [("1 จาน", 200)]),
    ("ผัดผักบุ้งไฟแดง", "Stir-fried morning glory", 75, 2.5, 5.0, 5.0, 2.0, 560, [("1 จาน", 150)]),
    ("ไข่เจียวหมูสับ", "Thai pork omelette", 245, 13.0, 2.0, 20.0, 0.2, 340, [("1 จาน", 120)]),
    ("แกงส้มผักรวมกุ้ง", "Sour curry with shrimp", 55, 5.5, 5.0, 1.5, 1.6, 720, [("1 ถ้วย", 250)]),

    # --- ผัก / ผลไม้ ---
    ("บรอกโคลีลวก", "Boiled broccoli", 35, 2.4, 7.2, 0.4, 3.3, 41, [("1 ถ้วย", 90)]),
    ("แตงกวา", "Cucumber", 15, 0.7, 3.6, 0.1, 0.5, 2, [("1 ลูก", 100)]),
    ("กล้วยน้ำว้า", "Cultivated banana", 89, 1.1, 22.8, 0.3, 2.6, 1, [("1 ผล", 60)]),
    ("มะละกอสุก", "Ripe papaya", 43, 0.5, 10.8, 0.3, 1.7, 8, [("1 ถ้วย", 140)]),
    ("มะม่วงน้ำดอกไม้สุก", "Ripe mango", 60, 0.8, 15.0, 0.4, 1.6, 1, [("1 ผล", 200)]),
    ("ฝรั่ง", "Guava", 68, 2.6, 14.3, 1.0, 5.4, 2, [("1 ผล", 180)]),
    ("แตงโม", "Watermelon", 30, 0.6, 7.6, 0.2, 0.4, 1, [("1 ชิ้น", 150)]),

    # --- ของหวาน / เครื่องดื่ม ---
    ("ข้าวเหนียวมะม่วง", "Mango sticky rice", 230, 3.0, 42.0, 6.0, 1.2, 90, [("1 จาน", 250)]),
    ("ชาไทยเย็น (นมข้น)", "Thai iced milk tea", 95, 1.5, 15.0, 3.2, 0.0, 45, [("1 แก้ว", 300)]),
    ("กาแฟดำไม่ใส่น้ำตาล", "Black coffee, unsweetened", 2, 0.3, 0.0, 0.0, 0.0, 5, [("1 แก้ว", 240)]),
    ("นมวัวรสจืด", "Plain milk", 61, 3.2, 4.8, 3.3, 0.0, 43, [("1 กล่อง", 200)]),
    ("โยเกิร์ตกรีกรสธรรมชาติ", "Plain Greek yogurt", 59, 10.0, 3.6, 0.4, 0.0, 36, [("1 ถ้วย", 150)]),
]


class Command(BaseCommand):
    help = "Seed ฐานข้อมูลอาหารไทยเริ่มต้น (idempotent — รันซ้ำได้)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--overwrite", action="store_true",
            help="เขียนทับค่าโภชนาการของเมนูที่มีอยู่แล้ว",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        overwrite: bool = options["overwrite"]
        created_count = updated_count = 0

        for name, name_en, kcal, protein, carbs, fat, fiber, sodium, servings in THAI_FOODS:
            nutrition = {
                "name_en": name_en,
                "calories_kcal": Decimal(str(kcal)),
                "protein_g": Decimal(str(protein)),
                "carbs_g": Decimal(str(carbs)),
                "fat_g": Decimal(str(fat)),
                "fiber_g": Decimal(str(fiber)),
                "sodium_mg": Decimal(str(sodium)),
            }

            food, created = Food.objects.get_or_create(
                name=name, source=FoodSource.THAI,
                defaults=nutrition,
            )
            if created:
                created_count += 1
            elif overwrite:
                # อัปเดตเฉพาะเมื่อสั่ง --overwrite เพื่อไม่ทับค่าที่ user แก้เอง
                for field, value in nutrition.items():
                    setattr(food, field, value)
                food.save(update_fields=list(nutrition.keys()))
                updated_count += 1

            for label, gram_weight in servings:
                Serving.objects.get_or_create(
                    food=food, label=label,
                    defaults={"gram_weight": Decimal(str(gram_weight))},
                )

        self.stdout.write(self.style.SUCCESS(
            f"เสร็จสิ้น: สร้างใหม่ {created_count} รายการ, อัปเดต {updated_count} รายการ"
        ))