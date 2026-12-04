"""Replay the redacted observation payload from a local analysis JSON report."""
import argparse
import hashlib
import json
from pathlib import Path

from .observation_contract import record, validate_rows

VERSION = 1
MAX_REPORT_BYTES = 8_000_000


def capture(text, config, source, duration, revision, bounds, clock=False):
    envelope = dict(version=VERSION,source=source,duration=duration,
                    revisionDigest=hashlib.sha256(revision.encode()).hexdigest() if revision else None,bounds=bounds,
                    fingerprints={key:config.get(key) for key in (
                        "promptDigest","schemaDigest","videoInputDigest","modelIdentifiers")})
    if clock:
        envelope["clockFields"] = True
    if not isinstance(text,str):
        envelope["parse"] = {"status":"missing-output-text"}
        return None,envelope
    raw = text.encode("utf-8",errors="surrogatepass")
    envelope.update(responseBytes=len(raw),responseDigest=hashlib.sha256(raw).hexdigest())
    try:
        parsed = json.loads(text)
    except (ValueError,RecursionError) as exc:
        envelope["parse"] = {"status":"invalid-json"}
        if isinstance(exc,json.JSONDecodeError):
            envelope["parse"].update(line=exc.lineno,column=exc.colno,offset=exc.pos)
        return None,envelope
    if not isinstance(parsed,dict):
        envelope["parse"] = {"status":"expected-object","receivedType":type(parsed).__name__}
        return None,envelope
    envelope["parse"] = {"status":"ok","fieldPresent":"timedObservations" in parsed}
    envelope["payload"] = record(parsed.get("timedObservations"))
    return parsed,envelope


def replay(envelope):
    if envelope.get("version")!=VERSION:
        raise ValueError("Unsupported observation replay format")
    result = dict(parse=envelope["parse"],fingerprints=envelope["fingerprints"])
    if result["parse"]["status"]!="ok":
        return result
    if not result["parse"]["fieldPresent"]:
        return dict(result,kept=0,counts={"missing-observation-list":1},issues=[],normalisations=[])
    payload = envelope["payload"]
    # Re-parse the safely preserved, pre-normalisation JSON structure.
    rows = json.loads(json.dumps(payload["rows"]))
    kept,diagnostics = validate_rows(rows,envelope["source"],envelope["duration"],provider=True,
        bounds=envelope["bounds"],revision=envelope["revisionDigest"],row_count=payload["rowCount"],replay=True,clock=bool(envelope.get("clockFields")))
    return dict(result,kept=len(kept),**diagnostics)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report",type=Path)
    args = parser.parse_args()
    if args.report.stat().st_size>MAX_REPORT_BYTES:
        parser.error("Replay input exceeds 8 MB")
    document = json.loads(args.report.read_text(encoding="utf-8-sig"))
    records = [attempt["observationReplay"] for attempt in document.get("attempts",[]) if "observationReplay" in attempt]
    if not records and "version" in document and "parse" in document:
        records = [document]
    if not records:
        parser.error("This report contains no replay payload. Historical counters alone cannot be replayed.")
    print(json.dumps([replay(entry) for entry in records],indent=2))


if __name__=="__main__":
    main()
