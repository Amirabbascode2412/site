"""فرم‌های سایت با محدودیت طول، نوع ورودی و اعتبارسنجی فارسی."""
from django import forms

from .geo import IRAN_CITIES
from .models import Address, Comment, SupportMessage
from .utils import normalize_phone
from .validators import (
    normalize_digits, normalize_text, validate_otp_code, validate_persian_name,
    validate_persian_text, validate_phone, validate_plate, validate_postal_code,
)


def _attrs(**extra):
    return {"autocomplete": "off", **extra}


class PhoneForm(forms.Form):
    phone = forms.CharField(
        label="شماره موبایل", max_length=14, validators=[validate_phone],
        widget=forms.TextInput(attrs=_attrs(inputmode="tel", dir="ltr", placeholder="09xxxxxxxxx",
                                            autocomplete="tel", maxlength="14")),
    )

    def clean_phone(self):
        return normalize_phone(self.cleaned_data["phone"])


class OTPForm(forms.Form):
    code = forms.CharField(
        label="کد ۶ رقمی", min_length=6, max_length=6, validators=[validate_otp_code],
        widget=forms.TextInput(attrs=_attrs(inputmode="numeric", dir="ltr", maxlength="6",
                                            autocomplete="one-time-code", placeholder="------")),
    )

    def clean_code(self):
        return normalize_digits(self.cleaned_data["code"])


class RegisterForm(forms.Form):
    first_name = forms.CharField(
        label="نام", min_length=2, max_length=50, validators=[validate_persian_name],
        widget=forms.TextInput(attrs=_attrs(maxlength="50", autocomplete="given-name")),
    )
    last_name = forms.CharField(
        label="نام خانوادگی", min_length=2, max_length=50, validators=[validate_persian_name],
        widget=forms.TextInput(attrs=_attrs(maxlength="50", autocomplete="family-name")),
    )

    def clean_first_name(self):
        return normalize_text(self.cleaned_data["first_name"])

    def clean_last_name(self):
        return normalize_text(self.cleaned_data["last_name"])


class AddressForm(forms.ModelForm):
    province = forms.ChoiceField(
        label="استان", choices=[("", "انتخاب استان"), *((p, p) for p in IRAN_CITIES)],
    )
    city = forms.CharField(label="شهر", max_length=60, widget=forms.Select(choices=[("", "ابتدا استان را انتخاب کنید")]))
    street = forms.CharField(
        label="خیابان / کوچه", max_length=150, validators=[validate_persian_text],
        widget=forms.TextInput(attrs=_attrs(maxlength="150")),
    )
    plate = forms.CharField(
        label="پلاک", max_length=5, validators=[validate_plate],
        widget=forms.TextInput(attrs=_attrs(inputmode="numeric", maxlength="5")),
    )
    postal_code = forms.CharField(
        label="کد پستی ۱۰ رقمی", max_length=10, validators=[validate_postal_code],
        widget=forms.TextInput(attrs=_attrs(inputmode="numeric", dir="ltr", maxlength="10")),
    )

    class Meta:
        model = Address
        fields = ["province", "city", "street", "plate", "postal_code"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        province = self.data.get(self.add_prefix("province"), "")  # بعد از خطا، شهرها باقی بمانند
        cities = IRAN_CITIES.get(province, [])
        if cities:
            self.fields["city"].widget.choices = [("", "انتخاب شهر"), *((c, c) for c in cities)]
        self.iran_cities = IRAN_CITIES

    def clean_city(self):
        city = normalize_text(self.cleaned_data["city"])
        if city not in IRAN_CITIES.get(self.cleaned_data.get("province"), []):
            raise forms.ValidationError("شهر را از فهرست همان استان انتخاب کنید.")
        return city

    def clean_street(self):
        return normalize_text(self.cleaned_data["street"])

    def clean_plate(self):
        return normalize_digits(self.cleaned_data["plate"])

    def clean_postal_code(self):
        return normalize_digits(self.cleaned_data["postal_code"])


class CommentForm(forms.ModelForm):
    body = forms.CharField(
        label="نظر شما", min_length=3, max_length=1000,
        widget=forms.Textarea(attrs={"maxlength": "1000", "rows": 4, "placeholder": "نظر خود را بنویسید..."}),
    )

    class Meta:
        model = Comment
        fields = ["body"]


class CheckoutContactForm(forms.Form):
    email = forms.EmailField(
        label="ایمیل", max_length=254,
        widget=forms.EmailInput(attrs={"dir": "ltr", "maxlength": "254", "autocomplete": "email",
                                       "placeholder": "name@example.com"}),
    )


class SupportForm(forms.ModelForm):
    name = forms.CharField(
        label="نام", min_length=2, max_length=100, validators=[validate_persian_name],
        widget=forms.TextInput(attrs=_attrs(maxlength="100")),
    )
    phone = forms.CharField(
        label="شماره تماس", max_length=14, validators=[validate_phone],
        widget=forms.TextInput(attrs=_attrs(inputmode="tel", dir="ltr", maxlength="14", placeholder="09xxxxxxxxx")),
    )
    subject = forms.CharField(
        label="موضوع", max_length=200,
        widget=forms.TextInput(attrs=_attrs(maxlength="200")),
    )
    body = forms.CharField(
        label="پیام", min_length=5, max_length=2000,
        widget=forms.Textarea(attrs={"maxlength": "2000", "rows": 5}),
    )

    class Meta:
        model = SupportMessage
        fields = ["name", "phone", "subject", "body"]

    def clean_name(self):
        return normalize_text(self.cleaned_data["name"])

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if phone is None:
            raise forms.ValidationError("شماره موبایل معتبر نیست.")
        return phone
