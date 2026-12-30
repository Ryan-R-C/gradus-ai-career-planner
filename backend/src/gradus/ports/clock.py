"""Port for the current date: the domain and the use cases never read the system clock.

CLAUDE.md, "Conventions": a pure domain, without the system clock; whoever needs today's date
receives a `Clock`. Task 07.25 uses it for the lookup date of a resource (RN-607, step 4) and the
age of a cached search (RN-607, step 6).
"""

from datetime import date
from typing import Protocol


class Clock(Protocol):
    """Today's date, as the application sees it."""

    def today(self) -> date:
        """The current date (a `date`, never a `datetime`)."""
        ...
