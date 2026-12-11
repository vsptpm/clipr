"""Structural diagnostics for a candidate clip (EDT-033). Report-only: they never gate, rank or change a clip.

Inspired by Reel Runbook's checks (MIT, ideas only) and kept language-independent where possible:
- delayed opening speech, unless the opening picture is itself active (a cut or motion in the first seconds);
- excessive trailing silence after the last word (heard as quiet, so a kept reaction is not silence);
- a long stretch without any change cue (a question, surprise, number, reaction, heard reaction, a clear change of
  loudness or a beat of silence). The threshold is deliberately long (20 s): natural storytelling is not penalised and
  no hook every few seconds is demanded;
- an unresolved opening promise, flagged only with evidence: a "why" question with no "because" after it inside the
  clip, or an announcement ("I'll tell you", "പറയാം") made within the clip's last seconds.
Thresholds are hypotheses (EDT-004), not validated against engagement.
"""
from __future__ import annotations

import re
import subprocess

from . import editorial_refine as er
from . import local_discovery as ld

DELAY = 1.5            # seconds before the first word that make an opening "late"
TRAILING = 2.0         # quiet seconds after the last word that count as a dead tail
FLAT = 20.0            # a stretch this long without a change cue is reported
LOUDNESS_STEP = 1.0    # a change of this many speech spreads between 1 s and the 3 s before it is a change cue
# Single words only: the two-word "എന്ത് കൊണ്ട്" is matched as a pair (WHY_PAIRS), since "കൊണ്ട്" alone means "with".
WHY = er._keys("എന്തുകൊണ്ട് എന്തുകൊണ്ടാണ് എന്തിനാ എന്തിന് why".split())
WHY_PAIRS = (("എന്ത്", "കൊണ്ട്"), ("എന്ത്", "കൊണ്ടാണ്"))
BECAUSE = er._keys("കാരണം കാരണമാണ് ബികോസ് ബകോസ് ബിക്കോസ് ബെക്കോസ് because അതുകൊണ്ട് അതോണ്ട്".split())
ANNOUNCE = er._keys("പറയാം പറഞ്ഞുതരാം കാണിക്കാം കാണിച്ചുതരാം തരാം explain".split())
ANNOUNCE_PHRASES = ("tell you", "show you", "let me show", "i'll show", "i will show", "i'll tell")


def visual_activity(source, start, seconds, ffmpeg="ffmpeg"):
    """Scene-change scores for the first `seconds` from `start` (160 px wide, list arguments, read-only). None on failure."""
    command = [ffmpeg, "-nostdin", "-v", "error", "-ss", f"{max(0.0, start):.3f}", "-t", f"{max(0.2, seconds):.3f}",
               "-i", str(source), "-an", "-vf", "scale=160:-2,select='gte(scene,0)',metadata=print:file=-", "-f", "null", "-"]
    try:
        out = subprocess.run(command, capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    scores = [float(x) for x in re.findall(r"lavfi\.scene_score=([0-9.]+)", out)]
    if not scores:
        return None
    return dict(frames=len(scores), maxScene=round(max(scores), 3), meanScene=round(sum(scores)/len(scores), 4))


def asks_why(words):
    keys = [er.key(w) for w in words]
    pairs = {(er.key(a), er.key(b)) for a, b in WHY_PAIRS}
    return any(k in WHY for k in keys) or any(pair in pairs for pair in zip(keys, keys[1:]))


def _inside(items, begin, end):
    return [p for p in items if p["end"] > begin+0.05 and p["start"] < end-0.05 and p["words"]]


def diagnose(items, cuts, audio=None, visual=None):
    """Diagnostics for a clip given as source cuts [[start, end], ...]. `visual(start, seconds)` may return scene scores.

    Returns {checks: [...], flags: [...]}: each check has a status (`flag`, `ok`, `unverified`), its value and evidence."""
    checks = []
    begin, finish = cuts[0][0], cuts[-1][1]
    spoken = [p for a, b in cuts for p in _inside(items, a, b)]
    if not spoken:
        return dict(checks=[dict(name="no-speech", status="unverified", value=None, evidence=[])], flags=[])

    # 1. Delayed opening speech.
    gap = max(0.0, spoken[0]["speechStart"]-begin)
    # Heard as quiet where audio is read (as for the tail), so untranscribed sound before the first word is not dead air.
    share = er.quiet_share(audio, begin, begin+gap) if audio is not None and gap >= ld.FRAME else None
    delay = round(gap*share if share is not None else gap, 2)
    entry = dict(name="delayed-opening-speech", value=delay, gapSeconds=round(gap, 2),
                 evidence=[dict(phrase=spoken[0]["id"], atSeconds=spoken[0]["speechStart"])])
    if delay < DELAY:
        entry["status"] = "ok"
    else:
        seen = visual(begin, min(gap, 4.0)) if visual else None
        entry["visual"] = seen
        if seen and (seen["maxScene"] >= 0.3 or seen["meanScene"] >= 0.02):
            entry["status"], entry["note"] = "ok", "the opening picture changes before the first word"
        else:
            entry["status"] = "flag" if seen else "unverified"
            entry["note"] = "first word after %.1f s (%.1f s quiet)%s" % (gap, delay, "" if seen else "; the picture was not checked")
    checks.append(entry)

    # 2. Trailing silence.
    last = spoken[-1]
    sound_end = last["speechEnd"]+(ld.TOKEN_TAIL if last["timing"] == "token" else 0.0)
    tail = max(0.0, finish-sound_end)
    share = er.quiet_share(audio, sound_end, finish) if audio is not None and tail >= ld.FRAME else None
    quiet = round(tail*share, 2) if share is not None else None
    entry = dict(name="trailing-silence", value=quiet if quiet is not None else round(tail, 2), tailSeconds=round(tail, 2),
                 evidence=[dict(phrase=last["id"], atSeconds=round(sound_end, 3))])
    if quiet is not None:
        entry["status"] = "flag" if quiet >= TRAILING else "ok"
    else:
        entry["status"] = "unverified" if tail >= TRAILING else "ok"
    checks.append(entry)

    # 3. Long stretch without a change cue.
    events = []
    for p in spoken:
        if (asks_why(p["words"]) or any(w in ld.QUESTIONS for w in p["words"]) or "?" in p["text"]
                or any(w in ld.SURPRISE for w in p["words"]) or ld.numeric(p["text"])
                or any(er.key(w) in er.REACTIONS for w in p["words"])):
            events.append((p["start"], "spoken cue", p["id"]))
        if p["pauseBefore"] >= 1.0 and p["start"] > begin+0.5:
            events.append((p["start"], "beat after a pause", p["id"]))
    if audio is not None:
        events += [(e["start"], "heard "+e["label"].lower(), None) for e in audio.reaction(begin, finish)]
        t = begin+3.0
        while t < finish-1.0:
            now, before = audio.level(t, t+1.0), audio.level(t-3.0, t)
            if now is not None and before is not None and abs(now-before) >= LOUDNESS_STEP:
                events.append((t, "loudness change", None))
                t += 2.0
            t += 0.5
    times = sorted({round(e[0], 2) for e in events if begin <= e[0] <= finish})
    marks = [begin]+times+[finish]
    gaps = [(b-a, a, b) for a, b in zip(marks, marks[1:])]
    longest = max(gaps) if gaps else (0.0, begin, finish)
    checks.append(dict(name="flat-stretch", value=round(longest[0], 1), fromSeconds=round(longest[1], 2), toSeconds=round(longest[2], 2),
                       cues=len(times), status="flag" if longest[0] > FLAT else "ok",
                       note="longest stretch without a change cue; natural storytelling may run long"))

    # 4. Unresolved opening promise (evidence only).
    opening = [p for p in spoken if p["start"] < begin+8.0]
    entry = dict(name="opening-promise", status="ok", value=None, evidence=[])
    for p in opening:
        keys = [er.key(w) for w in p["words"]]
        text = p["text"].lower()
        if asks_why(p["words"]):
            later = [q for q in spoken if q["start"] >= p["start"] and any(er.key(w) in BECAUSE for w in q["words"])]
            entry.update(value="why-question", evidence=[dict(phrase=p["id"], atSeconds=p["start"], text=p["text"][:80])])
            if later:
                entry["status"], entry["resolvedAt"] = "ok", later[0]["start"]
            else:
                entry["status"], entry["note"] = "flag", "asks why; no 'because' follows inside the clip"
            break
        if any(k in ANNOUNCE for k in keys) or any(phrase in text for phrase in ANNOUNCE_PHRASES):
            remaining = finish-p["end"]
            entry.update(value="announcement", evidence=[dict(phrase=p["id"], atSeconds=p["start"], text=p["text"][:80])],
                         secondsAfter=round(remaining, 1))
            if remaining < 8.0:
                entry["status"], entry["note"] = "flag", "announces something the clip ends before reaching"
            else:
                entry["status"], entry["note"] = "unverified", "announced; whether it is delivered cannot be read from the transcript"
            break
    checks.append(entry)

    names = {"delayed-opening-speech": "first word comes late", "trailing-silence": "silence at the end",
             "flat-stretch": "long stretch without a change", "opening-promise": "opening promise not kept in the clip"}
    flags = [names[c["name"]] for c in checks if c["status"] == "flag" and c["name"] in names]
    return dict(checks=checks, flags=flags, note="report-only structural diagnostics (EDT-033); thresholds are hypotheses")
