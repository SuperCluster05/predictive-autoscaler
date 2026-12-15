from pathlib import Path

from config.loader import settings

LIMIT_FILE = Path(__file__).parent.parent / "config" / "max_servers.txt"
HARD_CAP = settings["cost"]["max_servers_allowed"]


def current_limit():
    try:
        value = int(LIMIT_FILE.read_text())
    except (OSError, ValueError):
        return HARD_CAP
    return min(max(value, 1), HARD_CAP)


def apply_ceiling(wanted, max_allowed):
    if wanted > max_allowed:
        return max_allowed, True
    return wanted, False
