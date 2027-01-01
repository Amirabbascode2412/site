#!/usr/bin/env python
"""نقطه ورود مدیریت پروژه (migrate، runserver و دستورات سفارشی)."""
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "jahizsara.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
