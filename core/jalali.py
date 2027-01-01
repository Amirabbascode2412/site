"""تبدیل تاریخ میلادی به شمسی بدون وابستگی خارجی. زمان با TIME_ZONE پروژه (Asia/Tehran) است."""


def to_jalali(gy, gm, gd):
    days_before = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = 355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100 + (gy2 + 399) // 400 + gd + days_before[gm - 1]
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        return jy, 1 + days // 31, 1 + days % 31
    return jy, 7 + (days - 186) // 30, 1 + (days - 186) % 30


def format_jalali(dt, with_time=True):
    """تاریخ/ساعت محلی ایران را به رشته شمسی تبدیل می‌کند."""
    if dt is None:
        return ""
    year, month, day = to_jalali(dt.year, dt.month, dt.day)
    date_part = f"{year}/{month:02d}/{day:02d}"
    if not with_time:
        return date_part
    return f"{date_part} · {dt.hour:02d}:{dt.minute:02d}"
