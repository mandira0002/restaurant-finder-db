"""Turn raw request input (form fields or query string) into checked values.

Every value from a user is a string that might be missing, empty, not a
number, or out of range. Checking it here, in one place, means the query code
can trust its inputs, and the user gets a clear message instead of a crash.
"""

from dataclasses import dataclass
from typing import Mapping

MAX_LIMIT = 50


class ValidationError(ValueError):
    def __init__(self, errors: dict[str, str]):
        super().__init__("; ".join(f"{k}: {v}" for k, v in errors.items()))
        self.errors = errors


@dataclass(frozen=True)
class SearchParams:
    people: int = 1
    min_budget: int = 0
    max_budget: int | None = None   # None = no upper limit
    cuisine: str | None = None      # None = any cuisine
    locality: str | None = None     # None = anywhere
    limit: int = 10

    @property
    def min_per_person(self) -> float:
        return self.min_budget / self.people

    @property
    def max_per_person(self) -> float | None:
        return None if self.max_budget is None else self.max_budget / self.people


def _int(raw: Mapping[str, str], key: str, errors: dict, *, default, low, high=None):
    value = (raw.get(key) or "").strip()
    if value == "":
        return default
    try:
        number = int(value)
    except ValueError:
        errors[key] = "must be a whole number"
        return default
    if number < low or (high is not None and number > high):
        errors[key] = f"must be between {low} and {high}" if high is not None else f"must be at least {low}"
        return default
    return number


def _choice(raw: Mapping[str, str], key: str) -> str | None:
    value = (raw.get(key) or "").strip()
    # The old form used "none" for "no choice", so accept that too.
    return None if value.lower() in ("", "none", "any") else value


def parse_search(raw: Mapping[str, str]) -> SearchParams:
    """Accepts both the HTML form's names (min_Price, max_Price) and the API's."""
    errors: dict[str, str] = {}
    people = _int(raw, "people", errors, default=1, low=1, high=50)
    min_budget = _int(raw, "min_budget", errors, default=None, low=0)
    if min_budget is None:
        min_budget = _int(raw, "min_Price", errors, default=0, low=0)
    max_budget = _int(raw, "max_budget", errors, default=None, low=0)
    if max_budget is None:
        max_budget = _int(raw, "max_Price", errors, default=None, low=0)
    limit = _int(raw, "limit", errors, default=10, low=1, high=MAX_LIMIT)

    if max_budget is not None and min_budget > max_budget:
        errors["max_budget"] = "must be greater than or equal to min_budget"
    if errors:
        raise ValidationError(errors)

    return SearchParams(
        people=people,
        min_budget=min_budget,
        max_budget=max_budget,
        cuisine=_choice(raw, "cuisine"),
        locality=_choice(raw, "locality"),
        limit=limit,
    )


def parse_limit(raw: Mapping[str, str], default: int = 10) -> int:
    errors: dict[str, str] = {}
    limit = _int(raw, "limit", errors, default=default, low=1, high=MAX_LIMIT)
    if errors:
        raise ValidationError(errors)
    return limit
