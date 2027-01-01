"""فهرست درگاه‌ها. درگاه تازه تا وقتی اتصالش نوشته نشده «آماده» نیست و به مشتری نشان داده نمی‌شود.

برای افزودن اسنپ‌پی یا ترب‌پی: توابع request و verify را بنویسید، ready را True کنید و
دامنه درگاه را به form-action در core/middleware.py اضافه کنید.
"""

GATEWAYS = [
    {"key": "zibal", "title": "پرداخت اینترنتی (زیبال)", "note": "با همه کارت‌های عضو شتاب", "ready": True},
    {"key": "snapppay", "title": "اسنپ‌پی", "note": "پرداخت اقساطی", "ready": False},
    {"key": "torobpay", "title": "ترب‌پی", "note": "پرداخت اقساطی", "ready": False},
]


def available():
    return [g for g in GATEWAYS if g["ready"]]
