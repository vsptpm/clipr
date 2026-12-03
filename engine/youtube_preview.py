"""Build a local approval sheet around the official YouTube embedded player."""
import html
import json
from pathlib import Path


def write_preview(path: Path, result, minimum, maximum):
    rows = []
    for index, clip in enumerate(result["clips"]):
        title = html.escape(clip["title"])
        summary = html.escape(clip["summary"])
        rows.append(f"""
        <article data-index="{index}">
          <h2>{title}</h2><p>{summary}</p>
          <label>Start (s) <input class="start" type="number" step="0.01" value="{clip['startSeconds']}"></label>
          <label>End (s) <input class="end" type="number" step="0.01" value="{clip['endSeconds']}"></label>
          <button type="button" class="preview">Preview segment</button>
          <label><input class="approve" type="checkbox"> Approve clip</label>
        </article>""")
    # Escape '<' to keep source/model text out of HTML parsing, including script end tags.
    payload = json.dumps(dict(videoId=result["videoId"],duration=result["sourceDurationSeconds"],
                              clips=result["clips"],minimum=minimum,maximum=maximum)).replace("<","\\u003c")
    document = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Clipr segment review</title>
<style>
body{max-width:52rem;margin:2rem auto;padding:0 1rem;font:1rem/1.5 system-ui;color:#151823}
iframe{border:0;width:100%;aspect-ratio:16/9}
article{border-top:1px solid #c7cbd3;padding:.75rem 0 1.25rem}
h2{margin:0}input[type=number]{width:6em}label,button{margin-right:.5rem}
</style>
<h1>Review YouTube clips</h1>
<iframe title="YouTube segment preview" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen hidden></iframe>
<p><a id="watch" target="_blank" rel="noopener" hidden>Open on YouTube</a></p>
<section>ROWS</section>
<button id="save">Download approved timeline</button> <span role="status" id="status"></span>
<script type="application/json" id="data">PAYLOAD</script>
<script>
const data = JSON.parse(document.getElementById("data").textContent);
const status = document.getElementById("status");
const frame = document.querySelector("iframe");
const watch = document.getElementById("watch");
const rows = [...document.querySelectorAll("article")];
function readClip(row) {
  const start = row.querySelector(".start").valueAsNumber;
  const end = row.querySelector(".end").valueAsNumber;
  if (!(start >= 0 && end <= data.duration && end-start >= data.minimum && end-start <= data.maximum)) {
    throw new Error("Check the start, end, and allowed clip length.");
  }
  return {...data.clips[Number(row.dataset.index)],startSeconds:start,endSeconds:end};
}
for (const row of rows) {
  row.querySelector(".preview").onclick = () => {
    try {
      const clip = readClip(row);
      const start = Math.floor(clip.startSeconds), end = Math.ceil(clip.endSeconds);
      frame.src = "https://www.youtube.com/embed/"+data.videoId+"?start="+start+"&end="+end;
      watch.href = "https://www.youtube.com/watch?v="+data.videoId+"&t="+start+"s";
      frame.hidden = watch.hidden = false;
      status.textContent = "";
      frame.scrollIntoView();
    } catch (error) { status.textContent = error.message; }
  };
}
document.getElementById("save").onclick = () => {
  try {
    const clips = rows.filter(row => row.querySelector(".approve").checked).map(readClip);
    if (!clips.length) throw new Error("Approve at least one clip.");
    for (let i=0; i<clips.length; i++) for (const b of clips.slice(0,i)) {
      const a = clips[i];
      const overlap = Math.min(a.endSeconds,b.endSeconds)-Math.max(a.startSeconds,b.startSeconds);
      if (overlap > 0.5*Math.min(a.endSeconds-a.startSeconds,b.endSeconds-b.startSeconds)) {
        throw new Error("Approved clips overlap by more than half the shorter clip.");
      }
    }
    const plan = {version:1,youtubeId:data.videoId,sourceDurationSeconds:data.duration,clips};
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([JSON.stringify(plan,null,2)],{type:"application/json"}));
    link.download = data.videoId+"-approved.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href),1000);
    status.textContent = "Approved timeline exported.";
  } catch (error) { status.textContent = error.message; }
};
</script></html>"""
    path.parent.mkdir(parents=True,exist_ok=True)
    # Replace template slots in a single pass so literal slot names in titles remain literal.
    import re
    slots = {"ROWS":"".join(rows),"PAYLOAD":payload}
    path.write_text(re.sub(r"ROWS|PAYLOAD",lambda match:slots[match[0]],document),encoding="utf-8")
