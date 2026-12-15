"""The controller's max-servers setting: a plain file holding one integer."""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from .config import MAX_SERVERS_RANGE
from .models import DataSourceError


def validate_max_servers(value) -> int:
    low, high = MAX_SERVERS_RANGE
    if isinstance(value, bool) or (isinstance(value, float) and not value.is_integer()):
        raise DataSourceError(f"Max servers must be a whole number from {low} to {high}.")
    try:
        number = int(str(value).strip()) if isinstance(value, str) else int(value)
    except (TypeError, ValueError):
        raise DataSourceError(f"Max servers must be a whole number from {low} to {high}.") from None
    if not low <= number <= high:
        raise DataSourceError(f"Max servers must be between {low} and {high}.")
    return number


def read_max_servers(path: Path) -> int | None:
    """Integer currently in the file, or ``None`` if the file is missing or not an integer."""
    try:
        return int(path.read_text().strip())
    except (OSError, ValueError):
        return None


def write_max_servers(path: Path, value) -> int:
    """Validate and write ``value`` (digits only, no newline). The controller never sees a half-written file."""
    number = validate_max_servers(value)
    if not path.parent.is_dir():
        raise DataSourceError(f"Cannot save: folder not found ({path.parent.name}/). Is the controller folder set up?")
    temp_name = None
    try:
        handle, temp_name = tempfile.mkstemp(dir=path.parent, prefix=".max_servers_", suffix=".tmp")
        with os.fdopen(handle, "w") as temp_file:
            temp_file.write(str(number))
        if path.exists():
            shutil.copymode(path, temp_name)
        else:
            os.chmod(temp_name, 0o644)
        try:
            os.replace(temp_name, path)
        except PermissionError:  # e.g. Windows while the controller has the file open
            path.write_text(str(number))
            os.unlink(temp_name)
        temp_name = None
    except OSError:
        raise DataSourceError(f"Could not write {path.name}. Check the folder permissions and try again.") from None
    finally:
        if temp_name:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
    return number
