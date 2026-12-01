from datetime import date

from dates import parse_date, parse_time, format_date
from jobs import days_until
from reports import label_range


def test_parse():
    assert parse_date("2026-08-14") == date(2026, 8, 14)


def test_parse_time_untouched():
    assert parse_time("09:30") == (9, 30)


def test_format():
    assert format_date(date(2026, 1, 2)) == "2026-01-02"


def test_jobs():
    assert days_until("2026-08-01", "2026-08-11") == 10


def test_reports():
    assert label_range("2026-01-01", "2026-01-02") == "2026-01-01..2026-01-02"


def test_another_parse():
    assert parse_date("1999-12-31") == date(1999, 12, 31)
