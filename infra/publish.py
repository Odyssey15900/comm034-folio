"""Package only the runtime allowlist. The Azure CLI builds Linux wheels remotely."""
import os
import hashlib
import json
import shutil
import subprocess
import tempfile
import time
import urllib.request
import urllib.error
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
files = ["analysis.py", "app.py", "cache.py", "warehouse.py", "function_app.py",
         "requirements.txt", "host.json", "summary.sql", "schema.sql", "ranking.sql"]
for folder in ("static", "templates"):
    files.extend(p.relative_to(root).as_posix() for p in (root / folder).glob("*")
                 if p.suffix in {".js", ".css", ".svg", ".html"})


def pack(target):
    digest = hashlib.sha256()
    with ZipFile(target, "w", ZIP_DEFLATED) as bundle:
        for name in sorted(files):
            data = (root / name).read_bytes()
            digest.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
            bundle.writestr(name, data)
        bundle.writestr("build.txt", digest.hexdigest())
    return digest.hexdigest()


def verify(host, build):
    for _ in range(36):
        try:
            with urllib.request.urlopen("https://" + host + "/health", timeout=12) as response:
                data = json.load(response)
            if data.get("status") == "ok" and data.get("build") == build:
                print("Confirmed deployed application build", build)
                return
        except (OSError, ValueError, urllib.error.URLError):
            pass
        time.sleep(5)
    raise SystemExit("No matching live package was found.")


if __name__ == "__main__":
    cli = shutil.which("az")
    sub = os.environ["TARGET_SUB"]
    current = subprocess.check_output([cli, "account", "show", "--query", "id", "-o", "tsv"],
                                      text=True).strip()
    if sub.lower() != current.lower():
        raise SystemExit("Select the intended student subscription in the isolated profile.")
    with tempfile.TemporaryDirectory() as folder:
        zip_path = str(Path(folder) / "source.zip")
        build = pack(zip_path)
        result = subprocess.run([cli, "functionapp", "deployment", "source", "config-zip",
                        "--subscription", sub, "-g", os.environ["TARGET_RG"],
                        "-n", os.environ["TARGET_APP"], "--src", zip_path,
                        "--build-remote", "true", "--timeout", "600",
                        "--only-show-errors", "-o", "none"], capture_output=True, text=True)
        if result.returncode:
            if "Failed to fetch host key to check for function app status" not in result.stderr:
                raise SystemExit("Deployment failed. Check the Azure deployment log.")
            print("Host key check unavailable. Checking the served build directly.")
        verify(os.environ["TARGET_HOST"], build)
