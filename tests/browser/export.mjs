// Export integrity: edits and exports are driven through the browser, the rendered MP4s are then decoded with
// ffprobe/ffmpeg and compared with the saved timeline. The generated footage encodes the source second in both
// the picture (flat grey, luma 40+3*second) and the sound (300+20*second Hz).
//
// Assumptions verified against the engine (engine/media.py):
// - "Full frame" (video_filters, mode full-frame) scales the 320x180 picture to 1080x608 and pads it centred, so it
//   occupies rows 656..1264. "Centre crop" (the highlight default) scales to 3413x1920 and crops the middle 1080
//   columns. In both, the driver's frameLuma() window (columns 405..675, rows 840..1080) is unmodified picture.
//   Captions of the default karaoke template sit at the lower safe area (bottom margin 300 px, rows ~1540..1620),
//   outside that window.
// - Story speed changes use `atempo` (render_story), which changes tempo and keeps pitch. A segment at 2x or 0.5x
//   therefore still plays 300+20*sourceSecond Hz, so the tone maps to the source second at any speed.
// - The .ass subtitle file is written to a temporary render folder that is removed after the render. What remains
//   on disk is jobs/<job>/run-*/timeline.json (the plan the render used). Highlight cues there are relative to the
//   cut, which is output time. Story cues there are in source time next to the frame mapping.
import {createHash} from "node:crypto";
import {execFileSync} from "node:child_process";
import {readdirSync, readFileSync} from "node:fs";
import {join} from "node:path";
import {suite, seedProject, api, ffprobe, frameLuma, sourceSecondOfLuma, toneAt, sourceSecondOfTone,
  decodedHash, API, SHIFT, delay} from "./driver.mjs";

const SANDBOX = process.env.CLIPR_TEST_SANDBOX;
const q = JSON.stringify;
const sha = bytes => createHash("sha256").update(bytes).digest("hex");

/** Folder of the finished render behind a clip's mediaVersion (the job id). */
function renderFolder(version) {
  const job = join(SANDBOX,"studio","jobs",version);
  const run = readdirSync(job).find(name => name.startsWith("run-"));
  if (!run) throw Error("No run folder in "+job);
  return join(job,run);
}
const renderedFile = version => join(renderFolder(version),"clip-01.mp4");
const renderedPlan = version => JSON.parse(readFileSync(join(renderFolder(version),"timeline.json"),"utf8")).clips[0];

function streams(file) {
  const info = ffprobe(file,"format=duration:stream=codec_type,width,height,duration,nb_frames,r_frame_rate");
  return {duration:Number(info.format.duration),video:info.streams.filter(s => s.codec_type==="video"),
    audio:info.streams.filter(s => s.codec_type==="audio")};
}

/** Spread of luma in a band of one decoded frame. Burned-in text raises it far above a flat background. */
function bandStats(file, at, top = 1480, height = 200) {
  const raw = execFileSync("ffmpeg",["-nostdin","-v","error","-ss",String(at),"-i",file,"-frames:v","1",
    "-vf",`crop=iw:${height}:0:${top},format=gray`,"-f","rawvideo","-"],{maxBuffer:1<<24});
  let sum = 0, max = 0;
  for (const value of raw) { sum += value; if (value>max) max = value; }
  const mean = sum/raw.length;
  let spread = 0;
  for (const value of raw) spread += (value-mean)**2;
  return {deviation:Math.sqrt(spread/raw.length),max};
}

/** Move an output time so the source moment it shows sits well inside one source second (fraction .25 to .6). */
function settle(output, cut) {
  let source = cut.sourceStartSeconds+(output-cut.outputStartSeconds)*cut.effectiveSpeed;
  const fraction = source-Math.floor(source);
  if (fraction<.25) source = Math.floor(source)+.3;
  else if (fraction>.6) source = Math.floor(source)+.5;
  return {output:cut.outputStartSeconds+(source-cut.sourceStartSeconds)/cut.effectiveSpeed,source};
}

await suite("export", async t => {
  const stamp = Date.now();
  const names = {highlight:"Export highlight "+stamp,theme:"Export theme "+stamp,story:"Export story "+stamp};
  const title = "Export integrity "+stamp;
  const seeded = await seedProject(title,{
    clips:[{title:names.highlight,startSeconds:10,endSeconds:20},{title:names.theme,startSeconds:30,endSeconds:34}],
    stories:[{title:names.story,segments:[
      {startSeconds:25,endSeconds:27,playbackSpeed:.5},
      {startSeconds:40,endSeconds:43},
      {startSeconds:10,endSeconds:14,playbackSpeed:2}]}],
  });
  const project = seeded.id;
  const idOf = name => seeded.clips.find(clip => clip.timeline.title===name).id;
  const ids = {highlight:idOf(names.highlight),theme:idOf(names.theme),story:idOf(names.story)};
  const clipState = async id => (await api.get("projects/"+project)).clips.find(clip => clip.id===id);

  async function until(check, seconds, label) {
    for (let i=0; i<seconds*4; i++) {
      const value = await check();
      if (value) return value;
      await delay(250);
    }
    throw Error("Timed out waiting for: "+label);
  }

  const card = name => `[...document.querySelectorAll('.candidate')].find(c => c.querySelector('h3')?.textContent===${q(name)})`;
  const cardButton = (name,text) => `[...(${card(name)}?.querySelectorAll('button') ?? [])].find(b => b.textContent.trim()===${q(text)})`;
  async function cardClick(name, text) {
    await t.waitFor(`(() => { const b = ${cardButton(name,text)}; return Boolean(b) && !b.disabled; })()`,30,`"${text}" on card ${name}`);
    await t.evaluate(`${cardButton(name,text)}.click()`);
  }
  async function openEditorFor(name) {
    await cardClick(name,"Edit");
    await t.waitFor("Boolean(document.querySelector('.editorPanels'))",20,"editor");
    await t.waitFor("(() => { const v = document.querySelector('.editMonitor video'); return Boolean(v) && v.readyState>=1 && !v.seeking; })()",30,"preview metadata");
  }
  const tab = name => t.click(name,".inspectorTabs [role=tab]");
  const field = async label => {
    const selector = await t.labelled(label);
    t.assert(selector,`No visible field labelled "${label}"`);
    return selector;
  };
  const valueOf = async label => Number(await t.evaluate(`document.querySelector(${q(await field(label))}).value`));

  async function save(id) {
    const before = (await clipState(id)).revision;
    await t.click("Save changes",".editorBar button");
    await t.waitFor("!document.querySelector('.editorPanels')",20,"editor to close after saving");
    return until(async () => { const clip = await clipState(id); return clip.revision>before && clip; },15,"saved revision");
  }
  async function approve(name, id) {
    await cardClick(name,"Approve");
    await until(async () => (await clipState(id)).decision==="approved",15,"approval of "+name);
    await t.waitFor(`(() => { const card = ${cardButton(name,"Undecide")}; return Boolean(card) && !${cardButton(name,"Approve")}; })()`,20,"card to show the approval");
  }
  /** Preview the clip, press the export button, confirm the dialog and wait for the new render. */
  async function exportThroughUi(name, id) {
    const before = await api.get("projects/"+project);
    const previous = before.clips.find(clip => clip.id===id).mediaVersion;
    const known = new Set(before.jobs.map(job => job.id));
    await cardClick(name,"Preview");
    await t.waitFor(`document.querySelector('.preview .sectionHead .hint')?.textContent===${q(name)}`,15,"preview of "+name);
    const button = "document.querySelector('.preview .actions button.primary')";
    await t.waitFor(`(() => { const b = ${button}; return Boolean(b) && !b.disabled; })()`,60,"export button enabled");
    const label = await t.evaluate(`${button}.textContent.trim()`);
    await t.evaluate(`${button}.click()`);
    await t.waitFor("Boolean(document.querySelector('dialog[open]'))",10,"export confirmation");
    const dialogTitle = await t.evaluate("document.querySelector('dialog[open] h2').textContent");
    await t.click("Render MP4","dialog[open] button");
    const detail = await until(async () => {
      const now = await api.get("projects/"+project);
      const failed = now.jobs.find(job => job.kind==="render" && !known.has(job.id) && ["failed","cancelled"].includes(job.state));
      if (failed) throw Error(`Render ${failed.state}: ${failed.detail}`);
      const clip = now.clips.find(entry => entry.id===id);
      return clip.hasMedia && clip.mediaVersion!==previous && now;
    },300,"export of "+name);
    const clip = detail.clips.find(entry => entry.id===id);
    return {label,dialogTitle,previous,version:clip.mediaVersion,clip,file:renderedFile(clip.mediaVersion)};
  }
  async function setTheme(name) {
    await t.clickSelector(`.sidebar .appearance button[aria-label="${name} appearance"]`);
    await t.waitFor(`document.documentElement.classList.contains('dark')===${name==="Dark"}`,10,name+" theme applied");
    await t.waitFor(`document.querySelector('.sidebar .appearance button[aria-label="${name} appearance"]').getAttribute('aria-pressed')==='true'`,10,name+" theme selected");
  }
  const served = async id => {
    const response = await fetch(`${API}/api/clips/${id}/media`);
    if (!response.ok) throw Error("Served media -> "+response.status);
    return Buffer.from(await response.arrayBuffer());
  };

  await t.openProject(title);
  await setTheme("Light");

  // ---------------------------------------------------------------- highlight
  let highlight, highlightExport;
  await t.test("highlight: handle drag, numeric trim, layout and cue are saved by the editor", async () => {
    await openEditorFor(names.highlight);
    await tab("Layout");
    await t.setValue(await field("Layout"),"full-frame");
    await tab("Captions");
    await t.click("Add cue",".inspectorPanel:not([hidden]) button");
    await t.setValue("#cue-text-0","CLIPR EXPORT CUE");
    await t.setValue('input[aria-label="Cue 1 end seconds"]',5);
    await t.setValue('input[aria-label="Cue 1 start seconds"]',3);
    // Drag the end handle left by a fifth of the 10 s track: about two seconds earlier.
    const track = await t.rect(".storyTrack"), handle = await t.rect(".segmentBlock .trimHandle.end");
    t.assert(handle.cy<768 && handle.cx<1366,"End handle is outside the viewport");
    await t.drag({x:handle.cx,y:handle.cy},{x:handle.cx-track.w*.2,y:handle.cy});
    await tab("Video");
    await t.waitFor(`Number(document.querySelector(${q(await field("Source end (s)"))}).value)<20`,5,"end trimmed by the drag");
    const end = await valueOf("Source end (s)");
    t.near(end,18,.1,"Source end after dragging the handle a fifth of the track");
    // Numeric start. The cue stays on its source moment, so it moves one second earlier in the cut.
    await t.setValue(await field("Source start (s)"),11);
    await t.waitFor(`document.querySelector('input[aria-label="Cue 1 start seconds"]').value==="2"`,5,"cue shifted with the start trim");
    t.equal(await t.evaluate(`document.querySelector('input[aria-label="Cue 1 end seconds"]').value`),"4","Cue end after the start trim");
    highlight = (await save(ids.highlight)).timeline;
    t.equal([highlight.startSeconds,highlight.endSeconds],[11,end],"Saved cut");
    t.equal(highlight.framing,{mode:"full-frame"},"Saved layout");
    t.equal(highlight.captions.map(cue => [cue.start,cue.end,cue.text]),[[2,4,"CLIPR EXPORT CUE"]],"Saved cue");
  });

  await t.test("highlight export: duration equals the cut, 1080x1920, one video and one audio stream in step", async () => {
    t.assert(highlight,"The highlight edit was not saved");
    await approve(names.highlight,ids.highlight);
    highlightExport = await exportThroughUi(names.highlight,ids.highlight);
    t.equal(highlightExport.label,"Export MP4","First export button");
    const cut = highlight.endSeconds-highlight.startSeconds;
    const info = streams(highlightExport.file);
    t.near(info.duration,cut,.05,"Container duration");
    t.equal([info.video.length,info.audio.length],[1,1],"Video and audio stream counts");
    t.equal([info.video[0].width,info.video[0].height],[1080,1920],"Resolution");
    t.near(Number(info.video[0].duration),cut,.05,"Video stream duration");
    t.near(Number(info.audio[0].duration),Number(info.video[0].duration),.1,"Audio against video stream duration");
    t.equal(Number(info.video[0].nb_frames),Math.round(cut*30),"Frame count at 30 fps");
    t.equal(sha(await served(ids.highlight)),sha(readFileSync(highlightExport.file)),"Served media is the rendered file");
  });

  await t.test("highlight export: frames and tone at start, middle and end decode to the cut's source seconds", async () => {
    t.assert(highlightExport,"No highlight export to inspect");
    const cut = {sourceStartSeconds:highlight.startSeconds,outputStartSeconds:0,effectiveSpeed:1};
    const length = highlight.endSeconds-highlight.startSeconds;
    for (const wanted of [.5,length/2,length-.5]) {
      const {output,source} = settle(wanted,cut);
      t.assert(Math.abs(output-wanted)<=.5 && output>0 && output<length-.25,`Sample ${output} left the cut`);
      t.near(sourceSecondOfLuma(frameLuma(highlightExport.file,output)),Math.floor(source),.5,`Picture source second at output ${output.toFixed(2)}`);
      t.near(sourceSecondOfTone(toneAt(highlightExport.file,output)),Math.floor(source),.6,`Tone source second at output ${output.toFixed(2)}`);
    }
  });

  await t.test("highlight export: the edited cue is rendered at its output time and burned into the picture", async () => {
    t.assert(highlightExport,"No highlight export to inspect");
    const plan = renderedPlan(highlightExport.version);
    t.equal(plan.captions.map(cue => [cue.start,cue.end,cue.text]),[[2,4,"CLIPR EXPORT CUE"]],"Cue in the plan the render used");
    t.equal([plan.startSeconds,plan.endSeconds],[highlight.startSeconds,highlight.endSeconds],"Cut in the plan the render used");
    for (const [at,shown] of [[1.8,false],[2.2,true],[3,true],[3.8,true],[4.2,false]]) {
      const band = bandStats(highlightExport.file,at);
      if (shown) t.assert(band.deviation>8 && band.max>180,`Caption text missing at ${at} s (deviation ${band.deviation.toFixed(2)}, max ${band.max})`);
      else t.assert(band.deviation<3,`Caption text shown outside its cue at ${at} s (deviation ${band.deviation.toFixed(2)}, max ${band.max})`);
    }
  });

  // ---------------------------------------------------------------- story
  let story, storyExport;
  const cutOf = id => story.mapping.segments.find(cut => cut.id===id);
  await t.test("story: drag reorder, handle trim and a cue are saved with the server mapping", async () => {
    await openEditorFor(names.story);
    const rail = () => t.evaluate("[...document.querySelectorAll('.storySegments li small:first-of-type')].map(e => e.textContent)");
    t.equal(await rail(),["Source 0:25.00–0:27.00","Source 0:40.00–0:43.00","Source 0:10.00–0:14.00"],"Seeded order");
    // Drag the first block onto the last one.
    const first = await t.rect(".storyTrack .segmentBlock:nth-child(1) .segmentBody");
    const last = await t.rect(".storyTrack .segmentBlock:nth-child(3) .segmentBody");
    t.assert(first.cy<768,"Segment track is outside the viewport");
    await t.drag({x:first.cx,y:first.cy},{x:last.cx,y:last.cy});
    await t.waitFor("document.querySelector('.storySegments li small').textContent==='Source 0:40.00–0:43.00'",5,"reordered rail");
    t.equal(await rail(),["Source 0:40.00–0:43.00","Source 0:10.00–0:14.00","Source 0:25.00–0:27.00"],"Order after the drag");
    // Trim one second off the end of the block that is now first, on its handle.
    await t.focus(".storyTrack .segmentBlock:nth-child(1) .trimHandle.end");
    await t.key("ArrowLeft",{vk:37,modifiers:SHIFT});
    await t.waitFor("document.querySelector('.storySegments li small').textContent==='Source 0:40.00–0:42.00'",5,"trimmed rail");
    await t.blur();
    // A cue on the half-speed segment, in source time.
    await t.clickSelector(".storySegments li:nth-child(3) button");
    await tab("Captions");
    await t.click("Add cue",".inspectorPanel:not([hidden]) button");
    await t.setValue("#cue-text-0","CLIPR STORY CUE");
    await t.setValue('input[aria-label="Cue 1 end seconds"]',26.5);
    await t.setValue('input[aria-label="Cue 1 start seconds"]',25.5);
    await t.waitFor("document.querySelector('.timelinePanel h2 small').textContent==='8.00 s output'",10,"8 s total after the edits");
    story = (await save(ids.story)).timeline;
    t.equal(story.segments.map(item => [item.id,item.startSeconds,item.endSeconds,item.playbackSpeed ?? 1]),
      [["segment-2",40,42,1],["segment-3",10,14,2],["segment-1",25,27,.5]],"Saved segments");
    t.equal(story.segments[2].captions.map(cue => [cue.start,cue.end,cue.text]),[[25.5,26.5,"CLIPR STORY CUE"]],"Saved cue");
    t.equal(story.mapping.segments.map(cut => [cut.id,cut.outputStartSeconds,cut.outputEndSeconds,cut.effectiveSpeed]),
      [["segment-2",0,2,1],["segment-3",2,4,2],["segment-1",4,8,.5]],"Saved mapping");
    t.equal(story.mapping.durationSeconds,8,"Mapped duration");
  });

  await t.test("story export: total duration equals the saved mapping, streams agree", async () => {
    t.assert(story,"The story edit was not saved");
    await approve(names.story,ids.story);
    storyExport = await exportThroughUi(names.story,ids.story);
    const info = streams(storyExport.file);
    t.near(info.duration,story.mapping.durationSeconds,.05,"Container duration against mapping.durationSeconds");
    t.equal([info.video.length,info.audio.length],[1,1],"Video and audio stream counts");
    t.equal([info.video[0].width,info.video[0].height],[1080,1920],"Resolution");
    t.equal(Number(info.video[0].nb_frames),story.mapping.frames,"Frame count against mapping.frames");
    t.near(Number(info.audio[0].duration),Number(info.video[0].duration),.1,"Audio against video stream duration");
  });

  await t.test("story export: a frame and the tone inside each segment map to its source at 1x, 2x and 0.5x", async () => {
    t.assert(storyExport,"No story export to inspect");
    for (const cut of story.mapping.segments) {
      for (const fraction of [.3,.7]) {
        const {output,source} = settle(cut.outputStartSeconds+cut.durationSeconds*fraction,cut);
        t.assert(output>cut.outputStartSeconds && output<cut.outputEndSeconds-.2,`Sample ${output} left ${cut.id}`);
        const label = `${cut.id} (${cut.effectiveSpeed}x) at output ${output.toFixed(2)}`;
        t.near(sourceSecondOfLuma(frameLuma(storyExport.file,output)),Math.floor(source),.6,"Picture source second, "+label);
        // The listening window covers at most 0.3 s of source so it stays inside one source second.
        const window = Math.min(.2,.3/cut.effectiveSpeed);
        t.near(sourceSecondOfTone(toneAt(storyExport.file,output,window)),Math.floor(source),.6,"Tone source second, "+label);
      }
    }
  });

  await t.test("story export: frames and tone either side of each cut belong to the right segment", async () => {
    t.assert(storyExport,"No story export to inspect");
    const cuts = story.mapping.segments;
    const sourceAt = (cut,output) => cut.sourceStartSeconds+(output-cut.outputStartSeconds)*cut.effectiveSpeed;
    for (let i=0; i+1<cuts.length; i++) {
      const before = cuts[i], after = cuts[i+1], boundary = before.outputEndSeconds;
      // One frame either way must not change the answer, or the sample could not tell the segments apart.
      for (const [cut,at] of [[before,boundary-.1],[after,boundary+.1]])
        t.equal(Math.floor(sourceAt(cut,at-1/30)),Math.floor(sourceAt(cut,at+1/30)),`Boundary sample at ${at} is ambiguous`);
      t.near(sourceSecondOfLuma(frameLuma(storyExport.file,boundary-.1)),Math.floor(sourceAt(before,boundary-.1)),.5,
        `Picture 0.1 s before the cut at ${boundary} s (${before.id})`);
      t.near(sourceSecondOfLuma(frameLuma(storyExport.file,boundary+.1)),Math.floor(sourceAt(after,boundary+.1)),.5,
        `Picture 0.1 s after the cut at ${boundary} s (${after.id})`);
      t.near(sourceSecondOfTone(toneAt(storyExport.file,boundary-.25,.15)),Math.floor(sourceAt(before,boundary-.2)),.6,
        `Tone just before the cut at ${boundary} s (${before.id})`);
      t.near(sourceSecondOfTone(toneAt(storyExport.file,boundary+.05,.15)),Math.floor(sourceAt(after,boundary+.1)),.6,
        `Tone just after the cut at ${boundary} s (${after.id})`);
    }
  });

  await t.test("story export: the source-timed cue appears at its mapped output time on the half-speed segment", async () => {
    t.assert(storyExport,"No story export to inspect");
    const saved = cutOf("segment-1");
    const expected = [25.5,26.5].map(source => saved.outputStartSeconds+(source-saved.sourceStartSeconds)/saved.effectiveSpeed);
    t.equal(expected,[5,7],"Cue window in output time from the saved mapping");
    const plan = renderedPlan(storyExport.version);
    const segment = plan.segments.find(item => item.id==="segment-1");
    const used = plan.mapping.segments.find(cut => cut.id==="segment-1");
    t.equal(segment.captions.map(cue => [cue.start,cue.end,cue.text]),[[25.5,26.5,"CLIPR STORY CUE"]],"Cue in the plan the render used");
    t.equal(segment.captions.flatMap(cue => [cue.start,cue.end]).map(source =>
      used.outputStartSeconds+(source-used.sourceStartSeconds)/used.effectiveSpeed),expected,"Cue window from the render's own mapping");
    for (const [at,shown] of [[4.8,false],[5.2,true],[6,true],[6.8,true],[7.2,false],[1,false],[3,false]]) {
      const band = bandStats(storyExport.file,at);
      if (shown) t.assert(band.deviation>8 && band.max>180,`Caption text missing at ${at} s (deviation ${band.deviation.toFixed(2)}, max ${band.max})`);
      else t.assert(band.deviation<3,`Caption text shown outside its cue at ${at} s (deviation ${band.deviation.toFixed(2)}, max ${band.max})`);
    }
  });

  // ---------------------------------------------------------------- theme
  await t.test("theme: Light and Dark exports of the same unchanged timeline decode identically", async () => {
    t.equal(await t.evaluate("[document.documentElement.classList.contains('dark'),localStorage.getItem('clipr-appearance')]"),
      [false,"light"],"Light theme active");
    await approve(names.theme,ids.theme);
    const light = await exportThroughUi(names.theme,ids.theme);
    await setTheme("Dark");
    t.equal(await t.evaluate("[document.documentElement.classList.contains('dark'),localStorage.getItem('clipr-appearance')]"),
      [true,"dark"],"Dark theme active");
    const dark = await exportThroughUi(names.theme,ids.theme);
    t.equal([dark.label,dark.dialogTitle],["Re-export MP4","Re-export this clip?"],"Re-export offered for an unchanged approved clip");
    t.assert(dark.version!==light.version,"Re-export produced no new media version");
    t.equal(dark.clip.timeline,light.clip.timeline,"Timeline unchanged between the exports");
    t.equal(dark.clip.revision,light.clip.revision,"Revision unchanged between the exports");
    t.equal(decodedHash(dark.file,"video"),decodedHash(light.file,"video"),"Decoded video hash, Dark against Light");
    t.equal(decodedHash(dark.file,"audio"),decodedHash(light.file,"audio"),"Decoded audio hash, Dark against Light");
    // Default "Centre crop" layout: the frame centre is still the unmodified picture.
    t.near(sourceSecondOfLuma(frameLuma(dark.file,1.4)),31,.5,"Picture source second at 1.4 s");
    t.near(streams(dark.file).duration,4,.05,"Container duration");
    await setTheme("Light");
  });

  // ---------------------------------------------------------------- re-export after an edit
  await t.test("re-export after an edit serves new media with the new duration", async () => {
    t.assert(highlightExport,"No first highlight export");
    await openEditorFor(names.highlight);
    await t.focus(".storyTrack .segmentBlock .trimHandle.start");
    await t.key("ArrowRight",{vk:39,modifiers:SHIFT});
    await t.key("ArrowRight",{vk:39,modifiers:SHIFT});
    await tab("Video");
    await t.waitFor(`document.querySelector(${q(await field("Source start (s)"))}).value==="13"`,5,"start trimmed to 13 s");
    await t.blur();
    const saved = await save(ids.highlight);
    t.equal([saved.timeline.startSeconds,saved.decision,saved.hasMedia,saved.mediaVersion],[13,"approved",false,null],"Edit withdraws the old export");
    t.equal((await fetch(`${API}/api/clips/${ids.highlight}/media`)).status,404,"Old media no longer served after the edit");
    const again = await exportThroughUi(names.highlight,ids.highlight);
    t.equal(again.label,"Re-export MP4","Export button after an earlier export");
    t.assert(again.version!==highlightExport.version,"mediaVersion did not change");
    const length = saved.timeline.endSeconds-13;
    const bytes = await served(ids.highlight);
    t.equal(sha(bytes),sha(readFileSync(again.file)),"Served media is the new render");
    t.assert(sha(bytes)!==sha(readFileSync(highlightExport.file)),"Served media is still the earlier render");
    t.near(streams(again.file).duration,length,.05,"New duration");
    t.near(sourceSecondOfLuma(frameLuma(again.file,.3)),13,.5,"New first source second");
    // The cue stayed on its source moment: 13..15 s of source is now 0..2 s of output.
    t.equal(renderedPlan(again.version).captions.map(cue => [cue.start,cue.end]),[[0,2]],"Cue follows the new start in the render plan");
    await t.waitFor(`${card(names.highlight)}?.querySelector('video')?.src.endsWith(${q("v="+again.version)})`,20,"card plays the new media version");
  });

  // CAP-008. The sandbox has no subtitle file and no speech model, so an export of a clip without cues has no captions.
  await t.test("no captions: the preview says a clip will export without captions, and not for a clip with its own cues", async () => {
    t.equal((await api.get("projects/"+project)).captions.source,"none","Caption source of the sandbox project");
    const notice = `document.querySelector('.preview [data-caption-notice]')?.textContent ?? ""`;
    await cardClick(names.theme,"Preview");
    await t.waitFor(`document.querySelector('.preview .sectionHead .hint')?.textContent===${q(names.theme)}`,15,"preview of the clip without cues");
    t.assert((await t.evaluate(notice)).includes("no captions"),"The preview does not say the export will have no captions");
    await cardClick(names.highlight,"Preview");
    await t.waitFor(`document.querySelector('.preview .sectionHead .hint')?.textContent===${q(names.highlight)}`,15,"preview of the clip with a cue");
    t.equal(await t.evaluate(notice),"","Notice on a clip that has its own cue");
  });

  // AUD-003. A project made with the default settings normalises its clips. One made for the source level does not.
  await t.test("audio: a default project starts its clips normalised, and the preview says which level an export will have", async () => {
    const audio = `document.querySelector('.preview [data-audio-notice]')?.getAttribute('data-audio-notice') ?? ""`;
    await cardClick(names.highlight,"Preview");
    await t.waitFor(`document.querySelector('.preview .sectionHead .hint')?.textContent===${q(names.highlight)}`,15,"preview of a source-level clip");
    t.equal(await t.evaluate(audio),"original","Notice on a clip of a project set to the source level");
    const levelled = await seedProject("Audio default "+Date.now(),{clips:[{title:"Levelled clip",startSeconds:5,endSeconds:12}],
      stories:[{title:"Levelled story",segments:[{startSeconds:2,endSeconds:5},{startSeconds:20,endSeconds:24}]}],config:{}});
    t.equal(levelled.config.audio,"normalised","Audio setting of a project made with default settings");
    t.equal(levelled.clips.map(clip => "segments" in clip.timeline ? clip.timeline.segments.map(s => s.normaliseAudio) : clip.timeline.normaliseAudio),
      [true,[true,true]],"New clips of a default project");
  });
});
