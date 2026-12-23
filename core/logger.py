import json
import logging
import sys
from datetime import datetime, timezone

def setup_logger():
    root = logging.getLogger()
    if root.handlers:
        root.handlers.clear()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    root.addHandler(handler)
    root.setLevel(logging.INFO)

def log_event(event_type: str, client_id: str, level: str = "INFO", **kwargs):
    payload = {
        "severity": level.upper(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "client_id": client_id,
        **kwargs,
    }
    log_fn = getattr(logging, level.lower(), logging.info)
    log_fn(json.dumps(payload, ensure_ascii=False))