"""Package only the runtime allowlist. The Azure CLI builds Linux wheels remotely."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
files = ["analysis.py", "app.py", "cache.py", "warehouse.py", "function_app.py",
         "requirements.txt", "host.json", "summary.sql", "schema.sql", "ranking.sql"]
for folder in ("static", "templates"):
    files.extend(p.relative_to(root).as_posix() for p in (root / folder).glob("*")
                 if p.suffix in {".js", ".css", ".svg", ".html"})


def pack(target):
    with ZipFile(target, "w", ZIP_DEFLATED) as bundle:
        for name in sorted(files):
            bundle.write(root / name, name)


if __name__ == "__main__":
    cli = shutil.which("az")
    sub = os.environ["TARGET_SUB"]
    current = subprocess.check_output([cli, "account", "show", "--query", "id", "-o", "tsv"],
                                      text=True).strip()
    if sub.lower() != current.lower():
        raise SystemExit("Select the intended student subscription in the isolated profile.")
    with tempfile.TemporaryDirectory() as folder:
        zip_path = str(Path(folder) / "source.zip")
        pack(zip_path)
        subprocess.run([cli, "functionapp", "deployment", "source", "config-zip",
                        "--subscription", sub, "-g", os.environ["TARGET_RG"],
                        "-n", os.environ["TARGET_APP"], "--src", zip_path,
                        "--build-remote", "true", "--timeout", "600",
                        "--only-show-errors", "-o", "none"], check=True)
