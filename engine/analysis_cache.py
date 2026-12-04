"""Compatibility records for provider results, separate from Studio edits."""
import json

from .routing import digest


def identity(video, revision, duration, model, prompt_version, mode, inputs, schema, output_tokens, validation):
    return dict(
        version=1, layer="planning" if mode=="evidence" else "evidence", model=model, mode=mode,
        source=digest([video,revision,float(duration)]), promptVersion=prompt_version,
        prompt=digest(inputs[0]), sourceInput=digest(inputs[1:]),
        schema=digest([schema,output_tokens]), validation=digest(validation),
    )


def read(db, video, metadata):
    key = digest(metadata)
    row = db.execute("SELECT value FROM results WHERE key=?",(key,)).fetchone()
    if row:
        value = decode(row[0])
        if value.get("cacheIdentity")==metadata and reusable(value):
            return key,value,{"status":"hit","reason":"compatible-request","layer":metadata["layer"]}
    known = [decode(row[0]) for row in db.execute(
        "SELECT value FROM results WHERE CASE WHEN json_valid(value) THEN json_extract(value,'$.videoId') END=?",(video,)
    )]
    comparable = [value["cacheIdentity"] for value in known if isinstance(value.get("cacheIdentity"),dict)
                  and value["cacheIdentity"].get("layer")==metadata["layer"] and reusable(value)]
    differences = min(([field for field,value in metadata.items() if other.get(field)!=value]
                       for other in comparable),key=lambda fields:(len(fields),fields),default=[])
    reason = ("incompatible-or-incomplete-entry" if row else "request-changed" if differences else
              "legacy-request-unverified" if any("cacheIdentity" not in value for value in known) else "no-result")
    return key,None,dict(status="miss",reason=reason,layer=metadata["layer"],changed=differences)


def decode(raw):
    try:
        value = json.loads(raw)
    except ValueError:
        return {}
    return value if isinstance(value,dict) else {}


def reusable(value):
    if value.get("status","ok")!="ok":
        return False
    selected = value.get("director",{}).get("selectedOutput") if isinstance(value.get("director"),dict) else None
    if selected in ("highlight","story"):
        return bool(value.get("stories" if selected=="story" else "clips"))
    return bool(value.get("clips") or value.get("stories"))


def save(db, key, value, pending=None):
    if not reusable(value):
        return
    if pending is not None:
        pending.append([key,value])
    else:
        publish(db,[[key,value]])


def publish(db, entries):
    with db:
        db.executemany("INSERT INTO results VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                       ((key,json.dumps(value)) for key,value in entries))
