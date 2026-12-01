from dates import parse_date, format_date


def label_range(start: str, end: str) -> str:
    a = parse_date(start)
    b = parse_date(end)
    return f"{format_date(a)}..{format_date(b)}"
