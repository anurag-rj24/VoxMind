from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class CommandRecord:
    id: int | None
    command_text: str
    intent: str
    response_text: str
    source: str
    status: str
    latency_ms: int
    action_url: str = ""
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class MediaBookmark:
    id: int | None
    alias: str
    title: str
    url: str
    category: str
    play_count: int = 0
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class NoteTask:
    id: int | None
    title: str
    details: str
    priority: str
    status: str
    due_date: str = ""
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AuditEntry:
    id: int | None
    actor: str
    action: str
    resource: str
    description: str
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
