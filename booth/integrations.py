"""Future opt-in consumers. No dispatch, network or secondary display is enabled."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol


@dataclass(frozen=True)
class AuthorizedPhoto:
    event_id: int
    session_id: str
    processed: Path
    purpose: Literal["slideshow", "retrieval", "delivery"]
    authorization_id: str
    subject_id: str | None = None


class PhotoDestination(Protocol):
    def deliver(self, photo: AuthorizedPhoto) -> None: ...
