from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    user_code: str
    role: str


@dataclass(frozen=True)
class DailyReport:
    report_date: str
    processed_count: int
    empty_count: int
