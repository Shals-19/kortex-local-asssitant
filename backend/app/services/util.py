import json
import uuid
from typing import Any


def new_id() -> str:
    return str(uuid.uuid4())


def dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=True)


def loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


def rough_tokens(text: str) -> int:
    return max(1, len(text.split()))
