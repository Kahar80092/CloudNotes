"""Package only CloudNotes application source and deployment files."""

import argparse
import tarfile
import tempfile
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    "app.py", "config.py", "extensions.py", "models.py", "requirements.txt",
    "deploy/requirements.txt", "deploy/deploy.sh", "deploy/cloudnotes.service",
    "deploy/cloudnotes.nginx", "deploy/backup.sh", "deploy/smoke.py",
    "static/css/style.css", "static/js/script.js",
]
PATTERNS = ["routes/*.py", "services/*.py", "templates/*.html", "tests/*.py"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default = Path(tempfile.gettempdir()) / f"cloudnotes-{uuid4().hex}.tar.gz"
    parser.add_argument("--output", type=Path, default=default)
    output = parser.parse_args().output.resolve()
    files = [ROOT / name for name in FILES]
    for pattern in PATTERNS:
        files.extend(sorted(ROOT.glob(pattern)))
    for file in files:
        if file.is_symlink() or not file.is_file() or not file.resolve().is_relative_to(ROOT):
            raise SystemExit(f"Unexpected package input: {file}")
    with tarfile.open(output, "x:gz") as archive:
        for file in files:
            archive.add(file, arcname=file.relative_to(ROOT).as_posix(), recursive=False)
    print(output)


if __name__ == "__main__":
    main()
