"""A blind review page for the clip candidates of the experimental editorial pipeline (`engine.moments`).

    python -m engine.moments_review --result benchmark.json --transcript talk.transcript.json [--media talk.mp4] --output storage/DIR

`--result` is a moments result, or a saved benchmark whose `arms[--arm]["result"]` is one. Every candidate in its
`recommendations`, `heldBack`, `review` and `rejected` lists is put in a fixed random order (`--shuffle SEED`) and
numbered. Writes into DIR, which must be outside Git (inside the repository only under the ignored `storage/`):

- `review.html`: a self-contained page. Per clip a player (with `--media`), the duration, the spoken text with
  "[cut]" between the cuts of a story, two sentences of original context either side, and rating controls. It shows
  no title, region, rank, roles, checker properties or decision and does not say which system made a clip. Answers
  stay in the browser. "Submit ratings" downloads `ratings.json` and only then reveals the checker's decision and the
  system under each clip.
- `rating-sheet.json`: the blank sheet. `key.json`: for the developer, what each clip number is.
- `clip-NN.m4a` with `--media`: each candidate as the reviewer should hear it, a story's cuts joined in order.

The reveal is an honour-system blind: the key sits in the page as base64 and is decoded only after submission. That
is enough for a single owner rating their own system; it is not protection against someone who reads the source.
"""
import argparse
import base64
import hashlib
import html
import json
import random
import subprocess
from pathlib import Path

from . import highlights
from .review_page import clock

REPOSITORY = Path(__file__).resolve().parents[1]
LISTS = (("recommendations", "recommended"), ("heldBack", "held back"), ("review", "review"), ("rejected", "rejected"))
QUESTIONS = (("worthPosting", "Worth posting (1 = no, 5 = certainly)", ("1", "2", "3", "4", "5")),
             ("understoodAlone", "Understandable without the source", ("yes", "no")),
             ("finishedThought", "Ends on a finished thought", ("yes", "no")))


def check_output(output):
    """Refuse a folder inside the repository unless it is under the git-ignored `storage/`."""
    target = Path(output).resolve()
    if target.is_relative_to(REPOSITORY) and not target.is_relative_to(REPOSITORY/"storage"):
        raise ValueError(f"{output} is inside the repository: write the review under storage/ or outside Git")
    return target


def moments_result(document, arm="after-local-model"):
    if "arms" in document:
        if arm not in document["arms"] or "result" not in document["arms"][arm]:
            raise ValueError(f"the benchmark has no result for arm {arm!r}")
        return document["arms"][arm]["result"], arm
    return document, None


def decision(list_name, label, item):
    if list_name == "recommendations":
        return f"recommended (rank {item['rank']})" if item.get("rank") is not None else "recommended"
    reason = item.get("heldBack") or item.get("reason") or "; ".join(map(str, item.get("concerns") or []))
    return f"{label}: {reason}" if reason else label


def gather(result, arm, row_list, seed):
    origin = result.get("origin") or {}
    system = " · ".join(str(part) for part in (arm, origin.get("kind"), origin.get("model")) if part) or "unknown"
    clips = []
    for list_name, label in LISTS:
        for item in result.get(list_name) or []:
            pieces = item.get("cuts") or [dict(startSeconds=item["startSeconds"], endSeconds=item["endSeconds"])]
            at = {row["id"]: row["index"] for row in row_list}
            spans = [(at[p["startRow"]], at[p["endRow"]]) for p in item["cuts"]] if item.get("cuts") else [(min(item["rows"]), max(item["rows"]))]
            groups = [[row_list[i]["text"] for i in item["rows"] if low <= i <= high] for low, high in spans]
            first, last = min(item["rows"]), max(item["rows"])
            clips.append(dict(
                key=f"{item['region']}@{item['startSeconds']:.3f}", pieces=[(p["startSeconds"], p["endSeconds"]) for p in pieces],
                startSeconds=item["startSeconds"], endSeconds=item["endSeconds"],
                durationSeconds=item.get("durationSeconds") or sum(end - start for start, end in [(p["startSeconds"], p["endSeconds"]) for p in pieces]),
                groups=[" ".join(group) for group in groups], before=[row["text"] for row in row_list[max(0, first-2):first]],
                after=[row["text"] for row in row_list[last+1:last+3]], list=list_name, decision=decision(list_name, label, item),
                concerns=item.get("concerns") or [], status=item.get("status"), kind=item.get("kind"), title=item.get("title"), system=system))
    clips.sort(key=lambda clip: (clip["startSeconds"], clip["key"]))
    random.Random(seed).shuffle(clips)
    for number, clip in enumerate(clips, 1):
        clip["number"] = number
    return clips


def cut(media, clips, output):
    """One AAC file per clip. A story's cuts are read as separate inputs and joined in order with the concat filter."""
    for clip in clips:
        clip["file"] = f"clip-{clip['number']:02d}.m4a"
        target = output/clip["file"]
        staged = target.with_name("staged-"+target.name)
        inputs = [arg for start, end in clip["pieces"] for arg in ("-ss", f"{start:.3f}", "-t", f"{end-start:.3f}", "-i", str(media))]
        joined = "".join(f"[{index}:a:0]" for index in range(len(clip["pieces"])))+f"concat=n={len(clip['pieces'])}:v=0:a=1[out]"
        subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", joined, "-map", "[out]", "-vn", "-c:a", "aac", "-b:a", "128k",
                        str(staged)], check=True)
        staged.replace(target)


def sheet(clips, page_id):
    return dict(page=page_id, instructions="Rate each clip from what you hear and read on the page. The decision is revealed only after you submit.",
                clips=[dict(number=clip["number"], key=clip["key"], answers={name: None for name, _, _ in QUESTIONS}, note="") for clip in clips])


STYLE = """body{font:16px/1.5 system-ui,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem;color:#222}
section{border-top:1px solid #ccc;padding:1rem 0}.meta,.ctx{color:#888}.ctx{font-size:.92em}.cut{color:#a60;font-weight:600}
fieldset{border:0;padding:.2rem 0}legend{font-weight:600}label{margin-right:.8rem}textarea{width:100%}audio{width:100%}
.reveal{background:#eef6ee;border-left:4px solid #4a4;padding:.4rem .8rem;margin-top:.5rem}.bar{position:sticky;top:0;background:#fff;padding:.5rem 0}
footer{margin-top:2rem;color:#888;font-size:.9em}"""

SCRIPT = r"""
// Honour-system blind: the key below is only base64, decoded after "Submit ratings". Fine for a single owner.
const PAGE = JSON.parse(document.getElementById('page').textContent), STORE = 'clipr-blind-' + PAGE.id;
const NAMES = ['worthPosting', 'understoodAlone', 'finishedThought'];
let state = JSON.parse(localStorage.getItem(STORE) || '{"answers":{}}');
const save = () => localStorage.setItem(STORE, JSON.stringify(state));
const entry = n => (state.answers[n] = state.answers[n] || {});
function complete() { return PAGE.clips.every(c => NAMES.every(k => (state.answers[c.number] || {})[k])); }
function refresh() {
  const done = PAGE.clips.filter(c => NAMES.every(k => (state.answers[c.number] || {})[k])).length;
  document.getElementById('progress').textContent = done + ' of ' + PAGE.clips.length + ' clips answered';
  document.getElementById('submit').disabled = !complete();
}
document.querySelectorAll('[data-clip]').forEach(el => {
  const a = (state.answers[el.dataset.clip] || {})[el.dataset.name];
  if (el.type === 'radio') el.checked = a === el.value; else if (a) el.value = a;
  el.addEventListener(el.type === 'radio' ? 'change' : 'input', () => { entry(el.dataset.clip)[el.dataset.name] = el.value; save(); refresh(); });
});
function reveal() {
  const bytes = Uint8Array.from(atob(PAGE.key), ch => ch.charCodeAt(0));
  const key = JSON.parse(new TextDecoder().decode(bytes));
  key.forEach(k => {
    const box = document.getElementById('reveal-' + k.number);
    box.hidden = false;
    box.textContent = 'Checker: ' + k.decision + (k.concerns.length ? ' · concerns: ' + k.concerns.join('; ') : '') + ' · system: ' + k.system;
  });
}
document.getElementById('submit').addEventListener('click', () => {
  if (!complete()) return;
  const out = {page: PAGE.id, submitted: new Date().toISOString(),
    clips: PAGE.clips.map(c => ({number: c.number, key: c.key, answers: Object.fromEntries(NAMES.map(k => [k, (state.answers[c.number] || {})[k] || null])),
                                 note: (state.answers[c.number] || {}).note || ''}))};
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)], {type: 'application/json'}));
  link.download = 'ratings.json'; link.click();
  state.submitted = out.submitted; save(); reveal();
});
refresh(); if (state.submitted) reveal();
"""


def page(clips, page_id, audio):
    e = html.escape
    out = [f"<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
           f"<title>Blind clip review</title><style>{STYLE}</style><h1>Blind clip review</h1>",
           "<p>Rate each clip as a stranger scrolling past would meet it. Grey text is the original context around the clip and is not part of it. "
           "Answers are kept in this browser. <em>Submit ratings</em> works once every clip has its three answers; it saves <code>ratings.json</code> "
           "and then shows what the automatic checker decided.</p>"]
    if not audio:
        out.append("<p class='reveal' style='background:#fff4e0;border-color:#c80'>Audio is not available yet. Rebuild the page with "
                   "<code>--media PATH</code> (the source recording) to cut the clips; answers already given are kept.</p>")
    out.append("<div class='bar'><span id='progress' class='meta'></span> <button id='submit' type='button' disabled>Submit ratings</button></div>")
    for clip in clips:
        n = clip["number"]
        text = " <span class='cut'>[cut]</span> ".join(e(group) for group in clip["groups"])
        out += [f"<section><h2>Clip {n}</h2>", f"<p class='meta'>{clip['durationSeconds']:.1f} s · source {clock(clip['startSeconds'])} to {clock(clip['endSeconds'])}</p>",
                f"<audio controls preload='metadata' src='{e(clip['file'])}'></audio>" if audio else "",
                "".join(f"<p class='ctx'>{e(line)}</p>" for line in clip["before"]), f"<p>{text}</p>",
                "".join(f"<p class='ctx'>{e(line)}</p>" for line in clip["after"])]
        for name, question, values in QUESTIONS:
            radios = "".join(f"<label><input type='radio' name='{name}-{n}' value='{v}' data-clip='{n}' data-name='{name}'> {v}</label>" for v in values)
            out.append(f"<fieldset><legend>{e(question)}</legend>{radios}</fieldset>")
        out.append(f"<fieldset><legend>Note (optional)</legend><textarea rows='2' data-clip='{n}' data-name='note'></textarea></fieldset>"
                   f"<div class='reveal' id='reveal-{n}' hidden></div></section>")
    secret = [dict(number=c["number"], decision=c["decision"], concerns=c["concerns"], system=c["system"]) for c in clips]
    data = dict(id=page_id, clips=[dict(number=c["number"], key=c["key"]) for c in clips],
                key=base64.b64encode(json.dumps(secret, ensure_ascii=False).encode()).decode())
    out.append("<footer>Honour-system blind: the decisions are in this page, encoded but not encrypted, and are shown only after submission.</footer>")
    out.append(f"<script type='application/json' id='page'>{json.dumps(data).replace('</', '<\\/')}</script><script>{SCRIPT}</script></html>")
    return "\n".join(out)


def build(result_document, transcript, output, media=None, arm="after-local-model", seed=12):
    output = check_output(output)
    result, arm_name = moments_result(result_document, arm)
    row_list = highlights.rows(transcript)
    clips = gather(result, arm_name, row_list, seed)
    page_id = hashlib.sha256(json.dumps([result, arm_name, highlights.fingerprint(row_list), seed], sort_keys=True).encode()).hexdigest()[:12]
    output.mkdir(parents=True, exist_ok=True)
    for clip in clips:
        clip["file"] = ""
    if media:
        cut(media, clips, output)
    write = lambda name, value: (output/name).write_text(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    write("review.html", page(clips, page_id, bool(media)))
    write("rating-sheet.json", sheet(clips, page_id))
    write("key.json", dict(note="For the developer, not the reviewer.", page=page_id, seed=seed, clips=[
        dict(number=c["number"], key=c["key"], origin=c["system"], list=c["list"], decision=c["decision"], concerns=c["concerns"], status=c["status"],
             kind=c["kind"], title=c["title"], file=c["file"] or None) for c in clips]))
    return dict(page=page_id, clips=len(clips), audio=bool(media), output=str(output),
                lists={name: sum(c["list"] == name for c in clips) for name, _ in LISTS})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--result", type=Path, required=True, help="A moments result or a saved benchmark")
    parser.add_argument("--arm", default="after-local-model", help="The benchmark arm whose result to review")
    parser.add_argument("--transcript", type=Path, required=True)
    parser.add_argument("--media", type=Path, help="The source recording. Without it the page shows text only")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--shuffle", type=int, default=12, help="Seed of the fixed random order")
    args = parser.parse_args()
    load = lambda path: json.loads(path.read_text(encoding="utf-8"))
    print(json.dumps(build(load(args.result), load(args.transcript), args.output, args.media, args.arm, args.shuffle), indent=1))


if __name__ == "__main__":
    main()
