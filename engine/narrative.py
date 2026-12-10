"""Narrative assembly (EDT-012, offline prototype): build a short story out of a complete editorial moment.

Finding a moment and fitting it to a short are two jobs. The highlights stage finds a moment: a row range of whatever
length the thought takes. This module takes one moment and the part each sentence plays in it, and keeps the sentences
the story cannot do without, in their spoken order, as the segments of an ordinary version 3 Story timeline. It never
moves a sentence, never cuts inside one, and gives up with a reason when the story does not fit.

Roles say what a sentence does: `hook` opens the story, `context` is what the listener needs first, `insight` is the
point, `payoff` is where it lands; `redundant` restates something kept and `aside` leaves the thread. Roles come from
outside this module. Two sources exist: a written annotation (a person's reading, which verifies the mechanics and is
no evidence that Clipr can find the roles itself), and `guess_roles`, a mechanical guess with no model, measured
against the annotation rather than trusted. No model is asked anything here.

    python -m engine.narrative ANNOTATIONS.json [--transcript TRANSCRIPT.json] [--budget 60 90] [--output FILE]
"""
import argparse
import json
import re
from pathlib import Path

from . import highlights, timeline

VERSION = "narrative-v0"
ROLES = ("hook", "context", "insight", "payoff", "redundant", "aside")
STORY_ROLES = ("hook", "context", "insight", "payoff")
MAX_SEGMENTS = 8                 # the Story timeline's own limit
MIN_SEGMENT_SECONDS = 2.0        # a shorter cut is a flash, not a sentence
JOIN_GAP_SECONDS = 2.5           # kept sentences this close with nothing dropped between them are one cut
# A sentence opening with one of these leans on the sentence before it.
LEANS_BACK = re.compile(r"^(and|but|so|because|which|that|those|these|this|then|therefore|however|or|nor|yet|also|again)\b", re.I)
# A sentence opening with one of these limits or reverses the sentence before it: dropping it changes the claim.
QUALIFIES = re.compile(r"^(but|however|although|though|except|unless|unfortunately|having said that|that said|not that|at least)\b", re.I)


def index_of(row_id):
    match = highlights.ROW_ID.match(row_id or "")
    if not match:
        raise ValueError(f"Not a row identifier: {row_id!r}")
    return int(match.group(1))


PUNCTUATED_SHARE = 0.2


def punctuated(row_list):
    """Whether the transcript marks sentence ends at all. Sherpa's Malayalam output has no punctuation (EDT-017): there,
    every row (one speech-gated segment, bounded by a pause) is the smallest unit that can be kept or cut."""
    if not row_list:
        return True
    ends = sum(1 for row in row_list if row["text"].split() and highlights.ends_sentence(row["text"].split()[-1]))
    return ends >= PUNCTUATED_SHARE*len(row_list)


# Rows that touch (the recogniser cut its window, not a pause) and whose speech runs on across the cut with less than
# this between the last token point of one and the first of the next. On the owner's Malayalam vlog every natural
# row break had at least 0.53 s between token points, and every touching row was a 12 s window cut (sprint 19).
TOUCHING_SECONDS = 0.05
CONTINUOUS_SPEECH_SECONDS = 0.7


def speech_runs_on(row_list, index):
    """Whether speech carries on from row `index` into the next row without a pause: a window cut, not a sentence end."""
    if index+1 >= len(row_list):
        return False
    row, following = row_list[index], row_list[index+1]
    if following["start"]-row["end"] >= TOUCHING_SECONDS or "speechEnd" not in row or "speechStart" not in following:
        return False
    return following["speechStart"]-row["speechEnd"] < CONTINUOUS_SPEECH_SECONDS


def ends_unit(row_list, index, marked=None):
    """Whether row `index` closes a sentence, or closes its row when the transcript has no punctuation."""
    if marked is None:
        marked = punctuated(row_list)
    words = row_list[index]["text"].split()
    return not marked or not words or highlights.ends_sentence(words[-1])


def whole_sentences(row_list, start, end):
    """Widen a row range until it starts and ends on sentence boundaries. Rows are cut at 20 s, so one can end mid-sentence."""
    marked = punctuated(row_list)
    while start > 0 and not ends_unit(row_list, start-1, marked):
        start -= 1
    while end+1 < len(row_list) and not ends_unit(row_list, end, marked):
        end += 1
    return start, end


def units(row_list, start, end):
    """The sentences of a row range, each a list of row indexes: rows that only together make a sentence stay together."""
    found, current, marked = [], [], punctuated(row_list)
    for index in range(start, end+1):
        current.append(index)
        if ends_unit(row_list, index, marked):
            found.append(current)
            current = []
    if current:
        found.append(current)
    return found


def verified_assignment(raw, visible):
    """Accept saved roles only for exactly the grounded rows, in their original order."""
    ids = [row["id"] for row in visible]
    found = raw.get("rows")
    if not ids or not isinstance(found, list) or any(not isinstance(row,dict) for row in found) or [row.get("id") for row in found] != ids:
        raise ValueError("Roles must list each row once in source order")
    if type(raw.get("complete")) is not bool:
        raise ValueError("Missing completeness decision")
    roles, needs, essential_rows = {}, {}, []
    for row in found:
        key, role, essential, prior = (row.get(k) for k in ("id","role","essential","needs"))
        if role not in ROLES or type(essential) is not bool or not isinstance(prior,list) or any(
                dependency not in ids or dependency >= key for dependency in prior):
            raise ValueError("Invalid role or prerequisite")
        roles[key], needs[key] = role, prior
        if essential:
            essential_rows.append(key)
    for unit in units(visible,0,len(visible)-1):
        if len({roles[ids[index]] for index in unit}) != 1:
            raise ValueError("Rows within one sentence received different roles")
    if not raw["complete"] or not set(STORY_ROLES) <= {roles[key] for key in essential_rows}:
        return None
    return dict(startRow=ids[0],endRow=ids[-1],roles=roles,core=essential_rows,needs=needs)


def seconds(row_list, unit):
    return row_list[unit[-1]]["end"]-row_list[unit[0]]["start"]


def cuts(row_list, kept):
    """Source cuts for kept sentences, in order: neighbours with nothing dropped between them become one cut."""
    groups = []
    for unit in kept:
        last = groups[-1] if groups else None
        if last and unit[0] == last[-1]+1 and row_list[unit[0]]["start"]-row_list[last[-1]]["end"] <= JOIN_GAP_SECONDS:
            last.extend(unit)
        else:
            groups.append(list(unit))
    made = []
    for group in groups:
        begin, finish = highlights.edges(row_list, group[0], group[-1])
        made.append(dict(startRow=row_list[group[0]]["id"], endRow=row_list[group[-1]]["id"], startSeconds=round(begin, 3), endSeconds=round(finish, 3)))
    return made


def length(row_list, kept):
    return sum(cut["endSeconds"]-cut["startSeconds"] for cut in cuts(row_list, kept))


def assemble(row_list, moment, budget, source_id="local"):
    """One moment and its roles to a story that fits `budget` seconds, or a refusal that says why.

    `moment`: {startRow, endRow, roles: {row: role}, core: [rows that must stay], needs: {row: [rows it leans on]}}.
    Returns {fits, reason, seconds, cuts, kept, omitted, checks, clip}. `clip` is a version 3 Story clip when it fits.
    """
    start, end = index_of(moment["startRow"]), index_of(moment["endRow"])
    if not 0 <= start <= end < len(row_list):
        raise ValueError("The moment lies outside the transcript")
    whole = whole_sentences(row_list, start, end)
    checks = []
    if whole != (start, end):
        checks.append(dict(check="whole sentences", result="widened", detail=f"{row_list[start]['id']}–{row_list[end]['id']} cut a sentence; "
                           f"read as {row_list[whole[0]]['id']}–{row_list[whole[1]]['id']}"))
        start, end = whole
    roles = {index_of(row): role for row, role in moment.get("roles", {}).items()}
    if any(role not in ROLES for role in roles.values()):
        raise ValueError("Unknown role")
    core = {index_of(row) for row in moment.get("core", [])}
    needs = {index_of(row): [index_of(item) for item in items] for row, items in moment.get("needs", {}).items()}
    sentences = units(row_list, start, end)
    of_row = {index: number for number, unit in enumerate(sentences) for index in unit}
    outside = sorted(index for index in [*roles, *core, *needs, *(item for items in needs.values() for item in items)] if index not in of_row)
    if outside:
        raise ValueError("Rows outside the moment: "+", ".join(row_list[index]["id"] if index < len(row_list) else str(index) for index in outside))

    def role(number):
        given = [roles[index] for index in sentences[number] if index in roles]
        return next((name for name in STORY_ROLES if name in given), given[0] if given else "aside")

    def leans(number):
        return sorted({of_row[item] for index in sentences[number] for item in needs.get(index, [])})

    def result(fits, reason, kept=()):
        chosen = [sentences[number] for number in sorted(kept)]
        made = cuts(row_list, chosen) if chosen else []
        total = round(sum(cut["endSeconds"]-cut["startSeconds"] for cut in made), 3)
        out = dict(version=VERSION, fits=fits, reason=reason, budgetSeconds=budget, seconds=total, momentSeconds=round(row_list[end]["end"]-row_list[start]["start"], 3),
                   startRow=row_list[start]["id"], endRow=row_list[end]["id"], cuts=made,
                   kept=[dict(rows=[row_list[index]["id"] for index in sentences[number]], role=role(number)) for number in sorted(kept)],
                   omitted=[dict(rows=[row_list[index]["id"] for index in unit], role=role(number), seconds=round(seconds(row_list, unit), 3))
                            for number, unit in enumerate(sentences) if number not in kept],
                   checks=checks)
        if fits:
            out["clip"] = dict(title=moment.get("title", "Story"), segments=[dict(id=f"s{number+1}", sourceVideoId=source_id, startSeconds=cut["startSeconds"],
                                                                                 endSeconds=cut["endSeconds"]) for number, cut in enumerate(made)])
        return out

    must = {of_row[index] for index in core}
    frontier = list(must)
    while frontier:                                   # what a kept sentence leans on is kept too
        for other in leans(frontier.pop()):
            if other not in must:
                must.add(other)
                frontier.append(other)
    have = {role(number) for number in must}
    required = tuple(moment.get("required") or ("hook", "insight", "payoff"))   # a policy may drop the spoken point (EDT-016)
    missing = [name for name in required if name not in have]
    checks.append(dict(check="complete", result="failed" if missing else "passed", detail="no "+", ".join(missing)+" among the sentences that must stay" if missing else
                       ", ".join(required[:-1])+" and "+required[-1]+" are among the sentences that must stay"))
    if missing:
        return result(False, "incomplete: the moment has no "+" or ".join(missing))
    needed = length(row_list, [sentences[number] for number in sorted(must)])
    if needed > budget:
        checks.append(dict(check="budget", result="failed", detail=f"the sentences that must stay take {needed:.1f} s"))
        return result(False, f"does not fit: the story needs {needed:.1f} s; keep it as a longer story or a continuous highlight", must)
    kept = set(must)
    order = {"payoff": 0, "insight": 1, "context": 2, "hook": 3}
    for number in sorted((n for n in range(len(sentences)) if n not in kept and role(n) in order), key=lambda n: (order[role(n)], n)):
        extra = {number}
        frontier = [number]
        while frontier:
            for other in leans(frontier.pop()):
                if other not in kept and other not in extra:
                    extra.add(other)
                    frontier.append(other)
        if length(row_list, [sentences[n] for n in sorted(kept | extra)]) <= budget:
            kept |= extra
    # A cut too short to be heard as a sentence takes its neighbour's omitted sentence back, or fails the story.
    made = cuts(row_list, [sentences[number] for number in sorted(kept)])
    short = [cut for cut in made if cut["endSeconds"]-cut["startSeconds"] < MIN_SEGMENT_SECONDS]
    checks.append(dict(check="cut length", result="failed" if short else "passed", detail=", ".join(cut["startRow"] for cut in short) or f"every cut is at least {MIN_SEGMENT_SECONDS:g} s"))
    checks.append(dict(check="cut count", result="failed" if len(made) > MAX_SEGMENTS else "passed", detail=f"{len(made)} cuts, limit {MAX_SEGMENTS}"))
    dangling, dropped = [], []
    for number in sorted(kept):
        text = row_list[sentences[number][0]]["text"]
        if number and number-1 not in kept and LEANS_BACK.match(text) and not (number in must and moment.get("standsAlone") and row_list[sentences[number][0]]["id"] in moment["standsAlone"]):
            dangling.append(row_list[sentences[number][0]]["id"])
        if number+1 < len(sentences) and number+1 not in kept and QUALIFIES.match(row_list[sentences[number+1][0]]["text"]) and role(number+1) in STORY_ROLES:
            dropped.append(row_list[sentences[number+1][0]]["id"])
    checks.append(dict(check="leans on a dropped sentence", result="review" if dangling else "passed", detail=", ".join(dangling) or "no kept sentence opens by pointing at a dropped one"))
    checks.append(dict(check="dropped qualifier", result="failed" if dropped else "passed", detail=", ".join(dropped) or "no dropped sentence limits a kept one"))
    checks.append(dict(check="chronology", result="passed", detail="sentences stay in spoken order"))
    if short:
        return result(False, "a cut would be shorter than a sentence can be heard", kept)
    if len(made) > MAX_SEGMENTS:
        return result(False, f"needs {len(made)} cuts; a story holds {MAX_SEGMENTS}", kept)
    if dropped:
        return result(False, "misleading: a sentence that limits a kept one would be dropped ("+", ".join(dropped)+")", kept)
    out = result(True, "fits", kept)
    timeline.story_mapping(dict(out["clip"], output={}), row_list[-1]["end"]+1.0, source_id)
    return out


def guess_roles(row_list, moment, alike=0.45, brief=2.5):
    """Roles without a reader or a model: the first sentence opens, the last lands, a sentence that says an earlier one again
    is redundant, a very short one is an aside, and the rest is context before the midpoint and insight after it.

    This is a baseline to measure, not an editor. It knows nothing about meaning.
    """
    start, end = whole_sentences(row_list, index_of(moment["startRow"]), index_of(moment["endRow"]))
    sentences = units(row_list, start, end)
    weight = highlights.weigher(row_list)
    vectors = [highlights.vector(" ".join(row_list[index]["text"] for index in unit), weight) for unit in sentences]
    same = lambda a, b: sum(value*b.get(word, 0.0) for word, value in a.items())
    roles, core = {}, []
    for number, unit in enumerate(sentences):
        if number == 0:
            name = "hook"
        elif number == len(sentences)-1:
            name = "payoff"
        elif seconds(row_list, unit) < brief:
            name = "aside"
        elif any(same(vectors[number], vectors[earlier]) >= alike for earlier in range(number)):
            name = "redundant"
        else:
            name = "context" if number < len(sentences)/2 else "insight"
        for index in unit:
            roles[row_list[index]["id"]] = name
        if name in ("hook", "payoff"):
            core.extend(row_list[index]["id"] for index in unit)
    # The longest sentence past the midpoint stands in for the point: a story with no insight is refused.
    late = [unit for number, unit in enumerate(sentences) if roles[row_list[unit[0]]["id"]] == "insight"]
    if late:
        core.extend(row_list[index]["id"] for index in max(late, key=lambda unit: seconds(row_list, unit)))
    return dict(moment, startRow=row_list[start]["id"], endRow=row_list[end]["id"], roles=roles, core=core, needs={})


def covered(row_list, moment, start, end):
    """Which of a moment's must-stay sentences a continuous clip of rows `start` to `end` holds, by role."""
    inside = lambda row: start <= index_of(row) <= end
    core = moment.get("core", [])
    held = [row for row in core if inside(row)]
    roles = moment.get("roles", {})
    return dict(coreRows=len(core), held=len(held), roles=sorted({roles[row] for row in held if row in roles}),
                missingRoles=sorted({roles[row] for row in core if row in roles and not inside(row)}-{roles[row] for row in held if row in roles}))


def agreement(annotated, guessed):
    """How far a guess's must-stay rows match an annotation's: rows in both, over each side's own count."""
    a, b = set(annotated.get("core", [])), set(guessed.get("core", []))
    both = len(a & b)
    return dict(annotatedCore=len(a), guessedCore=len(b), shared=both, recall=round(both/len(a), 2) if a else None, precision=round(both/len(b), 2) if b else None)


def study(row_list, annotations, budgets=(60, 90), candidates=()):
    """Every annotated moment assembled at each budget from the annotation and from the mechanical guess, with the constrained candidates that fall inside it."""
    report = dict(version=VERSION, annotationSource=annotations.get("annotatedBy", "unstated"), note=annotations.get("note", ""), budgets=list(budgets), moments=[])
    for moment in annotations["moments"]:
        guess = guess_roles(row_list, moment)
        start, end = whole_sentences(row_list, index_of(moment["startRow"]), index_of(moment["endRow"]))
        entry = dict(title=moment.get("title"), startRow=moment["startRow"], endRow=moment["endRow"], momentSeconds=round(row_list[end]["end"]-row_list[start]["start"], 1),
                     annotated={}, guessed={}, guessAgreement=agreement(moment, guess), constrainedCandidates=[])
        for budget in budgets:
            for name, source in (("annotated", moment), ("guessed", guess)):
                made = assemble(row_list, source, budget)
                entry[name][str(budget)] = dict(fits=made["fits"], reason=made["reason"], seconds=round(made["seconds"], 1), cuts=[(cut["startRow"], cut["endRow"]) for cut in made["cuts"]],
                                                reviewChecks=[check for check in made["checks"] if check["result"] in ("review", "failed")])
        for candidate in candidates:
            match = highlights.CANDIDATE_ID.match(candidate)
            first, last = int(match.group(1)), int(match.group(1))+int(match.group(2))
            if first <= end and last >= start:
                entry["constrainedCandidates"].append(dict(candidate=candidate, seconds=round(row_list[last]["end"]-row_list[first]["start"], 1), **covered(row_list, moment, first, last)))
        report["moments"].append(entry)
    total = len(report["moments"])
    recalls = [entry["guessAgreement"]["recall"] for entry in report["moments"] if entry["guessAgreement"]["recall"] is not None]
    report["summary"] = dict(moments=total,
                             fits={name: {str(budget): sum(entry[name][str(budget)]["fits"] for entry in report["moments"]) for budget in budgets} for name in ("annotated", "guessed")},
                             guessMeanRecallOfAnnotatedCore=round(sum(recalls)/len(recalls), 2) if recalls else None,
                             constrainedCandidatesCompared=sum(len(entry["constrainedCandidates"]) for entry in report["moments"]),
                             constrainedCandidatesHoldingEveryRole=sum(not item["missingRoles"] for entry in report["moments"] for item in entry["constrainedCandidates"]))
    return report


def saved_rows(document):
    """Rows kept inside an examples file as [start, end, text], so the examples run without the recording's transcript."""
    return [dict(id=f"r{index:05d}", index=index, start=start, end=end, text=text, measured=True) for index, (start, end, text) in enumerate(document["rows"])]


def main():
    parser = argparse.ArgumentParser(description="Assemble annotated moments into stories, offline. No model is called.")
    parser.add_argument("annotations", type=Path)
    parser.add_argument("--transcript", type=Path, help="transcript to take rows from; without it the annotations file's own rows are used")
    parser.add_argument("--budget", type=float, nargs="+", default=[60])
    parser.add_argument("--candidates", nargs="*", default=[], help="constrained candidate identifiers to compare, such as r00128+4")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    document = json.loads(args.annotations.read_text(encoding="utf-8"))
    row_list = highlights.rows(json.loads(args.transcript.read_text(encoding="utf-8"))) if args.transcript else saved_rows(document)
    report = study(row_list, document, args.budget, args.candidates or document.get("constrainedCandidates", []))
    text = json.dumps(report, indent=1, ensure_ascii=False)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
