from dates import parse_date


def days_until(today: str, deadline: str) -> int:
    return (parse_date(deadline) - parse_date(today)).days
