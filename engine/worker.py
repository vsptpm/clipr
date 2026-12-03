"""Drain ready projects. A crashed worker releases the OS-backed SQLite lock."""
import argparse
import json
import time
from contextlib import closing
from pathlib import Path
from .project import process
from .providers import file_id
from .routing import Deferred, Router, slot


def resume():
    r = Router()
    with closing(r.db), slot("queue-worker"):
        jobs = list(r.db.execute("SELECT * FROM jobs WHERE state='queued' AND due<=? ORDER BY due",(time.time(),)))
        for job in jobs:
            payload = json.loads(job["payload"])
            try:
                for fingerprint in payload.pop("fingerprints"):
                    if file_id(Path(fingerprint[0])) != fingerprint:
                        raise ValueError("Queued source or subtitles changed")
                for key in ("input","timeline","output","cache","reference","whisper_model","align_model"):
                    if payload.get(key):
                        payload[key] = Path(payload[key])
                payload["job_key"] = job["key"]
                process(argparse.Namespace(**payload))
            except Deferred:
                continue
            except (OSError, ValueError) as exc:
                state, detail = "failed",str(exc)
            else:
                state, detail = "completed",""
            with r.db:
                r.db.execute("UPDATE jobs SET state=?,detail=? WHERE key=?",(state,detail,job["key"]))
        print(f"Checked {len(jobs)} due projects")
