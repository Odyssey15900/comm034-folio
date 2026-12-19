"""One result per byte sequence. Claims expire if a worker dies."""
import json
import os
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from analysis import analyse


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Local:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        with closing(self.db()) as db:
            db.execute("CREATE TABLE IF NOT EXISTS cache "
                       "(id TEXT PRIMARY KEY, owner TEXT, until REAL, data TEXT)")

    def db(self):
        return sqlite3.connect(self.root / "cache.db", isolation_level=None, timeout=10)

    def claim(self, key, owner):
        with closing(self.db()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT data,until FROM cache WHERE id=?", (key,)).fetchone()
            if row and row[0]:
                return json.loads(row[0])
            if row and row[1] > time.time():
                return False
            db.execute("INSERT OR REPLACE INTO cache VALUES (?,?,?,NULL)",
                       (key, owner, time.time()+180))
            db.commit()
            return True

    def finish(self, key, owner, data):
        with closing(self.db()) as db:
            if data is None:
                db.execute("DELETE FROM cache WHERE id=? AND owner=?", (key, owner))
            elif not db.execute("UPDATE cache SET data=? WHERE id=? AND owner=?",
                                (json.dumps(data), key, owner)).rowcount:
                raise RuntimeError("Lease expired")

    def records(self):
        with closing(self.db()) as db:
            return [json.loads(r[0]) for r in db.execute("SELECT data FROM cache WHERE data IS NOT NULL")]


class Azure:
    def __init__(self, account):
        from azure.identity import ManagedIdentityCredential
        from azure.data.tables import TableClient
        from azure.storage.blob import BlobClient
        identity = ManagedIdentityCredential(client_id=os.environ["FOLIO_CLIENT"])
        self.table = TableClient(f"https://{account}.table.core.windows.net",
                                 "Results", credential=identity)
        self.blob = BlobClient(f"https://{account}.blob.core.windows.net",
                               "warehouse", "folio.duckdb", credential=identity)

    def claim(self, key, owner):
        from azure.core import MatchConditions
        from azure.core.exceptions import (ResourceExistsError, ResourceNotFoundError,
                                           ResourceModifiedError, HttpResponseError)
        part = key[:2]
        item = dict(PartitionKey=part, RowKey=key, Owner=owner, Ready=False,
                    Expires=time.time()+180)
        try:
            row = self.table.get_entity(part, key)
        except ResourceNotFoundError:
            try:
                self.table.create_entity(item)
                return True
            except ResourceExistsError:
                return False
        if row["Ready"]:
            return json.loads(row["Payload"])
        if row["Expires"] > time.time():
            return False
        try:
            self.table.update_entity(item, etag=row.metadata["etag"],
                                     match_condition=MatchConditions.IfNotModified)
        except (ResourceModifiedError, ResourceNotFoundError):
            return False
        except HttpResponseError as error:
            if error.status_code != 412:
                raise
            return False
        return True

    def finish(self, key, owner, data):
        from azure.core import MatchConditions
        row = self.table.get_entity(key[:2], key)
        if row["Owner"] != owner:
            raise RuntimeError("Lease expired")
        guard = dict(etag=row.metadata["etag"], match_condition=MatchConditions.IfNotModified)
        if data is None:
            self.table.delete_entity(key[:2], key, **guard)
        else:
            row.update(Ready=True, Payload=json.dumps(data, ensure_ascii=False))
            self.table.update_entity(row, **guard)

    def records(self):
        return [json.loads(r["Payload"]) for r in
                self.table.query_entities("Ready eq true", select=["Payload"])]


def resolve(store, filename, raw, selected):
    start = time.perf_counter()
    key, owner = sha256(raw).hexdigest(), uuid4().hex
    while (row := store.claim(key, owner)) is False:
        if time.perf_counter() - start > 45:
            raise TimeoutError("Another worker is still analysing these bytes.")
        time.sleep(0.15)
    hit = row is not True
    if not hit:
        try:
            stats = analyse(raw)
            row = dict(sha256=key, original=filename, created=utc(), size=len(raw), **stats)
            if len(json.dumps(row, ensure_ascii=False).encode("utf-16-le")) > 63000:
                raise ValueError("The ranked words are too long to cache.")
        except Exception:
            store.finish(key, owner, None)
            raise
        store.finish(key, owner, row)
    fields = ("sha256", "original", "created", "size", "sentences", "tokens", *selected)
    return dict(filename=filename, cached=hit,
                ms=round((time.perf_counter()-start)*1000, 2),
                **{k: row[k] for k in fields})
