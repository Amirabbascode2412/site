class UnicodeSlugConverter:
    """اسلاگ فارسی (مبدل slug جنگو فقط حروف انگلیسی را می‌پذیرد)."""
    regex = r"[-\w\u200c]+"

    def to_python(self, value):
        return value

    def to_url(self, value):
        return value
