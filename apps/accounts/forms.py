from datetime import date

from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import (
    EducationLevel,
    IncomeRange,
    MaritalStatus,
    Sex,
    User,
)
from .ai_config import DEFAULT_OPENAI_MODEL

_INPUT = {"class": "form-control"}
_SELECT = {"class": "form-control"}


class RegisterConsentForm(forms.Form):
    accept_privacy = forms.BooleanField(
        required=True,
        label="ฉันได้อ่านและยอมรับนโยบายความเป็นส่วนตัว (PDPA)",
    )
    accept_terms = forms.BooleanField(
        required=True,
        label="ฉันได้อ่านและยอมรับเงื่อนไขการใช้งาน",
    )


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(
        required=True, label="ชื่อ", widget=forms.TextInput(attrs=_INPUT)
    )
    last_name = forms.CharField(
        required=True, label="นามสกุล", widget=forms.TextInput(attrs=_INPUT)
    )
    email = forms.EmailField(required=True, label="อีเมล", widget=forms.EmailInput(attrs=_INPUT))
    age = forms.IntegerField(
        required=True,
        label="อายุ (ปี)",
        min_value=1,
        max_value=120,
        widget=forms.NumberInput(attrs={**_INPUT, "placeholder": "35"}),
    )
    sex = forms.ChoiceField(
        required=True,
        label="เพศ",
        choices=[("", "— เลือก —")] + list(Sex.choices),
        widget=forms.Select(attrs=_SELECT),
    )
    address = forms.CharField(
        required=True,
        label="ที่อยู่",
        widget=forms.Textarea(attrs={**_INPUT, "rows": 3, "placeholder": "บ้านเลขที่ ถนน ตำบล อำเภอ จังหวัด รหัสไปรษณีย์"}),
    )
    marital_status = forms.ChoiceField(
        required=True,
        label="สถานะ",
        choices=[("", "— เลือก —")] + list(MaritalStatus.choices),
        widget=forms.Select(attrs=_SELECT),
    )
    income_range = forms.ChoiceField(
        required=True,
        label="รายได้",
        choices=[("", "— เลือก —")] + list(IncomeRange.choices),
        widget=forms.Select(attrs=_SELECT),
    )
    education_level = forms.ChoiceField(
        required=True,
        label="การศึกษา",
        choices=[("", "— เลือก —")] + list(EducationLevel.choices),
        widget=forms.Select(attrs=_SELECT),
    )

    class Meta:
        model = User
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "password1",
            "password2",
        )
        labels = {
            "username": "ชื่อผู้ใช้ (สำหรับเข้าสู่ระบบ)",
        }
        widgets = {
            "username": forms.TextInput(attrs=_INPUT),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].widget.attrs.update(_INPUT)
        self.fields["password2"].widget.attrs.update(_INPUT)

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.sex = self.cleaned_data["sex"]
        user.address = self.cleaned_data["address"]
        user.marital_status = self.cleaned_data["marital_status"]
        user.income_range = self.cleaned_data["income_range"]
        user.education_level = self.cleaned_data["education_level"]

        age = self.cleaned_data["age"]
        today = date.today()
        user.birth_date = date(today.year - age, today.month, min(today.day, 28))

        if commit:
            user.save()
        return user


class SystemSettingsForm(forms.Form):
    openai_api_key = forms.CharField(
        required=False,
        label="OpenAI API Key",
        widget=forms.PasswordInput(attrs={
            **_INPUT,
            "placeholder": "sk-... (เว้นว่างถ้าไม่เปลี่ยน)",
            "autocomplete": "new-password",
        }),
        help_text="ใช้สำหรับ AI ผู้ช่วยสุขภาพ และการวิเคราะห์สุขภาพ",
    )
    openai_model = forms.CharField(
        required=True,
        label="OpenAI Model",
        initial=DEFAULT_OPENAI_MODEL,
        widget=forms.TextInput(attrs={**_INPUT, "placeholder": "gpt-4o-mini"}),
    )
    clear_api_key = forms.BooleanField(
        required=False,
        label="ลบ API Key ที่บันทึกไว้",
    )

    def __init__(self, *args, **kwargs):
        from .ai_config import get_openai_model

        super().__init__(*args, **kwargs)
        if not self.is_bound:
            self.fields["openai_model"].initial = get_openai_model()
