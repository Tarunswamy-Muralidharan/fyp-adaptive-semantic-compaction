from datetime import date, datetime


def parse_iso_date(text: str) -> date:
    """Renamed from parse_date. Accepts YYYY-MM-DD only."""
    return datetime.strptime(text.strip(), "%Y-%m-%d").date()


def parse_time(text: str) -> tuple[int, int]:
    h, m = text.split(":")
    return int(h), int(m)


def format_date(d: date) -> str:
    return d.strftime("%Y-%m-%d")
