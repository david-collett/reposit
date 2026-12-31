"""Filtering for daily energy totals."""
from dataclasses import asdict, dataclass
from datetime import datetime

# Home Assistant treats a drop of more than 10% in a TOTAL_INCREASING sensor
# as a meter reset.
RESET_RATIO = 0.9


@dataclass
class DailyTotal:
    """A daily total that only goes down when a new day starts."""

    value: float | None = None
    # Local date (ISO format) for which the daily reset has been dealt with
    day: str | None = None

    def update(self, reading: float, now: datetime) -> None:
        """Apply a new reading from the API."""
        today = now.date().isoformat()

        if self.value is None:
            # In the first hour this could still be yesterday's total
            self.value, self.day = reading, today if now.hour >= 1 else None
            return

        if self.day != today:
            if reading < self.value * RESET_RATIO:
                self.value, self.day = reading, today
                return
            # There may be no visible drop, e.g. if yesterday's total was zero.
            # The API can still return yesterday's total just after midnight,
            # so wait an hour before deciding the new day has started.
            if now.hour >= 1:
                self.day = today

        self.value = max(self.value, reading)

    def as_dict(self) -> dict:
        """Return the data to store across restarts."""
        return asdict(self)
