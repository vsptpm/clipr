// Smoke suite: one short pass through the main workflow on generated footage.
// Dashboard -> project -> highlight editor -> convert to story -> second segment at 2x -> caption ->
// sequence playback -> reorder -> save -> approve -> export -> decoded output checks.
import {suite, seedProject, api, waitForExport, ffprobe, frameLuma, sourceSecondOfLuma, API} from "./browser/driver.mjs";

const HIGHLIGHT = {startSeconds:10, endSeconds:12};          // becomes story segment 1 (1x, 2 s of output)
const SECOND = {startSeconds:40, endSeconds:44, speed:2};    // added in the editor (2x, 2 s of output)
const CUE = {start:41, end:43, text:"Smoke caption"};        // source times inside the second segment
const TOTAL = 4;

await suite("smoke", async t => {
  const title = "Smoke "+Date.now();
  const project = await seedProject(title,{
    clips:[{title:"Smoke highlight",...HIGHLIGHT}],
    stories:[{title:"Smoke story",segments:[{startSeconds:20,endSeconds:22},{startSeconds:30,endSeconds:31}]}],
  });
  const clipId = project.clips[0].id;
  const q = JSON.stringify;
  const text = selector => `(document.querySelector(${q(selector)})?.textContent ?? "")`;
  const card = index => `[...document.querySelectorAll(".candidate")][${index}]`;
  const saveReady = `(() => { const b = [...document.querySelectorAll(".editorBar button")].find(e => e.textContent.trim()==="Save changes"); return Boolean(b) && !b.disabled; })()`;
  const number = async (label, value) => {
    const selector = await t.labelled(label);
    t.assert(selector,`field "${label}" is not visible`);
    await t.setValue(selector,value);
    await t.waitFor(`document.querySelector(${q(selector)}).valueAsNumber===${value}`,5,`${label} = ${value}`);
  };
  const railSegment = index => t.evaluate(`document.querySelectorAll(".storySegments li button")[${index}].click()`);
  const tab = name => t.click(name,".inspectorTabs [role=tab]");

  await t.test("dashboard lists the seeded project and its clip cards show a highlight and a story", async () => {
    await t.openProject(title);
    t.equal(await t.evaluate(`document.querySelectorAll(".candidate").length`),2,"clip cards");
    const cards = await t.evaluate(`[...document.querySelectorAll(".candidate")].map(c =>
      ({kind:c.querySelector(".candidateMeta span").textContent.trim(),title:c.querySelector("h3").textContent.trim()}))`);
    t.equal(cards,[{kind:"Highlight",title:"Smoke highlight"},{kind:"Story",title:"Smoke story"}],"clip cards");
  });

  await t.test("highlight editor converts to a one-segment story", async () => {
    await t.openEditor(0);
    await t.waitFor(`Boolean(document.querySelector(".highlightEditor"))`,10,"highlight editor");
    await t.click("Convert to story");
    await t.waitFor(`Boolean(document.querySelector(".storyEditor"))`,15,"story editor");
    await t.waitFor(`document.querySelectorAll(".storySegments li").length===1`,10,"one segment");
    t.assert((await t.evaluate(text(".storySegments li"))).includes("Source 0:10.00–0:12.00"),"segment 1 keeps the highlight's source range");
    await t.waitFor(`${text(".timelinePanel h2 small")}.trim()==="2.00 s output"`,10,"total 2.00 s");
    t.assert((await t.evaluate(text(".editorBar span"))).includes("Story · 1 segments"),"editor header says Story · 1 segments");
  });

  await t.test("a second segment set through the numeric fields at speed 2 updates the total duration", async () => {
    await t.click("Add segment");
    await t.waitFor(`document.querySelectorAll(".storySegments li").length===2 &&
      document.querySelectorAll(".storySegments li button")[1].getAttribute("aria-pressed")==="true"`,10,"second segment selected");
    // A new segment is 0-3 s at 1x: 2 + 3 = 5 s.
    await t.waitFor(`${text(".timelinePanel h2 small")}.trim()==="5.00 s output"`,10,"total 5.00 s after adding");
    await number("Source end (s)",SECOND.endSeconds);
    await number("Source start (s)",SECOND.startSeconds);
    await t.waitFor(`${text(".timelinePanel h2 small")}.trim()==="6.00 s output"`,10,"total 6.00 s at 1x");
    await number("Playback speed",SECOND.speed);
    await t.waitFor(`${text(".timelinePanel h2 small")}.trim()==="4.00 s output"`,10,"total 4.00 s at 2x");
    const rail = await t.evaluate(`document.querySelectorAll(".storySegments li")[1].textContent`);
    t.assert(rail.includes("Source 0:40.00–0:44.00") && rail.includes("Output 2.00 s at 2×"),"rail shows the second segment: "+rail);
    // The server mapping (not only the local estimate) must agree before playback and saving are possible.
    await t.waitFor(saveReady,15,"timeline validated");
    await t.waitFor(`${text(".timelinePanel h2 small")}.trim()==="4.00 s output"`,5,"total 4.00 s after validation");
  });

  await t.test("a caption cue plays at the right time and playback crosses into segment 2 at rate 2", async () => {
    await tab("Captions");
    await t.click("Add cue");
    await t.setValue("#cue-text-0",CUE.text);
    await t.setValue(`input[aria-label="Cue 1 end seconds"]`,CUE.end);
    await t.setValue(`input[aria-label="Cue 1 start seconds"]`,CUE.start);
    await t.waitFor(`document.querySelector("#cue-text-0").value===${q(CUE.text)} &&
      document.querySelector('input[aria-label="Cue 1 start seconds"]').valueAsNumber===${CUE.start} &&
      document.querySelector('input[aria-label="Cue 1 end seconds"]').valueAsNumber===${CUE.end}`,5,"cue fields");
    // Caption track block: output 2.5-3.5 s of 4 s.
    const block = await t.waitFor(`(() => { const i = document.querySelector(".captionTrack i"); return i && {left:parseFloat(i.style.left),width:parseFloat(i.style.width),title:i.title}; })()`,5,"caption track block");
    t.near(block.left,62.5,.01,"caption block left %");
    t.near(block.width,25,.01,"caption block width %");

    // Start from the top of the sequence.
    await railSegment(0);
    await t.waitFor(`${text(".timeReadout")}.includes("Output 0:00.00 · Source 0:10.00")`,10,"playhead at the start");
    await t.waitFor(`(() => { const v = document.querySelector(".editMonitor video"); return v && v.readyState>=1 && !v.seeking && Math.abs(v.currentTime-10)<.05; })()`,15,"preview at source 10 s");
    t.assert(!(await t.evaluate(`Boolean(document.querySelector(".editMonitor .sourceCaption"))`)),"no caption at the start of segment 1");

    // Sample the preview while it plays; the checks below run on the recording.
    await t.evaluate(`(() => { const log = window.__smoke = {samples:[],started:false,done:false};
      const timer = setInterval(() => {
        const v = document.querySelector(".editMonitor video");
        const status = document.querySelector(".editMonitor .monitorControls [aria-live]")?.textContent ?? "";
        if (!v) return;
        if (status.startsWith("Playing")) log.started = true;
        else if (log.started) { log.done = true; clearInterval(timer); return; }
        if (log.started && !v.seeking) log.samples.push({at:performance.now(),t:v.currentTime,rate:v.playbackRate,status,
          caption:document.querySelector(".editMonitor .sourceCaption")?.textContent ?? ""});
      },15); })()`);
    await t.click("Play source sequence",".editMonitor .monitorControls button");
    await t.waitFor("window.__smoke.done",20,"sequence playback to finish");
    const samples = await t.evaluate("window.__smoke.samples");
    t.assert(!(await t.evaluate(`Boolean(document.querySelector(".editMonitor [role=alert]"))`)),"playback reported a failure");

    const first = samples.filter(s => s.t<20), second = samples.filter(s => s.t>=39.95);
    t.assert(first.length>=10 && second.length>=10,`expected samples in both segments, got ${first.length} and ${second.length}`);
    t.assert(samples.every(s => (s.t>=9.95 && s.t<=12.3) || (s.t>=39.95 && s.t<=44.4)),
      "playback left the two source ranges: "+q(samples.filter(s => !((s.t>=9.95 && s.t<=12.3) || (s.t>=39.95 && s.t<=44.4))).slice(0,3)));
    t.assert(first.every(s => s.rate===1),"segment 1 must play at rate 1");
    t.assert(second.every(s => s.rate===2),"segment 2 must play at rate 2, saw "+q([...new Set(second.map(s => s.rate))]));
    t.assert(first.some(s => s.status==="Playing segment 1 of 2"),"status announces segment 1");
    t.assert(second.some(s => s.status==="Playing segment 2 of 2"),"status announces segment 2");
    // 4 s of source at 2x should take about 2 s of wall time.
    const wall = (second.at(-1).at-second[0].at)/1000, covered = second.at(-1).t-second[0].t;
    t.assert(covered>3.3,`segment 2 covered only ${covered.toFixed(2)} s of source`);
    t.near(covered/wall,2,.35,"measured speed in segment 2");

    // Caption: the preview shows it from the video's timeupdate events (about 4 per second, so up to ~0.6 s of source late at 2x).
    const shown = samples.filter(s => s.caption);
    t.assert(shown.length>0,"caption never appeared during playback");
    t.assert(shown.every(s => s.caption===CUE.text),"caption text");
    t.assert(first.every(s => !s.caption),"caption must not show during segment 1");
    t.assert(shown.every(s => s.t>=CUE.start-.02 && s.t<=CUE.end+.7),
      `caption shown outside its cue: source ${shown[0].t.toFixed(2)}–${shown.at(-1).t.toFixed(2)} s`);
    t.assert(shown[0].t<=CUE.start+.7,`caption appeared late, at source ${shown[0].t.toFixed(2)} s`);
    const middle = samples.filter(s => s.t>=CUE.start+.8 && s.t<=CUE.end-.05);
    t.assert(middle.length>0 && middle.every(s => s.caption===CUE.text),"caption missing in the middle of its cue");

    // Exact boundary while paused: the cue's seek button lands on its first frame, the segment start is before it.
    await railSegment(1);
    await t.waitFor(`${text(".timeReadout")}.includes("Output 0:02.00 · Source 0:40.00")`,10,"playhead at segment 2");
    await t.waitFor(`(() => { const v = document.querySelector(".editMonitor video"); return !v.seeking && Math.abs(v.currentTime-40)<.05 && !document.querySelector(".editMonitor .sourceCaption"); })()`,10,"no caption at source 40 s");
    await t.clickSelector(`[aria-label="Seek to cue 1"]`);
    await t.waitFor(`${text(".timeReadout")}.includes("Output 0:02.50 · Source 0:41.00")`,10,"playhead at the cue");
    await t.waitFor(`(() => { const v = document.querySelector(".editMonitor video"); return !v.seeking && Math.abs(v.currentTime-41)<.05 && ${text(".editMonitor .sourceCaption")}===${q(CUE.text)}; })()`,10,"caption at source 41 s");
    t.equal(await t.evaluate(`document.querySelector(".editMonitor video").playbackRate`),2,"paused preview rate inside segment 2");
  });

  await t.test("Move earlier reorders, Save changes stores it and the clip card reflects the two-segment story", async () => {
    await t.waitFor(`document.querySelectorAll(".storySegments li button")[1].getAttribute("aria-pressed")==="true"`,5,"segment 2 selected");
    await t.clickSelector(`[aria-label="Move earlier"]`);
    await t.waitFor(`document.querySelector(".storySegments li").textContent.includes("Source 0:40.00–0:44.00")`,10,"2x segment first in the rail");
    t.assert((await t.evaluate(`document.querySelectorAll(".storySegments li")[1].textContent`)).includes("Source 0:10.00–0:12.00"),"1x segment second in the rail");
    t.equal(await t.evaluate(`document.querySelector(".storySegments li button").getAttribute("aria-pressed")`),"true","moved segment stays selected");
    t.assert(await t.evaluate(`document.querySelector('[aria-label="Move earlier"]').disabled`),"Move earlier is disabled for the first segment");
    await t.waitFor(saveReady,15,"timeline validated after reorder");
    await t.waitFor(`${text(".timelinePanel h2 small")}.trim()==="4.00 s output"`,5,"total still 4.00 s");
    await t.click("Save changes",".editorBar button");
    await t.waitFor(`!document.querySelector(".editorPanels") && document.querySelectorAll(".candidate").length===2`,15,"back on the clip list");

    const saved = (await api.get("projects/"+project.id)).clips.find(clip => clip.id===clipId);
    const timeline = saved.timeline;
    t.equal(timeline.segments.map(s => [s.startSeconds,s.endSeconds,s.playbackSpeed ?? 1]),[[40,44,2],[10,12,1]],"saved segments");
    t.equal(timeline.segments[0].captions.map(c => [c.start,c.end,c.text]),[[CUE.start,CUE.end,CUE.text]],"saved caption cue");
    t.near(timeline.mapping.durationSeconds,TOTAL,.001,"saved timeline duration");
    // The card has no segment count any more: it shows the kind and the mapped duration.
    await t.waitFor(`${card(0)}.querySelector(".candidateMeta span").textContent.trim()==="Story"`,10,"card kind Story");
    t.equal(await t.evaluate(`${card(0)}.querySelector(".durationTag").textContent.trim()`),"0:04.00","card duration");
    t.equal(await t.evaluate(`${card(0)}.querySelector("h3").textContent.trim()`),"Smoke highlight","card title");
  });

  await t.test("approve and export: MP4 is 1080x1920, lasts the timeline and shows the expected source frames", async () => {
    await t.evaluate(`[...${card(0)}.querySelectorAll("button")].find(b => b.textContent.trim()==="Approve").click()`);
    await t.waitFor(`[...${card(0)}.querySelectorAll("button")].some(b => b.textContent.trim()==="Export options")`,15,"clip approved");
    t.equal((await api.get("projects/"+project.id)).clips.find(clip => clip.id===clipId).decision,"approved","stored decision");
    await t.evaluate(`[...${card(0)}.querySelectorAll("button")].find(b => b.textContent.trim()==="Export options").click()`);
    await t.click("Export MP4",".preview button");
    await t.click("Render MP4","dialog button");
    const detail = await waitForExport(project.id,clipId,null,90);
    const exported = detail.clips.find(clip => clip.id===clipId);
    const file = `${API}/api/clips/${clipId}/media?v=${exported.mediaVersion}`;

    const probe = ffprobe(file);
    const video = probe.streams.find(stream => stream.codec_type==="video");
    t.equal([video.width,video.height],[1080,1920],"exported frame size");
    t.near(Number(probe.format.duration),TOTAL,.05,"exported duration");

    // Output 0-2 s is source 40-44 s at 2x, output 2-4 s is source 10-12 s. The burned-in caption covers
    // output 0.5-1.5 s, so the frames are taken outside it.
    for (const [at,second] of [[.25,40],[1.75,43],[3.5,11]])
      t.near(sourceSecondOfLuma(frameLuma(file,at)),second,.4,`source second shown at output ${at} s`);

    // The Studio shows the finished export too.
    await t.waitFor(`Boolean(document.querySelector(".preview video.vertical")) && ${text(".preview .exportMeta")}.includes("1080 × 1920")`,20,"export preview 1080 × 1920");
    const shown = await t.evaluate(`(() => { const v = document.querySelector(".preview video.vertical"); return [v.videoWidth,v.videoHeight,v.duration]; })()`);
    t.equal(shown.slice(0,2),[1080,1920],"export preview size");
    t.near(shown[2],TOTAL,.05,"export preview duration");
  });
});

