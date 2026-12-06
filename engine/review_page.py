"""A local page for an independent reviewer to play and rate recommended highlights, and a comparison of runs.

    python -m engine.review_page --result first.json --result second.json --transcript talk.transcript.json --media talk.mp4 --output DIR

Writes into DIR, which should be outside Git:

- `clip-N.m4a` or `clip-N.mp4`: every recommended clip of every result, once, cut from the source.
- `review.html`: the clips in source order, or in a fixed random order with `--shuffle SEED`, with a player, source times, the transcript with a sentence of context
  either side, and rating controls. It shows no model score, title, reason or rank, and does not say which run chose
  a clip. Answers are kept in the browser and saved with "Download ratings" as a rating sheet.
- `rating-sheet.json`: the same sheet, blank.
- `arm-key.json`: for the developer, which run chose each clip.
- `comparison.html` and `comparison.json`: for the developer, not the reviewer. Every nomination of every run with its
  outcome, and measured facts side by side.

Nothing here rates a clip. `python -m engine.podcast_gates --ratings` reports the human gates from a filled sheet.
"""
import argparse
import html
import json
import random
import subprocess
from pathlib import Path

from . import highlights
from .podcast_gates import HUMAN_GATES


def clock(seconds):
    return f"{int(seconds//3600)}:{int(seconds % 3600//60):02d}:{seconds % 60:04.1f}"


def gather(results, row_list, shuffle=None):
    """Recommended clips of all results, once each: [{number, startRow, endRow, ..., runs}].

    In source order, or with `shuffle` (a seed) in a fixed random order, so neither a clip's number nor its place on
    the page says which run chose it or how it ranked."""
    at = {row["id"]: row["index"] for row in row_list}
    found = {}
    for name, result in results:
        for clip in result["recommendations"]:
            key = (clip["startRow"], clip["endRow"])
            item = found.setdefault(key, dict(startRow=clip["startRow"], endRow=clip["endRow"], runs=[]))
            first, last = at[clip["startRow"]], at[clip["endRow"]]
            item.update(startSeconds=clip["startSeconds"], endSeconds=clip["endSeconds"], durationSeconds=clip["durationSeconds"], text=clip["text"],
                        before=row_list[first-1]["text"] if first else "", after=row_list[last+1]["text"] if last+1 < len(row_list) else "")
            item["runs"].append(dict(run=name, rank=clip["rank"], score=clip["score"], title=clip["title"], reason=clip["reason"], topic=clip["topic"]))
    clips = sorted(found.values(), key=lambda item: (item["startSeconds"], item["endSeconds"]))
    if shuffle is not None:
        random.Random(shuffle).shuffle(clips)
    for number, item in enumerate(clips, 1):
        item["number"] = number
    return clips


def sheet(clips):
    """The blank rating sheet for these clips, in the form `engine.podcast_gates.score_ratings` reads."""
    return dict(instructions="Rate each clip without looking at the source or at any score. Leave a field empty when unsure.", reviewer="", date="",
                clips=[dict(number=clip["number"], startSeconds=clip["startSeconds"], endSeconds=clip["endSeconds"], startRow=clip["startRow"],
                            endRow=clip["endRow"], transcript=clip["text"], ratings={key: None for key, _, _ in HUMAN_GATES}, notes="") for clip in clips],
                questions={key: question for key, question, _ in HUMAN_GATES})


def has_picture(media):
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_type,avg_frame_rate", "-of", "csv=p=0",
                            str(media)], capture_output=True, text=True)
    return "video" in probe.stdout and "0/0" not in probe.stdout


def cut(media, clips, output):
    picture = has_picture(media)
    for clip in clips:
        clip["file"] = f"clip-{clip['number']}.{'mp4' if picture else 'm4a'}"
        target = output/clip["file"]
        staged = target.with_name("staged-"+target.name)
        codec = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p"] if picture else ["-vn"]
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(clip["startSeconds"]), "-t", str(clip["durationSeconds"]), "-i", str(media),
                        *codec, "-c:a", "aac", "-b:a", "128k", str(staged)], check=True)
        staged.replace(target)
    return picture


def facts(name, result, row_list):
    """Measured facts about one run, for the comparison. Not a judgement of any clip."""
    at = {row["id"]: row["index"] for row in row_list}
    every = []
    for window in result["windows"]:
        for item in window.get("refused") or []:
            every.append(dict(window=window["index"], outcome="refused: "+item["reason"], startRow=item.get("startRow"), endRow=item.get("endRow"),
                              title=item.get("title"), score=item.get("score")))
    refused = len(every)
    chosen = {(clip["startRow"], clip["endRow"]): clip for clip in result["recommendations"]}
    removed = {(item["title"], item.get("window")): item["reason"] for item in result["duplicates"]}
    top_refused = 0
    for window in result["windows"]:
        kept = window.get("accepted") or []
        lost = [item["score"] for item in window.get("refused") or [] if isinstance(item.get("score"), (int, float))]
        top_refused += bool(lost) and max(lost) > max((item["score"] for item in kept), default=-1)
        for item in kept:
            clip = chosen.get((item["startRow"], item["endRow"]))
            outcome = (f"recommended, rank {clip['rank']}" if clip else "removed: "+removed[(item["title"], window["index"])]
                       if (item["title"], window["index"]) in removed else "accepted, not in the top list")
            every.append(dict(window=window["index"], outcome=outcome, startRow=item["startRow"], endRow=item["endRow"], title=item["title"], score=item["score"]))
    for item in every:
        if item.get("startRow") in at and item.get("endRow") in at and at[item["startRow"]] <= at[item["endRow"]]:
            begin, finish = highlights.edges(row_list, at[item["startRow"]], at[item["endRow"]])
            item.update(startSeconds=round(begin, 2), endSeconds=round(finish, 2))
        if "startSeconds" in item:
            item["seconds"] = round(item["endSeconds"]-item["startSeconds"], 1)
    accepted = result["nominations"]
    clips = result["recommendations"]
    weight = highlights.weigher(row_list)
    vectors = [highlights.vector(clip["text"], weight) for clip in clips]
    alike = [sum(value*b.get(word, 0.0) for word, value in a.items()) for i, a in enumerate(vectors) for b in vectors[i+1:]]
    ends = [bool(highlights.ends_sentence(row_list[at[clip["endRow"]]]["text"].split()[-1])) for clip in clips]
    starts = [at[clip["startRow"]] == 0 or bool(highlights.ends_sentence(row_list[at[clip["startRow"]]-1]["text"].split()[-1])) for clip in clips]
    usage = [window.get("usage") or {} for window in result["windows"]]
    lengths = sorted(item["seconds"] for item in every if "seconds" in item)
    return dict(run=name, prompt=result["origin"]["prompt"], model=result["origin"]["model"], nominations=accepted+refused, accepted=accepted, refused=refused,
                acceptedShare=round(accepted/(accepted+refused), 3) if accepted+refused else None,
                refusedReasons={reason: sum(item["outcome"] == "refused: "+reason for item in every) for reason in
                                sorted({item["outcome"][9:] for item in every if item["outcome"].startswith("refused: ")})},
                nominatedSecondsMedian=lengths[len(lengths)//2] if lengths else None, nominatedSecondsLongest=lengths[-1] if lengths else None,
                windowsWithNothingAccepted=sum(window.get("nominations") == 0 for window in result["windows"]),
                windowsWhoseTopScoreWasRefused=top_refused,
                recommended=len(clips), recommendedByThird=result["coverage"]["recommendedByThird"], acceptedByThird=result["coverage"]["nominatedByThird"],
                unreadSeconds=round(sum(b-a for a, b in result["coverage"]["unread"]), 1),
                wordLikenessBetweenRecommended=[round(min(alike), 2), round(max(alike), 2)] if alike else None,
                recommendedEndingOnSentencePunctuation=sum(ends), recommendedStartingAfterSentencePunctuation=sum(starts),
                recommendedSeconds=[clip["durationSeconds"] for clip in clips],
                inputTokens=sum(item.get("input") or 0 for item in usage), outputTokens=sum(item.get("output") or 0 for item in usage),
                reservedTokens=sum(item.get("reserved") or 0 for item in usage), everyNomination=every)


STYLE = """body{font:16px/1.55 system-ui,sans-serif;max-width:820px;margin:2rem auto;padding:0 1rem;color:#1c1c1c;background:#fafaf8}
h1{font-size:1.5rem}h2{font-size:1.15rem;margin:0 0 .3rem}section{background:#fff;border:1px solid #ddd;border-radius:10px;padding:1rem 1.2rem;margin:1.2rem 0}
audio,video{width:100%;margin:.5rem 0}video{max-height:70vh;background:#000}.meta{color:#555;font-size:.9rem}.ctx{color:#888;font-size:.9rem}
.text{margin:.4rem 0;padding:.6rem .8rem;background:#f4f4f0;border-radius:6px}fieldset{border:0;padding:0;margin:.7rem 0}legend{font-weight:600;padding:0}
label{margin-right:.9rem;white-space:nowrap}textarea,input[type=text]{width:100%;font:inherit;padding:.4rem;box-sizing:border-box}
button{font:inherit;padding:.5rem 1rem;border-radius:6px;border:1px solid #333;background:#222;color:#fff;cursor:pointer}
.bar{position:sticky;top:0;background:#fafaf8;padding:.6rem 0;border-bottom:1px solid #ddd;z-index:2}.done{border-color:#3a7d44}
table{border-collapse:collapse;width:100%;font-size:14px}td,th{border:1px solid #ccc;padding:4px 6px;text-align:left;vertical-align:top}"""

SCRIPT = """
const pack = JSON.parse(document.getElementById('pack').textContent), key = 'clipr-review-' + pack.id;
const saved = JSON.parse(localStorage.getItem(key) || '{}');
const state = Object.assign({reviewer: '', clips: {}}, saved);
const store = () => { localStorage.setItem(key, JSON.stringify(state)); progress(); };
const scale = ['worthPosting', 'firstThreeSeconds'], yesNo = ['understoodAlone', 'finishedThought'];
function progress() {
  let done = 0;
  for (const clip of pack.sheet.clips) {
    const got = (state.clips[clip.number] || {}).ratings || {};
    const full = scale.concat(yesNo).every(name => got[name] != null);
    document.getElementById('clip-' + clip.number).classList.toggle('done', full);
    done += full;
  }
  document.getElementById('progress').textContent = done + ' of ' + pack.sheet.clips.length + ' clips answered';
}
function entry(number) { return state.clips[number] = state.clips[number] || {ratings: {}, notes: ''}; }
document.getElementById('reviewer').value = state.reviewer;
document.getElementById('reviewer').addEventListener('input', event => { state.reviewer = event.target.value; store(); });
for (const input of document.querySelectorAll('[data-clip]')) {
  const number = input.dataset.clip, name = input.dataset.name, got = entry(number);
  if (input.type === 'radio') input.checked = String(got.ratings[name]) === input.value;
  else if (name === 'notes') input.value = got.notes || '';
  else input.value = got.ratings[name] == null ? '' : got.ratings[name];
  const keep = () => {
    if (name === 'notes') got.notes = input.value;
    else if (scale.includes(name) || name === 'sameTopicAs') got.ratings[name] = input.value === '' ? null : Number(input.value);
    else got.ratings[name] = input.value;
    store();
  };
  input.addEventListener('input', keep);
  input.addEventListener('change', keep);
}
document.getElementById('download').addEventListener('click', () => {
  const sheet = JSON.parse(JSON.stringify(pack.sheet));
  sheet.reviewer = state.reviewer.trim();
  sheet.date = new Date().toISOString().slice(0, 10);
  for (const clip of sheet.clips) {
    const got = state.clips[clip.number] || {ratings: {}, notes: ''};
    for (const name of Object.keys(clip.ratings)) clip.ratings[name] = got.ratings[name] == null ? null : got.ratings[name];
    clip.notes = got.notes || '';
  }
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([JSON.stringify(sheet, null, 1)], {type: 'application/json'}));
  link.download = 'rating-sheet-filled.json';
  link.click();
});
progress();
"""


def review_page(clips, title, source_note, picture, pack_id):
    e = html.escape
    questions = {key: question for key, question, _ in HUMAN_GATES}
    out = [f"<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{e(title)}</title>",
           f"<style>{STYLE}</style><h1>{e(title)}</h1><p>{e(source_note)}</p>",
           "<p>Please play each clip <strong>without the source</strong> and answer the questions under it. There are no scores or titles here on purpose. "
           "Two clips may be versions of the same passage: rate each as you find it. Your answers stay in this browser until you press "
           "<em>Download ratings</em>, which saves a file to send back.</p>",
           "<div class='bar'><label>Your name <input type='text' id='reviewer' style='width:14rem'></label> <span id='progress' class='meta'></span> "
           "<button id='download' type='button'>Download ratings</button></div>"]
    for clip in clips:
        number = clip["number"]
        player = (f"<video controls preload='metadata' src='{e(clip['file'])}'></video>" if picture
                  else f"<audio controls preload='metadata' src='{e(clip['file'])}'></audio>")
        radio = lambda name, values: "".join(
            f"<label><input type='radio' name='{name}-{number}' value='{value}' data-clip='{number}' data-name='{name}'> {value}</label>" for value in values)
        others = "".join(f"<option value='{other['number']}'>Clip {other['number']}</option>" for other in clips if other["number"] != number)
        out += [f"<section id='clip-{number}'><h2>Clip {number}</h2>",
                f"<p class='meta'>Source {clock(clip['startSeconds'])} to {clock(clip['endSeconds'])} · {clip['durationSeconds']:.1f} s · rows {clip['startRow']} to {clip['endRow']}</p>",
                player, "<details><summary>Transcript (as recognised, unreviewed)</summary>",
                f"<p class='ctx'>before: {e(clip['before'])}</p><p class='text'>{e(clip['text'])}</p><p class='ctx'>after: {e(clip['after'])}</p></details>"]
        for name in ("worthPosting", "firstThreeSeconds"):
            out.append(f"<fieldset><legend>{e(questions[name])}</legend>{radio(name, (1, 2, 3, 4, 5))}</fieldset>")
        for name in ("understoodAlone", "finishedThought"):
            out.append(f"<fieldset><legend>{e(questions[name])}</legend>{radio(name, ('yes', 'no'))}</fieldset>")
        out.append(f"<fieldset><legend>Same topic as another clip here?</legend><select data-clip='{number}' data-name='sameTopicAs'>"
                   f"<option value=''>No, a distinct topic</option>{others}</select></fieldset>")
        out.append(f"<fieldset><legend>Notes</legend><textarea rows='2' data-clip='{number}' data-name='notes'></textarea></fieldset></section>")
    pack = json.dumps(dict(id=pack_id, sheet=sheet(clips)), ensure_ascii=False).replace("</", "<\\/")
    out.append(f"<script type='application/json' id='pack'>{pack}</script><script>{SCRIPT}</script></html>")
    return "\n".join(out)


def comparison_page(runs, clips, title):
    e = html.escape
    names = [run["run"] for run in runs]
    rows = [("Request wording", "prompt"), ("Nominations returned", "nominations"), ("Accepted", "accepted"), ("Refused", "refused"),
            ("Share accepted", "acceptedShare"), ("Refusal reasons", "refusedReasons"), ("Median nominated length, s", "nominatedSecondsMedian"),
            ("Longest nominated length, s", "nominatedSecondsLongest"), ("Parts with nothing accepted", "windowsWithNothingAccepted"),
            ("Parts whose highest score went to a refused nomination", "windowsWhoseTopScoreWasRefused"),
            ("Recommended", "recommended"), ("Recommended lengths, s", "recommendedSeconds"), ("Accepted by third of the source", "acceptedByThird"),
            ("Recommended by third", "recommendedByThird"), ("Unread seconds", "unreadSeconds"),
            ("Word likeness between recommended clips, lowest and highest", "wordLikenessBetweenRecommended"),
            ("Recommended clips ending on sentence punctuation", "recommendedEndingOnSentencePunctuation"),
            ("Recommended clips starting after sentence punctuation", "recommendedStartingAfterSentencePunctuation"),
            ("Input tokens charged", "inputTokens"), ("Output tokens charged", "outputTokens"), ("Tokens reserved", "reservedTokens")]
    show = lambda value: "" if value is None else json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)
    out = [f"<!doctype html><html lang='en'><meta charset='utf-8'><title>{e(title)}</title><style>{STYLE}</style><h1>{e(title)}</h1>",
           "<p><strong>For the developer and the owner, not the reviewer.</strong> Measured facts only. Model scores are the model's own and are not ratings. "
           "Word likeness and punctuation are mechanical checks, not a judgement of relevance or completeness.</p>",
           "<table><tr><th>Measure</th>"+"".join(f"<th>{e(name)}</th>" for name in names)+"</tr>"]
    out += ["<tr><td>"+e(label)+"</td>"+"".join(f"<td>{e(show(run.get(key)))}</td>" for run in runs)+"</tr>" for label, key in rows]
    out.append("</table><h2 style='margin-top:1.5rem'>Recommended clips</h2><table><tr><th>Clip</th><th>Source time</th><th>Seconds</th><th>Rows</th>"
               "<th>Chosen by</th><th>Text</th></tr>")
    for clip in clips:
        by = "; ".join(f"{item['run']} rank {item['rank']}, score {item['score']:g}: {item['title']}" for item in clip["runs"])
        out.append(f"<tr><td>{clip['number']}</td><td>{clock(clip['startSeconds'])} to {clock(clip['endSeconds'])}</td><td>{clip['durationSeconds']:.1f}</td>"
                   f"<td>{clip['startRow']} to {clip['endRow']}</td><td>{e(by)}</td><td>{e(clip['text'])}</td></tr>")
    out.append("</table>")
    for run in runs:
        out.append(f"<h2 style='margin-top:1.5rem'>Every nomination: {e(run['run'])}</h2><table><tr><th>Part</th><th>Rows</th><th>Source time</th><th>Seconds</th>"
                   "<th>Score</th><th>Title</th><th>Outcome</th></tr>")
        for item in sorted(run["everyNomination"], key=lambda item: item.get("startSeconds", 0)):
            when = f"{clock(item['startSeconds'])} to {clock(item['endSeconds'])}" if "startSeconds" in item else ""
            out.append("<tr>"+"".join(f"<td>{e(show(value))}</td>" for value in (
                item.get("window"), f"{item.get('startRow') or ''} to {item.get('endRow') or ''}", when, item.get("seconds"), item.get("score"),
                item.get("title"), item["outcome"]))+"</tr>")
        out.append("</table>")
    return "\n".join(out)+"</html>"


def build(results, transcript, media, output, title="Clip review", source_note="", shuffle=None):
    """Write the review page, the blank sheet, the comparison and the clips. `results` is [(name, highlight result)]."""
    output.mkdir(parents=True, exist_ok=True)
    row_list = highlights.rows(transcript)
    for name, result in results:
        if result["origin"]["rows"] != highlights.fingerprint(row_list):
            raise ValueError(f"{name} was not made from this transcript")
        if any("accepted" not in window for window in result["windows"] if window["state"] in ("read", "reused")):
            raise ValueError(f"{name} does not list its accepted nominations: build it again from its stored answers, which sends nothing")
    clips = gather(results, row_list, shuffle)
    for clip in clips:
        clip["file"] = ""
    picture = cut(media, clips, output) if media else False
    runs = [facts(name, result, row_list) for name, result in results]
    pack_id = highlights.fingerprint(row_list)[:8]+"-"+"-".join(clip["startRow"]+clip["endRow"] for clip in clips)[-48:]
    (output/"review.html").write_text(review_page(clips, title, source_note, picture, pack_id), encoding="utf-8")
    (output/"rating-sheet.json").write_text(json.dumps(sheet(clips), ensure_ascii=False, indent=1), encoding="utf-8")
    (output/"comparison.html").write_text(comparison_page(runs, clips, title+": comparison of runs"), encoding="utf-8")
    (output/"comparison.json").write_text(json.dumps(dict(runs=runs, clips=clips), ensure_ascii=False, indent=1), encoding="utf-8")
    # Which run chose which clip, apart from everything the reviewer opens. For the analysis after the ratings are in.
    (output/"arm-key.json").write_text(json.dumps(dict(
        note="For the developer. Not for the reviewer: it says which run chose each clip.", order="shuffled" if shuffle is not None else "source", seed=shuffle,
        clips=[dict(number=clip["number"], startRow=clip["startRow"], endRow=clip["endRow"], runs=[dict(run=item["run"], rank=item["rank"]) for item in clip["runs"]])
               for clip in clips]), ensure_ascii=False, indent=1), encoding="utf-8")
    return dict(clips=len(clips), runs=[{key: value for key, value in run.items() if key != "everyNomination"} for run in runs])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--result", type=Path, action="append", required=True, help="A highlight result. Repeat to compare runs. NAME=path names the run")
    parser.add_argument("--transcript", type=Path, required=True)
    parser.add_argument("--media", type=Path, help="The source recording. Without it no clips are cut and the players have nothing to play")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--title", default="Clip review")
    parser.add_argument("--source-note", default="")
    parser.add_argument("--shuffle", type=int, help="A seed: put the clips in a fixed random order instead of source order")
    args = parser.parse_args()
    load = lambda path: json.loads(Path(path).read_text(encoding="utf-8"))
    named = [str(item).split("=", 1) if "=" in str(item) else [Path(item).stem, str(item)] for item in args.result]
    print(json.dumps(build([(name, load(path)) for name, path in named], load(args.transcript), args.media, args.output, args.title, args.source_note, args.shuffle),
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
