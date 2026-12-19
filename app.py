"""Flask UI and JSON API. Run python app.py for local development."""
from functools import lru_cache
from hmac import compare_digest
import os
from pathlib import Path
from flask import Flask, request, jsonify, render_template, Response
from werkzeug.exceptions import HTTPException
import cache
import warehouse

app = Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=4*1024**2, MAX_FORM_PARTS=10)
OPTIONS = ("words", "starts", "lengths")


@lru_cache(maxsize=1)
def storage():
    account = os.getenv("FOLIO_ACCOUNT")
    if account:
        return cache.Azure(account)
    if os.getenv("WEBSITE_HOSTNAME"):
        raise RuntimeError("Cloud storage is missing")
    return cache.Local(os.getenv("FOLIO_HOME", "data"))


@app.before_request
def protect():
    if request.path == "/health":
        return
    password = os.getenv("FOLIO_PASSWORD")
    if password or os.getenv("WEBSITE_HOSTNAME") or os.getenv("FOLIO_ACCOUNT"):
        auth = request.authorization
        if not (password and auth and auth.type == "basic" and auth.username == "reader"
                and compare_digest((auth.password or "").encode(), password.encode())):
            return Response("Reader sign-in required.", 401,
                            {"WWW-Authenticate": 'Basic realm="Folio"'})
    if request.method == "POST" and request.headers.get("X-Folio") != "1":
        return jsonify(error="Missing X-Folio request header."), 403


@app.after_request
def headers(response):
    response.headers.update({"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                             "Referrer-Policy": "no-referrer",
                             "Content-Security-Policy": "default-src 'self'; object-src 'none'; "
                             "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"})
    return response


@app.errorhandler(Exception)
def failed(error):
    if isinstance(error, HTTPException):
        return jsonify(error=error.description), error.code
    app.logger.error("Request failed (%s)", type(error).__name__)
    return jsonify(error="The service is busy. Retry shortly."), 503


@app.get("/health")
def health():
    stamp = Path(__file__).with_name("build.txt")
    return jsonify(status="ok", build=stamp.read_text().strip() if stamp.exists() else "local")


@app.get("/")
def home():
    return render_template("index.html")


@app.post("/api/analyse")
def process():
    selected = list(dict.fromkeys(request.form.getlist("analysis")))
    if not selected or set(selected) - set(OPTIONS):
        return jsonify(error="Select one or more of words, starts and lengths."), 400
    uploads = request.files.getlist("file")
    if len(uploads) != 1:
        return jsonify(error="Send one text file per request."), 400
    upload = uploads[0]
    name = Path((upload.filename or "").replace("\\", "/")).name
    if not name.lower().endswith(".txt") or len(name) > 160 or not name.isprintable():
        return jsonify(error="Choose a .txt filename up to 160 characters."), 400
    raw = upload.read(3*1024**2 + 1)
    if len(raw) > 3*1024**2:
        return jsonify(error="Files must be 3 MiB or smaller."), 413
    if not raw or b"\0" in raw:
        return jsonify(error="Choose a non-empty UTF-8 text file."), 400
    try:
        return jsonify(cache.resolve(storage(), name, raw, selected))
    except UnicodeDecodeError:
        return jsonify(error="Save this file as UTF-8 and retry."), 400
    except ValueError as error:
        return jsonify(error=str(error)), 400


@app.post("/api/publish")
def publish():
    return jsonify(warehouse.publish(storage(), "Manual"))


@app.get("/api/report")
def summary():
    return jsonify(warehouse.report(storage()))


@app.get("/reports")
def reports():
    return render_template("report.html", data=warehouse.report(storage()))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5084")), threaded=True)
