"""Strict temporal observations and bounded, redacted contracts for offline replay."""
import hashlib
import json
import math
import re
from collections import Counter

from .clock_timestamps import FIELDS as CLOCK_FIELDS, SAFE as SAFE_CLOCK, clock_diagnosis, clock_reading, cross_check
from .routing import digest

KINDS = ("hook","introduction","action","demonstration","state-change","transition","discovery",
         "reveal","completion","result","conclusion","reaction","speech","audio-event")
MODALITIES = {"picture":"visual","speech":"speech","sound":"audioEvent"}
TIMING = ("approximate","uncertain")
ORIGINS = ("model","local-media-review","reviewed-transcript")
ENUMS = {"kind":KINDS,"modality":tuple(MODALITIES),"timing":TIMING,"origin":ORIGINS}
DIAGNOSTIC_ENUMS = {
    "kind":("setup","payoff","outcome","ending"),
    "modality":("audio","visual","video","dialogue","text"),
    "timing":("exact","estimated","approx","low","medium","high","unknown","precise","unverified"),
}
TIME_FIELDS = ("startSeconds","endSeconds")
REQUIRED = (*TIME_FIELDS,"kind","modality","description","timing")
METADATA = ("id","videoId","sourceVersion","origin")
KNOWN_NAMES = (*REQUIRED,*METADATA,*CLOCK_FIELDS.values(),"timedObservations","start","end","start_ms","end_ms","event","type","time","confidence",
               "startMs","endMs","startTime","endTime","timestamp","timestampSeconds","uncertainty","text","notes")
DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)",re.ASCII)
MAX_ROWS = 96
MAX_KEYS = 24
MAX_DIAGNOSTICS = 192


def _hash(value):
    return hashlib.sha256(value.encode("utf-8",errors="surrogatepass")).hexdigest()[:20]


def safe_value(value, field):
    """Preserve types and allowlisted structure while redacting user and model text."""
    if isinstance(value,str):
        trimmed = value.strip()
        if field=="description" and len(trimmed)>1024:
            return {"descriptionLength":len(trimmed),"hash":_hash(trimmed)}
        safe_enum = field in ENUMS and trimmed.casefold() in (*ENUMS[field],*DIAGNOSTIC_ENUMS.get(field,()))
        if (field in TIME_FIELDS and len(trimmed)<=32 and DECIMAL.fullmatch(trimmed)
                or field in CLOCK_FIELDS.values() and SAFE_CLOCK.fullmatch(value)
                or safe_enum and len(value)<=32):
            return value if len(value)<=40 else trimmed
        if not trimmed:
            return " " if value else ""
        token = "<redacted-"+_hash(trimmed)+">"
        return (" " if value[:1].isspace() else "")+token+(" " if value[-1:].isspace() else "")
    if type(value) is float and not math.isfinite(value):
        return {"nonFiniteNumber":str(value)}
    if type(value) is int and value.bit_length()>256:
        return 10**78 if value>0 else -(10**78)
    if isinstance(value,dict):
        return {}
    if isinstance(value,list):
        return []
    return value


def safe_name(field):
    return field if field in KNOWN_NAMES else "<field-"+_hash(field)+">"


def record(rows):
    if not isinstance(rows,list):
        return {"rows":safe_value(rows,""),"rowCount":0}
    safe = []
    for row in rows[:MAX_ROWS]:
        if not isinstance(row,dict):
            safe.append(safe_value(row,""))
            continue
        keys = sorted(row,key=lambda name:name not in (*REQUIRED,*METADATA))
        values = {safe_name(k):safe_value(row[k],k) for k in keys[:MAX_KEYS]}
        if len(keys)>MAX_KEYS:
            values["<additional-fields>"] = len(keys)-MAX_KEYS
        safe.append(values)
    return {"rows":safe,"rowCount":len(rows)}


def validate_rows(rows, video, duration, *, provider=False, bounds=(), revision=None, row_count=None, replay=False,
                  clock=False):
    """Validate rows. With clock set, a row whose clock strings dispute its numbers is rejected, never repaired."""
    kept = {}
    issues = []
    normalisations = []
    clock_digits = []
    counts = Counter()
    rejected_rows = 0

    def note(index, code, field, value):
        counts[code] += 1
        if len(issues)<MAX_DIAGNOSTICS:
            name = field if replay else safe_name(field)
            issues.append(dict(id=f"{index}:{code}:{name}",row=index,reason=code,field=name,
                               received=value if replay else safe_value(value,field)))

    if not isinstance(rows,list):
        note(0,"incorrect-container-type","timedObservations",rows)
        return [],dict(counts=dict(counts),rejectedRows=0,issues=issues,normalisations=[])

    windows = bounds or ((0,duration),)
    allowed = set(REQUIRED if provider else (*REQUIRED,*METADATA))
    if clock:
        allowed.update(CLOCK_FIELDS.values())
    for index,row in enumerate(rows[:MAX_ROWS],1):
        before = counts.total()
        if not isinstance(row,dict):
            note(index,"incorrect-row-type","timedObservations",row)
            rejected_rows += 1
            continue
        keys = sorted(row,key=lambda name:name not in (*REQUIRED,*METADATA))
        for key in keys[:MAX_KEYS+int(replay)]:
            if key not in allowed:
                if replay and key=="<additional-fields>":
                    note(index,"field-limit","timedObservations",MAX_KEYS+row[key])
                else:
                    note(index,"unexpected-field",key,row[key])
        if len(row)>MAX_KEYS and not replay:
            note(index,"field-limit","timedObservations",len(row))
        details = {}
        for field in REQUIRED:
            if field not in row:
                note(index,"missing-field",field,None)
                continue
            value = row[field]
            if field in TIME_FIELDS:
                if replay and isinstance(value,dict) and "nonFiniteNumber" in value:
                    note(index,"non-finite-timestamp",field,value)
                    continue
                if isinstance(value,str) and len(value.strip())<=32 and DECIMAL.fullmatch(value.strip()):
                    normalised = float(value.strip())
                elif type(value) in (int,float):
                    if type(value) is float and not math.isfinite(value):
                        note(index,"non-finite-timestamp",field,value)
                        continue
                    normalised = value
                else:
                    note(index,"invalid-timestamp" if isinstance(value,str) else "incorrect-field-type",field,value)
                    continue
            else:
                if replay and field=="description" and isinstance(value,dict) and "descriptionLength" in value:
                    note(index,"description-limit",field,value)
                    continue
                if not isinstance(value,str):
                    note(index,"incorrect-field-type",field,value)
                    continue
                normalised = value.strip()
                if field in ENUMS:
                    normalised = normalised.casefold()
                    if normalised not in ENUMS[field]:
                        note(index,"unsupported-uncertainty" if field=="timing" else "unknown-"+field,field,value)
                        continue
                elif not normalised:
                    note(index,"empty-description",field,value)
                    continue
                elif len(normalised)>1024:
                    note(index,"description-limit",field,value)
                    continue
            if normalised!=value and len(normalisations)<MAX_DIAGNOSTICS:
                normalisations.append(dict(row=index,field=field,original=value if replay else safe_value(value,field),
                                           normalised=normalised if field!="description" else safe_value(normalised,field)))
            details[field] = normalised
        if clock:
            for number,name in CLOCK_FIELDS.items():
                if name not in row:
                    note(index,"missing-field",name,None)
                elif number in details:
                    status = cross_check(details[number],row[name])
                    if status!="agree":
                        note(index,"clock-"+status if not status.startswith(("clock","invalid")) else status,name,row[name])
        origin = "model" if provider else row.get("origin")
        if not provider:
            if row.get("videoId")!=video:
                note(index,"source-mismatch","videoId",row.get("videoId"))
            if row.get("sourceVersion")!=revision:
                note(index,"revision-mismatch","sourceVersion",row.get("sourceVersion"))
            if origin not in ORIGINS:
                note(index,"unknown-origin","origin",origin)
        if all(field in details for field in TIME_FIELDS):
            start,end = (details[field] for field in TIME_FIELDS)
            if start>=end:
                note(index,"invalid-interval","endSeconds",end)
            elif not 0<=start<end<=duration:
                for field in TIME_FIELDS:
                    if not 0<=details[field]<=duration:
                        note(index,"outside-source",field,details[field])
            elif not any(a<=start<end<=b for a,b in windows):
                note(index,"outside-segment","startSeconds",start)
                note(index,"outside-segment","endSeconds",end)
        if counts.total()!=before:
            rejected_rows += 1
            continue
        identifier = digest([video,revision,float(start),float(end),origin,details["kind"],details["modality"],
                             details["timing"],details["description"]])[:20]
        if identifier in kept:
            note(index,"duplicate","timedObservations",identifier)
            rejected_rows += 1
            continue
        kept[identifier] = dict(details,id=identifier,videoId=video,sourceVersion=revision,origin=origin)
        # EVD-019: a label on an accepted time whose digits also read as a clock time inside the source (103 as
        # 1:03). Nothing is changed or rejected by it, and the kept rows above are already final.
        for field in TIME_FIELDS:
            if len(clock_digits)<MAX_DIAGNOSTICS and clock_diagnosis(details[field],duration)=="ambiguous-clock-digits":
                entry = dict(row=index,field=field,label="ambiguous-clock-digits",seconds=details[field],
                             clockSeconds=clock_reading(details[field]))
                if clock:
                    entry["clockFieldAgrees"] = True
                clock_digits.append(entry)
    excess = max(0,(len(rows) if row_count is None else row_count)-MAX_ROWS)
    if excess:
        counts["observation-limit"] = excess
        if len(issues)<MAX_DIAGNOSTICS:
            issues.append(dict(id="limit:timedObservations",row=None,reason="observation-limit",
                               field="timedObservations",received=excess))
    return list(kept.values()),dict(counts=dict(counts),rejectedRows=rejected_rows+excess,
                                    issues=issues,normalisations=normalisations,clockDigits=clock_digits)
