"""Local deployment settings shared by the server and the operator CLI."""
import os
from pathlib import Path


def load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def load_settings():
    default_file = Path(__file__).resolve().parents[1] / ".env"
    load_dotenv(Path(os.environ.get("GEO_ENV_FILE") or default_file))


def project_root():
    default_dir = Path.home() / ".local/share/geo/projects"
    return Path(os.environ.get("GEO_PROJECTS") or default_dir).expanduser().resolve()
