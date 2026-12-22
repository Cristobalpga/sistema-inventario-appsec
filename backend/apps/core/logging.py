import json
import logging
from datetime import UTC, datetime

from .request_id import current_request_id


class JsonFormatter(logging.Formatter):
    """Una línea JSON por evento; los saltos de línea quedan escapados."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": current_request_id.get(),
            "message": record.getMessage(),
        }
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)
