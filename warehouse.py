"""Incremental rows, atomically published as one DuckDB snapshot."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
import os
import duckdb
from cache import utc

HERE = Path(__file__).parent
writer = Lock()


def sql(name):
    return (HERE / (name + ".sql")).read_text(encoding="utf8")


@contextmanager
def snapshot(store, write=False):
    # A single local process is sufficient in development. Blob ETags guard
    # concurrent writers across Azure workers without exposing partial files.
    with TemporaryDirectory() as temp:
        path = Path(temp) / "report.duckdb"
        version = None
        if hasattr(store, "blob"):
            from azure.core.exceptions import ResourceNotFoundError
            try:
                download = store.blob.download_blob()
                version = download.properties.etag
                path.write_bytes(download.readall())
            except ResourceNotFoundError:
                pass
        else:
            local = store.root / "report.duckdb"
            if local.exists():
                path.write_bytes(local.read_bytes())
        with duckdb.connect(str(path), config={"threads": 1, "enable_external_access": False}) as db:
            db.execute(sql("schema"))
            yield db
        if write:
            if hasattr(store, "blob"):
                from azure.core import MatchConditions
                args = dict(etag=version, match_condition=MatchConditions.IfNotModified,
                            overwrite=True) if version else dict(overwrite=False)
                store.blob.upload_blob(path.read_bytes(), **args)
            else:
                staging = local.with_suffix(".tmp")
                staging.write_bytes(path.read_bytes())
                os.replace(staging, local)


def publish(store, trigger):
    with writer, snapshot(store, True) as db:
        known = {row[0] for row in db.execute("SELECT sha FROM files").fetchall()}
        added = 0
        for row in store.records():
            key = row["sha256"]
            if key in known:
                continue
            stats = row["lengths"]
            db.execute("INSERT INTO files VALUES (?,?,?,?,?,?,?,?,?)",
                       [key, row["original"], row["created"], row["size"], row["tokens"],
                        row["sentences"], stats["mean"], stats["median"], stats["sd"]])
            ranks = [(key, kind, i, term, n) for kind in ("words", "starts")
                     for i, (term, n) in enumerate(row[kind], 1)]
            if ranks:
                db.executemany("INSERT INTO ranks VALUES (?,?,?,?,?)", ranks)
            added += 1
            known.add(key)
        result = dict(published=utc(), trigger=trigger, added=added, total=len(known))
        db.execute("INSERT INTO runs VALUES (?,?,?,?)", list(result.values()))
    return result


def report(store):
    with snapshot(store) as db:
        q = db.execute(sql("summary"))
        result = dict(zip([a[0] for a in q.description], q.fetchone()))
        for kind in ("words", "starts"):
            result["top_" + kind] = db.execute(sql("ranking"), [kind]).fetchall()
        result["runs"] = db.execute(
            "SELECT * FROM runs ORDER BY published DESC, rowid DESC LIMIT 12").fetchall()
        result["books"] = db.execute(
            "SELECT filename,words,sentences,round(average,2) FROM files "
            "ORDER BY words DESC,filename LIMIT 50").fetchall()
    return result
