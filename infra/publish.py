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
            bundle.write(root / name, name)
        with tempfile.TemporaryDirectory() as tmp:
            stamp = Path(tmp) / "build.txt"
            stamp.write_text(digest.hexdigest(), encoding="ascii")
            bundle.write(stamp, "build.txt")
    return digest.hexdigest()


def verify(host, build, attempts=36):
    for _ in range(attempts):
        try:
            with urllib.request.urlopen("https://" + host + "/health", timeout=12) as response:
                data = json.load(response)
            if data.get("status") == "ok" and data.get("build") == build:
                print("Confirmed deployed application build", build)
                return True
        except (OSError, ValueError, urllib.error.URLError):
            pass
        time.sleep(5)
    return False



def configure_host(cli, sub):
    # Some Flex provider versions emit a host connection with an empty
    # AccountKey. An exact setting masks the identity-based setting group.
    target = ["--subscription", sub, "-g", os.environ["TARGET_RG"],
              "-n", os.environ["TARGET_APP"]]
    cmd = [cli, "functionapp", "config", "appsettings"]
    settings = json.loads(subprocess.check_output(
        cmd + ["list", *target, "-o", "json"], text=True))
    values = {s["name"]: s["value"] for s in settings}
    empty = []
    for name in ("AzureWebJobsStorage", "DEPLOYMENT_STORAGE_CONNECTION_STRING"):
        if name not in values:
            continue
        parts = dict(s.split("=", 1) for s in values[name].split(";") if "=" in s)
        if not (parts.get("AccountKey") == "" and parts.get("AccountName")
                == values["AzureWebJobsStorage__accountName"] == values["FOLIO_ACCOUNT"]
                and values.get("FOLIO_CLIENT") and "AzureWebJobsStorage__clientId" not in values):
            raise SystemExit("Unexpected storage setting. Check the managed identities.")
        empty.append(name)
    if not empty:
        return
    subprocess.run(cmd + ["delete", *target, "--setting-names", *empty,
                          "-o", "none", "--only-show-errors"], check=True)
    print("Removed the empty host connection so the managed identity can be used.")
    time.sleep(15)

if __name__ == "__main__":
    cli = shutil.which("az")
    sub = os.environ["TARGET_SUB"]
    current = subprocess.check_output([cli, "account", "show", "--query", "id", "-o", "tsv"],
                                      text=True).strip()
    if sub.lower() != current.lower():
        raise SystemExit("Select the intended student subscription in the isolated profile.")
    configure_host(cli, sub)
    with tempfile.TemporaryDirectory() as folder:
        zip_path = str(Path(folder) / "source.zip")
        build = pack(zip_path)
        if verify(os.environ["TARGET_HOST"], build, attempts=3):
            raise SystemExit(0)
        result = subprocess.run([cli, "functionapp", "deployment", "source", "config-zip",
                        "--subscription", sub, "-g", os.environ["TARGET_RG"],
                        "-n", os.environ["TARGET_APP"], "--src", zip_path,
                        "--build-remote", "true", "--timeout", "600",
                        "--only-show-errors", "-o", "none"], capture_output=True, text=True)
        if result.returncode:
            if "Failed to fetch host key to check for function app status" not in result.stderr:
                raise SystemExit("Deployment failed. Check the Azure deployment log.")
            print("Host key check unavailable. Checking the served build directly.")
        if not verify(os.environ["TARGET_HOST"], build):
            raise SystemExit("No matching live package was found.")
