// Captions and preview: cue shifting with the cut start, preview / caption track / saved timeline / export agreement,
// cue navigation, current-cue marking, re-export freshness and theme switching inside the editor.
import {execFileSync} from "node:child_process";
import {existsSync, readdirSync, readFileSync, statSync} from "node:fs";
import {join} from "node:path";
import {suite, seedProject, api, waitForExport, ffprobe, frameLuma, sourceSecondOfLuma, API, SHIFT} from "./driver.mjs";

const q = JSON.stringify;
const SANDBOX = process.env.CLIPR_TEST_SANDBOX;
const OUTSIDE = "Outside the current cut. It is not exported.";

/** What the engine wrote next to the rendered file: the timeline it rendered and its measurements.
 *  (The .ass subtitle file itself lives in a temporary folder the engine deletes, so it cannot be read.) */
function jobOutput(job) {
  const folder = join(SANDBOX,"studio","jobs",job);
  const run = readdirSync(folder).map(name => join(folder,name)).find(path => statSync(path).isDirectory() && existsSync(join(path,"clip-01.mp4")));
  if (!run) throw Error("No run-*/clip-01.mp4 in "+folder);
  const read = path => JSON.parse(readFileSync(path,"utf8"));
  return {queued:read(join(folder,"timeline.json")).clips[0],rendered:read(join(run,"timeline.json")).clips[0],
    report:read(join(run,"report.json")).renders[0]};
}
const plain = list => list.map(cue => ({start:cue.start,end:cue.end,text:cue.text}));
/** Spread (standard deviation) of luma over a whole decoded frame. The fixture is flat grey, so burned-in text raises it. */
function frameSpread(target, at) {
  const raw = execFileSync("ffmpeg",["-nostdin","-v","error","-ss",String(at),"-i",target,"-frames:v","1",
    "-vf","scale=135:240,format=gray","-f","rawvideo","-"],{maxBuffer:1<<22});
  const mean = raw.reduce((sum,value) => sum+value,0)/raw.length;
  return Math.sqrt(raw.reduce((sum,value) => sum+(value-mean)**2,0)/raw.length);
}

await suite("captions", async t => {
  const stamp = Date.now();
  const title = "Captions "+stamp;
  const project = await seedProject(title,{
    clips:[{title:"Cap A "+stamp,startSeconds:10,endSeconds:22},{title:"Cap B "+stamp,startSeconds:30,endSeconds:58},
      {title:"Cap C "+stamp,startSeconds:22.34,endSeconds:29.9}],
    stories:[{title:"Cap Story "+stamp,segments:[{startSeconds:20,endSeconds:26},{startSeconds:40,endSeconds:46}]}]});
  const [clipA,clipB,clipC,story] = project.clips;
  const clipOf = async id => (await api.get("projects/"+project.id)).clips.find(clip => clip.id===id);

  // ---- page helpers -------------------------------------------------------------------------------------------
  const PRE = `const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
    const field = label => $$('.inspector label').find(l => l.textContent.trim().startsWith(label))?.querySelector('input,select,textarea');
    const setNative = (el,value) => { const proto = el.tagName==="TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(proto,"value").set.call(el,String(value)); el.dispatchEvent(new Event("input",{bubbles:true})); };
    const clockSeconds = text => { const [m,s] = text.split(":"); return Number(m)*60+Number(s); };`;
  const ev = body => t.evaluate(`(() => { ${PRE} ${body} })()`);
  const until = (body, label, seconds = 15) => t.waitFor(`(() => { ${PRE} ${body} })()`,seconds,label);
  const tab = name => t.click(name,".inspectorTabs [role=tab]");
  const setField = (label, value) => ev(`setNative(field(${q(label)}),${q(value)});`);
  const getField = label => ev(`return Number(field(${q(label)}).value);`);
  const setCue = (index, key, value) => ev(key==="text" ? `setNative($('#cue-text-${index}'),${q(value)});` :
    `setNative($('input[aria-label="Cue ${index+1} ${key} seconds"]'),${q(value)});`);
  const cues = () => ev(`return $$('.inspector .cue').map((c,i) => ({
    start:Number(c.querySelector('input[aria-label$="start seconds"]').value),end:Number(c.querySelector('input[aria-label$="end seconds"]').value),
    text:c.querySelector('textarea').value,current:c.hasAttribute('data-current'),outside:c.hasAttribute('data-outside'),
    hint:c.querySelector('p.hint')?.textContent ?? ""}));`);
  const track = () => ev(`return $$('.captionTrack i').map(i => ({left:parseFloat(i.style.left),width:parseFloat(i.style.width),title:i.title}));`);
  const state = () => ev(`const v = $('.editMonitor video'); const r = $('.timeReadout').textContent.match(/Output (\\S+) · Source (\\S+)/);
    return {output:clockSeconds(r[1]),source:clockSeconds(r[2]),video:v ? v.currentTime : null,seeking:v ? v.seeking : null,
      caption:$('.editMonitor .sourceCaption:not(.sourceOverlay)')?.textContent ?? null,
      nav:$('.inspector .cueNav span')?.textContent ?? null,
      previous:$$('.inspector .cueNav button').find(b => b.textContent==='Previous cue')?.disabled ?? null,
      next:$$('.inspector .cueNav button').find(b => b.textContent==='Next cue')?.disabled ?? null,
      current:$$('.inspector .cue').map((c,i) => c.hasAttribute('data-current') ? i : -1).filter(i => i>=0)};`);
  /** Move the playhead with the timeline slider and wait until the preview has landed on that output time. */
  async function scrub(time) {
    await ev(`setNative($('input[aria-label="Timeline playhead"]'),${q(time)});`);
    await until(`const v = $('.editMonitor video'); const r = $('.timeReadout').textContent.match(/Output (\\S+) ·/);
      return !v.seeking && v.readyState>=2 && Math.abs(clockSeconds(r[1])-${time})<=.011;`,`playhead at ${time}`);
    return state();
  }
  const settled = label => until(`const v = $('.editMonitor video'); return Boolean(v) && !v.seeking && v.readyState>=2;`,label || "preview settled");
  async function addCues(list) {
    for (let i=0; i<list.length; i++) {
      const before = (await cues()).length;
      await t.click("Add cue",".inspector button");
      await until(`return $$('.inspector .cue').length===${before+1};`,"cue added");
    }
    const offset = (await cues()).length-list.length;
    // Later cues first, so a cue never has to pass through its neighbour's times.
    for (let i=list.length-1; i>=0; i--) {
      await setCue(offset+i,"end",list[i].end);
      await setCue(offset+i,"start",list[i].start);
      await setCue(offset+i,"text",list[i].text);
    }
  }
  async function openClip(index) {
    await t.openProject(title);
    await t.openEditor(index);
    await settled();
  }
  async function save() {
    await t.click("Save changes",".editorBar button");
    await t.waitFor("!document.querySelector('.editorPanels') && Boolean(document.querySelector('.candidate'))",20,"saved and back on the clip list");
  }
  const card = index => `document.querySelectorAll('.candidate')[${index}]`;
  const cardButton = (index, text) => `[...${card(index)}.querySelectorAll('button')].find(b => b.textContent.trim()===${q(text)})`;
  async function exportFromPreview(index, clip, label, dialogTitle) {
    const previous = (await clipOf(clip)).mediaVersion;
    await t.waitFor(`(() => { const b = document.querySelector('.preview .actions button.primary'); return b && !b.disabled && b.textContent.trim()===${q(label)}; })()`,20,`"${label}" enabled`);
    await t.evaluate("document.querySelector('.preview .actions button.primary').click()");
    await t.waitFor(`document.querySelector('dialog[open] h2')?.textContent===${q(dialogTitle)}`,10,`dialog "${dialogTitle}"`);
    await t.evaluate("[...document.querySelectorAll('dialog[open] button')].find(b => b.textContent.trim()==='Render MP4').click()");
    return previous;
  }
  const exported = clip => `${API}/api/clips/${clip}/media`;
  /** Cue list must still describe the same source moments: cut start + cue time is constant. */
  function sameMoments(list, start, moments, label) {
    t.equal(list.length,moments.length,label+": cue count");
    list.forEach((cue,i) => {
      t.near(start+cue.start,moments[i][0],.0015,`${label}: cue ${i+1} start as source time`);
      t.near(start+cue.end,moments[i][1],.0015,`${label}: cue ${i+1} end as source time`);
    });
  }

  // Cut A is 10–22. The cues below sit on source seconds 11–13, 14–16 and 18–20.
  const moments = [[11,13],[14,16],[18,20]];

  await t.test("highlight cues shift with the cut start (field, trim-handle drag, handle keys) and undo restores them", async () => {
    await openClip(0);
    await tab("Captions");
    t.assert(await ev(`return $('.inspector .inspectorPanel:not([hidden])').textContent.includes('No editable cues');`),"A fresh highlight should have no cues");
    await addCues([{start:1,end:3,text:"ALPHA"},{start:4,end:6,text:"BRAVO"},{start:8,end:10,text:"CHARLIE"}]);
    t.equal((await cues()).map(c => [c.start,c.end,c.text]),[[1,3,"ALPHA"],[4,6,"BRAVO"],[8,10,"CHARLIE"]],"cues as entered");
    t.equal((await track()).map(b => [Math.round(b.left*100)/100,Math.round(b.width*100)/100]),[[8.33,16.67],[33.33,16.67],[66.67,16.67]],"caption track before trimming");

    // Field: 10 -> 12. Read straight after the input event: the shift must be in the same update.
    await setField("Source start (s)",12);
    let list = await cues();
    t.equal(list.map(c => [c.start,c.end]),[[-1,1],[2,4],[6,8]],"cues after Source start 10 -> 12");
    t.assert(list.every(c => !c.outside && !c.hint),"A cue that still overlaps the cut is not flagged");
    t.equal((await track()).map(b => [b.left,b.width,b.title]),[[0,10,"ALPHA"],[20,20,"BRAVO"],[60,20,"CHARLIE"]],"caption track after the field edit (first cue clipped at 0)");

    // Trim-handle drag, checked while the button is still down and again after release.
    const handle = await t.rect(".timelinePanel .trimHandle.start"), lane = await t.rect(".timelinePanel .storyTrack");
    const from = {x:handle.cx,y:handle.cy}, dx = Math.round(lane.w*.08);
    await t.send("Input.dispatchMouseEvent",{type:"mouseMoved",x:from.x,y:from.y});
    await t.send("Input.dispatchMouseEvent",{type:"mousePressed",x:from.x,y:from.y,button:"left",clickCount:1});
    for (let i=1; i<=10; i++) await t.send("Input.dispatchMouseEvent",{type:"mouseMoved",x:from.x+dx*i/10,y:from.y,button:"left",buttons:1});
    await until(`return Number(field("Source start (s)").value)>12.5 && !$('.editMonitor video').seeking;`,"start moved by the drag");
    const during = await getField("Source start (s)");
    t.near(during,12+dx/lane.w*10,.06,"start while dragging (pixels to seconds at the scale the drag began with)");
    sameMoments(await cues(),during,moments,"during the drag");
    await t.send("Input.dispatchMouseEvent",{type:"mouseReleased",x:from.x+dx,y:from.y,button:"left",clickCount:1});
    const dragged = await getField("Source start (s)");
    t.equal(dragged,during,"start after release");
    sameMoments(await cues(),dragged,moments,"after the drag");
    const span = 22-dragged;
    const blocks = await track();
    t.equal(blocks.length,3,"caption blocks after the drag");
    (await cues()).forEach((cue,i) => {
      t.near(blocks[i].left,100*Math.max(0,cue.start)/span,.02,`block ${i+1} left after the drag`);
      t.near(blocks[i].width,100*(Math.min(span,cue.end)-Math.max(0,cue.start))/span,.02,`block ${i+1} width after the drag`);
    });

    // Handle keys: 0.1 s, Shift 1 s.
    await t.evaluate("document.querySelector('.timelinePanel .trimHandle.start').focus()");
    await t.key("ArrowRight",{vk:39});
    t.near(await getField("Source start (s)"),dragged+.1,.0051,"ArrowRight on the start handle");
    await t.key("ArrowLeft",{vk:37,modifiers:SHIFT});
    const keyed = await getField("Source start (s)");
    t.near(keyed,dragged+.1-1,.0051,"Shift+ArrowLeft on the start handle");
    sameMoments(await cues(),keyed,moments,"after handle keys");
    await t.blur();

    // Undo walks back through the start edits and the cues follow every step.
    t.assert(await ev(`return !$('[aria-label=Undo]').disabled;`),"Undo should be available");
    await t.clickSelector("[aria-label=Undo]");
    sameMoments(await cues(),await getField("Source start (s)"),moments,"after one undo");
    for (let i=0; i<6 && await getField("Source start (s)")!==10; i++) await t.clickSelector("[aria-label=Undo]");
    t.equal(await getField("Source start (s)"),10,"undo returns to the original start");
    t.equal((await cues()).map(c => [c.start,c.end,c.text]),[[1,3,"ALPHA"],[4,6,"BRAVO"],[8,10,"CHARLIE"]],"cues after undoing every start edit");
    t.assert(await ev(`return !$('[aria-label=Redo]').disabled;`),"Redo should be available after undo");
  });

  await t.test("cues outside the cut are flagged, hidden from track and preview, and not saved", async () => {
    // Start 10 -> 15: ALPHA (11–13) is before the cut, BRAVO (14–16) straddles the start, CHARLIE (18–20) is inside.
    await setField("Source start (s)",15);
    let list = await cues();
    t.equal(list.map(c => [c.start,c.end]),[[-4,-2],[-1,1],[3,5]],"cues after Source start 10 -> 15");
    t.equal(list.map(c => c.outside),[true,false,false],"only the cue before the cut is flagged");
    t.equal(list.map(c => c.hint),[OUTSIDE,"",""],"outside hint");
    const inCut = await track();
    t.equal(inCut.map(b => b.title),["BRAVO","CHARLIE"],"caption track shows only the cues inside the cut");
    t.near(inCut[0].left,0,.001,"BRAVO block starts at the cut start"); t.near(inCut[0].width,100/7,.01,"BRAVO block is clipped to 1 s of 7");
    t.near(inCut[1].left,300/7,.01,"CHARLIE block left"); t.near(inCut[1].width,200/7,.01,"CHARLIE block width");
    let now = await scrub(.5);
    t.equal(now.caption,"BRAVO","preview caption at 0.5 s is the straddling cue, not the one before the cut");

    // End 22 -> 17.5: CHARLIE now starts after the cut.
    await setField("Source end (s)",17.5);
    list = await cues();
    t.equal(list.map(c => [c.start,c.end]),[[-4,-2],[-1,1],[3,5]],"moving the end does not shift cues");
    t.equal(list.map(c => c.outside),[true,false,true],"cue after the cut is flagged too");
    t.equal(list[2].hint,OUTSIDE,"outside hint on the cue after the cut");
    t.equal((await track()).map(b => b.title),["BRAVO"],"caption track with both outer cues outside");
    await setField("Source end (s)",22);
    t.equal((await cues()).map(c => c.outside),[true,false,false],"flag clears when the cut covers the cue again");

    await save();
    const saved = (await clipOf(clipA.id)).timeline;
    t.equal([saved.startSeconds,saved.endSeconds],[15,22],"saved cut");
    t.equal(saved.captions,[{start:0,end:1,text:"BRAVO"},{start:3,end:5,text:"CHARLIE"}],"saved cues: outside cue dropped, straddling cue clipped to the cut");
  });

  // Expected state for the export: cut 14.7–22 (7.3 s) with cues at 0.3–1.3, 3.3–5.3 and 5.8–6.8.
  const exportCues = [{start:.3,end:1.3,text:"BRAVO"},{start:3.3,end:5.3,text:"CHARLIE"},{start:5.8,end:6.8,text:"DELTA"}];
  let firstVersion = null;

  await t.test("preview caption, caption track, cue list and saved timeline agree on cue timing", async () => {
    await openClip(0);
    await tab("Captions");
    t.equal((await cues()).map(c => [c.start,c.end,c.text]),[[0,1,"BRAVO"],[3,5,"CHARLIE"]],"reopened editor shows the saved cues");
    await addCues([{start:5.5,end:6.5,text:"DELTA"}]);
    await setField("Source start (s)",14.7);
    t.equal((await cues()).map(c => ({start:c.start,end:c.end,text:c.text})),exportCues,"cues after moving the start 15 -> 14.7");
    await save();
    const saved = (await clipOf(clipA.id)).timeline;
    t.equal([saved.startSeconds,saved.endSeconds,saved.captions],[14.7,22,exportCues],"saved timeline");

    await openClip(0);
    await tab("Captions");
    const span = 7.3;
    const blocks = await track();
    t.equal(blocks.length,3,"caption blocks");
    for (const [i,cue] of exportCues.entries()) {
      t.near(blocks[i].left,100*cue.start/span,.01,`track block ${i+1} left`);
      t.near(blocks[i].width,100*(cue.end-cue.start)/span,.01,`track block ${i+1} width`);
      t.equal(blocks[i].title,cue.text,`track block ${i+1} text`);
      for (const [at,label] of [[cue.start+.05,"just after its start"],[(cue.start+cue.end)/2,"mid"],[cue.end-.05,"just before its end"]]) {
        const now = await scrub(at);
        t.near(now.video,saved.startSeconds+at,.011,`video time for output ${at}`);
        t.near(now.source,saved.startSeconds+at,.011,`source readout for output ${at}`);
        t.equal(now.caption,cue.text,`preview caption ${label} of cue ${i+1} (output ${at.toFixed(2)})`);
        t.equal(now.current,[i],`current cue ${label} of cue ${i+1}`);
        const playhead = await ev(`return parseFloat($('.rulerPlayhead').style.left);`);
        t.assert(playhead>=blocks[i].left-.01 && playhead<=blocks[i].left+blocks[i].width+.01,
          `playhead marker (${playhead}%) should be inside track block ${i+1} (${blocks[i].left}%+${blocks[i].width}%)`);
      }
    }
    for (const at of [.1,2.3,5.55,7.1]) {
      const now = await scrub(at);
      t.equal(now.caption,null,`no preview caption in the gap at output ${at}`);
      t.equal(now.current,[],`no current cue in the gap at output ${at}`);
      const playhead = await ev(`return parseFloat($('.rulerPlayhead').style.left);`);
      t.assert(!blocks.some(b => playhead>b.left+.01 && playhead<b.left+b.width-.01),`playhead marker (${playhead}%) should be outside every track block at ${at}`);
    }
    await t.click("Back to clips");
    await t.waitFor("!document.querySelector('.editorPanels')",10,"left the editor");
  });

  await t.test("export: duration matches the cut, picture starts on the cut, rendered timeline.json/report.json and burned-in caption timing match the saved cues", async () => {
    await t.openProject(title);
    await t.evaluate(`${cardButton(0,"Approve")}.click()`);
    await t.waitFor(`${cardButton(0,"Approve")}.disabled && ${card(0)}.textContent.includes('Approved')`,15,"clip approved");
    t.equal((await clipOf(clipA.id)).decision,"approved","decision in the API");
    await t.evaluate(`${cardButton(0,"Preview")}.click()`);
    await t.waitFor("Boolean(document.querySelector('.preview'))",10,"preview panel");
    t.equal(await t.evaluate("document.querySelector('.preview h2').textContent"),"Clip preview","preview heading before any export");
    await exportFromPreview(0,clipA.id,"Export MP4","Export this clip?");
    const detail = await waitForExport(project.id,clipA.id,null,240);
    const clip = detail.clips.find(item => item.id===clipA.id);
    firstVersion = clip.mediaVersion;
    t.equal(clip.timeline.captions,exportCues,"timeline after export");

    const probe = ffprobe(exported(clipA.id));
    t.near(Number(probe.format.duration),7.3,.08,"exported duration");
    t.near(sourceSecondOfLuma(frameLuma(exported(clipA.id),.1)),14,.4,"first exported frames come from source second 14 (cut starts at 14.7)");
    t.near(sourceSecondOfLuma(frameLuma(exported(clipA.id),.6)),15,.4,"output 0.6 s shows source second 15");
    t.near(sourceSecondOfLuma(frameLuma(exported(clipA.id),7.0)),21,.4,"output 7.0 s shows source second 21");

    // The timeline the worker queued and the one the engine reports having rendered.
    const job = jobOutput(firstVersion);
    t.equal([job.rendered.startSeconds,job.rendered.endSeconds],[14.7,22],"cut in the engine's rendered timeline.json");
    t.equal(plain(job.rendered.captions),exportCues,"cues in the engine's rendered timeline.json (ALPHA was outside the cut)");
    t.equal(plain(job.queued.captions),exportCues,"cues in the queued timeline.json");
    t.equal([job.report.frameCount,job.report.videoDurationSeconds],[219,7.3],"report.json frame count and duration (7.3 s at 30 fps)");

    // Burned-in text: the fixture frame is flat grey, so a frame inside a cue has far more luma spread than one in a gap.
    const inside = [.8,4.3,6.3].map(at => frameSpread(exported(clipA.id),at));
    const outside = [.1,2.3,5.55,7.1].map(at => frameSpread(exported(clipA.id),at));
    t.assert(Math.max(...outside)<1.5,`frames outside every cue should be flat, spread ${q(outside)}`);
    t.assert(Math.min(...inside)>Math.max(...outside)+2,`frames inside a cue should carry text: inside ${q(inside)} outside ${q(outside)}`);
    // Edges, two frames either side of each boundary.
    for (const cue of exportCues) {
      t.assert(frameSpread(exported(clipA.id),cue.start+.1)>Math.max(...outside)+2,`${cue.text} is visible 0.1 s after its start`);
      t.assert(frameSpread(exported(clipA.id),cue.start-.1)<1.5,`${cue.text} is not visible 0.1 s before its start`);
      t.assert(frameSpread(exported(clipA.id),cue.end-.1)>Math.max(...outside)+2,`${cue.text} is visible 0.1 s before its end`);
      t.assert(frameSpread(exported(clipA.id),cue.end+.1)<1.5,`${cue.text} is gone 0.1 s after its end`);
    }

    // The preview panel plays this export.
    await t.waitFor(`(() => { const v = document.querySelector('.preview video.vertical'); return Boolean(v) && v.getAttribute('src').includes(${q("v="+firstVersion)}) && v.readyState>=1; })()`,20,"export in the preview panel");
    t.near(await t.evaluate("document.querySelector('.preview video.vertical').duration"),7.3,.08,"duration of the export in the preview panel");
    t.equal(await t.evaluate("document.querySelector('.preview h2').textContent"),"Export preview","preview heading after export");
  });

  await t.test("re-export: old media is withdrawn after an edit and the new export replaces it", async () => {
    t.assert(firstVersion,"needs the first export");
    await t.evaluate(`${cardButton(0,"Edit")}.click()`);
    await t.waitFor("Boolean(document.querySelector('.editorPanels'))",20,"editor");
    await settled();
    await setField("Source end (s)",19);
    await tab("Captions");
    t.equal((await cues()).map(c => c.outside),[false,false,true],"DELTA is outside the shortened cut");
    await save();
    let clip = await clipOf(clipA.id);
    t.equal([clip.timeline.startSeconds,clip.timeline.endSeconds],[14.7,19],"saved cut");
    t.equal(clip.timeline.captions,[exportCues[0],{start:3.3,end:4.3,text:"CHARLIE"}],"saved cues after the trim");
    t.equal([clip.hasMedia,clip.mediaVersion,clip.decision],[false,null,"approved"],"the API withdraws the old export and keeps the approval");
    const gone = await fetch(exported(clipA.id));
    t.equal(gone.status,404,"old media is no longer served");

    // Between save and re-export nothing presents the old file as current.
    await t.waitFor("Boolean(document.querySelector('.preview'))",10,"preview panel still open");
    const stale = `[...document.querySelectorAll('video,a[download]')].some(e => (e.getAttribute('src') || e.getAttribute('href') || '').includes(${q(firstVersion)}))`;
    await t.waitFor(`!(${stale})`,10,"old export removed from the page");
    const idle = await t.evaluate(`(() => { const p = document.querySelector('.preview'); return {heading:p.querySelector('h2').textContent,
      exportVideo:Boolean(p.querySelector('video.vertical')),download:Boolean(p.querySelector('a[download]')),
      button:p.querySelector('.actions button.primary').textContent.trim(),text:p.textContent,
      cardVideo:Boolean(${card(0)}.querySelector('.candidateMedia video')),tag:${card(0)}.querySelector('.durationTag').textContent}; })()`);
    t.equal([idle.heading,idle.exportVideo,idle.download,idle.cardVideo],["Clip preview",false,false,false],"preview panel after the edit (heading, export video, download link, card video)");
    t.equal(idle.button,"Re-export MP4","export button label");
    t.assert(idle.text.includes("Render a new MP4 to include the saved changes."),"The panel should say a new render is needed");
    t.assert(idle.text.includes("Planned MP4") && !idle.text.includes("Completed"),"The panel should not show the export as completed: "+idle.text);
    t.equal(idle.tag,"0:04.30","card duration tag follows the saved cut");

    await exportFromPreview(0,clipA.id,"Re-export MP4","Re-export this clip?");
    let second = null;
    for (let i=0; i<480 && !second; i++) {
      t.assert(!(await t.evaluate(stale)),"The old export reappeared while the new one was rendering");
      const entry = await clipOf(clipA.id);
      if (entry.hasMedia) second = entry.mediaVersion; else await new Promise(resolve => setTimeout(resolve,500));
    }
    t.assert(second && second!==firstVersion,`mediaVersion should change: ${firstVersion} -> ${second}`);
    await t.waitFor(`(() => { const v = document.querySelector('.preview video.vertical'); return Boolean(v) && v.getAttribute('src').includes(${q("v="+second)}) && v.readyState>=1; })()`,20,"new export in the preview panel");
    t.assert(!(await t.evaluate(stale)),"No element may still point at the first export");
    t.near(await t.evaluate("document.querySelector('.preview video.vertical').duration"),4.3,.08,"duration of the new export in the preview panel");
    t.assert((await t.evaluate(`${card(0)}.querySelector('.candidateMedia video')?.getAttribute('src') || ''`)).includes("v="+second),"card thumbnail uses the new export");
    t.assert((await t.evaluate("document.querySelector('.preview a[download]').getAttribute('href')")).includes("v="+second),"download link uses the new export");
    t.near(Number(ffprobe(exported(clipA.id)).format.duration),4.3,.08,"served file has the new duration");
    const job = jobOutput(second);
    t.equal(plain(job.rendered.captions),[exportCues[0],{start:3.3,end:4.3,text:"CHARLIE"}],"cues in the re-export's rendered timeline.json (CHARLIE clipped, DELTA dropped)");
    t.equal([job.report.frameCount,job.report.videoDurationSeconds],[129,4.3],"report.json of the re-export");
    t.assert(frameSpread(exported(clipA.id),2.3)<1.5,"re-export has no caption in the gap at 2.3 s");
    t.assert(frameSpread(exported(clipA.id),3.8)>frameSpread(exported(clipA.id),2.3)+2,"re-export still burns in CHARLIE at 3.8 s");
  });

  await t.test("previous/next cue navigation moves the playhead, updates the counter and stops at the ends", async () => {
    await openClip(1);
    await tab("Captions");
    await addCues([{start:2,end:4,text:"ONE"},{start:6,end:8,text:"TWO"},{start:10,end:12,text:"THREE"}]);
    let now = await state();
    t.equal([now.nav,now.previous,now.next,now.current],["3 cues",true,false,[]],"before any cue is reached (playhead 0)");
    const expectCue = async (index, start, last) => {
      await until(`const r = $('.timeReadout').textContent.match(/Output (\\S+) ·/); const v = $('.editMonitor video');
        return !v.seeking && Math.abs(clockSeconds(r[1])-${start})<=.011 && $('.inspector .cueNav span').textContent==='Cue ${index+1} of 3';`,`cue ${index+1} reached`);
      now = await state();
      t.near(now.video,30+start,.011,`video at the start of cue ${index+1}`);
      t.equal(now.current,[index],`current cue after navigating to cue ${index+1}`);
      t.equal(now.caption,["ONE","TWO","THREE"][index],`preview caption after navigating to cue ${index+1}`);
      t.equal([now.previous,now.next],[index===0,index===last],`Previous/Next disabled at cue ${index+1}`);
      t.equal(await ev(`return $$('.inspector .cue').map(c => c.dataset.active);`),[0,1,2].map(i => String(i===index)),"selected cue");
    };
    await t.click("Next cue",".cueNav button"); await expectCue(0,2,2);
    await t.click("Next cue",".cueNav button"); await expectCue(1,6,2);
    await t.click("Next cue",".cueNav button"); await expectCue(2,10,2);
    await t.click("Previous cue",".cueNav button"); await expectCue(1,6,2);
    await t.click("Previous cue",".cueNav button"); await expectCue(0,2,2);
    // The numbered cue buttons seek too.
    await t.clickSelector('.inspector button[aria-label="Seek to cue 3"]'); await expectCue(2,10,2);
  });

  await t.test("the current cue follows the playhead: scrubbing, arrow keys, playback, and gaps", async () => {
    // Continues in the editor of the previous test: cut 30–58, cues 2–4, 6–8, 10–12.
    for (const [at,expected] of [[0,[]],[1.95,[]],[2,[0]],[3.95,[0]],[4,[]],[5,[]],[6.5,[1]],[8,[]],[9,[]],[11.9,[2]],[12,[]],[20,[]],[2.5,[0]]]) {
      const now = await scrub(at);
      t.equal(now.current,expected,`current cue with the playhead at ${at}`);
      t.equal(now.caption,expected.length ? ["ONE","TWO","THREE"][expected[0]] : null,`preview caption with the playhead at ${at}`);
    }
    // Arrow keys seek one second (focus must be outside a field).
    await t.blur();
    await scrub(4.5);
    await t.blur();
    await t.key("ArrowRight",{vk:39});
    await until(`return Math.abs(clockSeconds($('.timeReadout').textContent.match(/Output (\\S+) ·/)[1])-5.5)<=.011 && !$('.editMonitor video').seeking;`,"ArrowRight to 5.5");
    t.equal((await state()).current,[],"no current cue at 5.5");
    await t.key("ArrowRight",{vk:39});
    await until(`return Math.abs(clockSeconds($('.timeReadout').textContent.match(/Output (\\S+) ·/)[1])-6.5)<=.011 && !$('.editMonitor video').seeking;`,"ArrowRight to 6.5");
    t.equal((await state()).current,[1],"cue 2 is current at 6.5");
    // Playback: from 5.6 the marker must be empty, then land on cue 2 once the picture passes 6.0, in step with the preview caption.
    await scrub(5.6);
    await t.click("Play source highlight",".monitorControls button");
    await until(`return $$('.inspector .cue')[1].hasAttribute('data-current');`,"cue 2 becomes current while playing",10);
    const playing = await ev(`const v = $('.editMonitor video'); return {paused:v.paused,at:v.currentTime-30,caption:$('.editMonitor .sourceCaption')?.textContent ?? null,
      current:$$('.inspector .cue').map((c,i) => c.hasAttribute('data-current') ? i : -1).filter(i => i>=0)};`);
    t.assert(playing.at>=6 && playing.at<8,`cue 2 became current at ${playing.at}, expected within 6–8`);
    t.equal([playing.current,playing.caption],[[1],"TWO"],"marker and preview caption while playing");
    await until(`return $$('.inspector .cue').every(c => !c.hasAttribute('data-current')) && $('.editMonitor video').currentTime-30>=8;`,"no cue current after cue 2 ends while playing",10);
    t.equal(await ev(`return $('.editMonitor .sourceCaption')?.textContent ?? null;`),null,"preview caption cleared in the gap while playing");
    await t.click("Pause",".monitorControls button");
    await until(`return $('.editMonitor video').paused;`,"paused");
  });

  await t.test("theme switching keeps the draft, playback, undo history and the same <video> element", async () => {
    // Still in clip B's editor with unsaved cues. Add more unsaved edits.
    await tab("Video");
    await setField("Title","Theme draft "+stamp);
    await setField("Source start (s)",31);
    const expected = {title:"Theme draft "+stamp,start:31,end:58,cues:[[1,3,"ONE"],[5,7,"TWO"],[9,11,"THREE"]]};
    const draft = () => ev(`return {title:field("Title").value,heading:$('.editorBar h1').textContent,start:Number(field("Source start (s)").value),end:Number(field("Source end (s)").value),
      cues:$$('.inspector .cue').map(c => [Number(c.querySelector('input[aria-label$="start seconds"]').value),Number(c.querySelector('input[aria-label$="end seconds"]').value),c.querySelector('textarea').value]),
      undo:!$('[aria-label=Undo]').disabled,redo:!$('[aria-label=Redo]').disabled,tracks:$$('.captionTrack i').length};`);
    const before = await draft();
    t.equal([before.title,before.heading,before.start,before.end,before.cues,before.undo],[expected.title,expected.title,31,58,expected.cues,true],"draft before switching");
    await settled();
    await scrub(1.5);
    await t.click("Play source highlight",".monitorControls button");
    await until(`const v = $('.editMonitor video'); return !v.paused && v.currentTime>32.6;`,"preview playing");
    await ev(`$('.editMonitor video').__captionsSuiteTag = ${q("tag-"+stamp)};`);
    const dark = () => t.evaluate("document.documentElement.classList.contains('dark')");
    const check = async label => {
      const at = await ev(`return $('.editMonitor video').currentTime;`);
      await until(`const v = $('.editMonitor video'); return v.currentTime>${at}+.25;`,`playback continues after ${label}`,8);
      const video = await ev(`const v = $('.editMonitor video'); return {tag:v.__captionsSuiteTag ?? null,paused:v.paused,count:$$('.editMonitor video').length,
        button:$('.monitorControls button').textContent.trim()};`);
      t.equal([video.tag,video.paused,video.count,video.button],["tag-"+stamp,false,1,"Pause"],`<video> after ${label} (same element, still playing)`);
      const now = await draft();
      t.equal([now.title,now.heading,now.start,now.end,now.cues,now.undo,now.redo,now.tracks],
        [expected.title,expected.title,31,58,expected.cues,true,before.redo,before.tracks],`draft after ${label}`);
      t.assert(await t.evaluate("Boolean(document.querySelector('.editorPanels'))"),`editor still open after ${label}`);
    };
    await t.clickSelector('.sidebar .appearance button[aria-label="Dark appearance"]');
    await t.waitFor("document.documentElement.classList.contains('dark') && localStorage.getItem('clipr-appearance')==='dark'",10,"dark theme applied");
    t.equal(await t.evaluate(`document.querySelector('.sidebar .appearance button[aria-label="Dark appearance"]').getAttribute('aria-pressed')`),"true","Dark is marked selected");
    await check("Dark");
    await t.clickSelector('.sidebar .appearance button[aria-label="Light appearance"]');
    await t.waitFor("!document.documentElement.classList.contains('dark') && localStorage.getItem('clipr-appearance')==='light'",10,"light theme applied");
    await check("Light");
    // System follows the (emulated) OS preference.
    await t.send("Emulation.setEmulatedMedia",{features:[{name:"prefers-color-scheme",value:"dark"}]});
    try {
      await t.clickSelector('.sidebar .appearance button[aria-label="System appearance"]');
      await t.waitFor("document.documentElement.classList.contains('dark') && localStorage.getItem('clipr-appearance')==='system'",10,"system theme follows a dark OS");
      await check("System (dark OS)");
      await t.send("Emulation.setEmulatedMedia",{features:[{name:"prefers-color-scheme",value:"light"}]});
      await t.waitFor("!document.documentElement.classList.contains('dark')",10,"system theme follows a light OS");
      await check("System (light OS)");
    } finally {
      await t.send("Emulation.setEmulatedMedia",{features:[]});
    }
    t.equal(await dark(),false,"back on the light system default");

    // History is intact: undo reverts the last edit (start 31 -> 30, cues move back), redo reapplies it.
    await t.click("Pause",".monitorControls button");
    await until(`return $('.editMonitor video').paused;`,"paused");
    await t.clickSelector("[aria-label=Undo]");
    let now = await draft();
    t.equal([now.start,now.cues,now.title,now.redo],[30,[[2,4,"ONE"],[6,8,"TWO"],[10,12,"THREE"]],expected.title,true],"undo after theme switches");
    await t.clickSelector("[aria-label=Undo]");
    now = await draft();
    t.equal([now.title,now.start],["Cap B "+stamp,30],"second undo reverts the title");
    await t.clickSelector("[aria-label=Redo]");
    await t.clickSelector("[aria-label=Redo]");
    now = await draft();
    t.equal([now.title,now.start,now.cues],[expected.title,31,expected.cues],"redo after theme switches");
    t.equal((await clipOf(clipB.id)).timeline.title,"Cap B "+stamp,"nothing was saved by switching themes");

    // Leave without saving.
    await t.click("Back to clips");
    await t.waitFor("document.querySelector('dialog[open] h2')?.textContent==='Discard unsaved changes?'",10,"discard dialog");
    await t.evaluate("[...document.querySelectorAll('dialog[open] button')].find(b => b.textContent.trim()==='Discard changes').click()");
    await t.waitFor("!document.querySelector('.editorPanels')",10,"left the editor");
  });

  await t.test("cue navigation lands on the cue when the cut start and cue start are not round numbers", async () => {
    // Cut C starts at 22.34. A cue at 1.2 s is source time 23.54; the preview must report the cue as current after seeking to it.
    await openClip(2);
    await tab("Captions");
    await addCues([{start:1.2,end:2.4,text:"FIRST"},{start:3.1,end:4.7,text:"SECOND"},{start:5.3,end:6.9,text:"THIRD"}]);
    const starts = [1.2,3.1,5.3], names = ["FIRST","SECOND","THIRD"];
    for (let i=0; i<3; i++) {
      await t.click("Next cue",".cueNav button");
      await until(`const v = $('.editMonitor video'); return $('.inspector .cueNav span').textContent==='Cue ${i+1} of 3' && !v.seeking && Math.abs(v.currentTime-${22.34+starts[i]})<.011;`,`cue ${i+1} reached`);
      await until(`const v = $('.editMonitor video'); return !v.seeking && v.readyState>=2;`,"seek settled");
      const now = await state();
      t.equal(now.current,[i],`current cue after Next cue -> cue ${i+1} (cut start 22.34, cue start ${starts[i]}, video.currentTime ${now.video})`);
      t.equal(now.caption,names[i],`preview caption after Next cue -> cue ${i+1}`);
    }
    await t.click("Back to clips");
    await t.waitFor("document.querySelector('dialog[open] h2')?.textContent==='Discard unsaved changes?'",10,"discard dialog");
    await t.evaluate("[...document.querySelectorAll('dialog[open] button')].find(b => b.textContent.trim()==='Discard changes').click()");
    await t.waitFor("!document.querySelector('.editorPanels')",10,"left the editor");
  });

  await t.test("automatic caption position: preview and export use the measured position, a named position overrides it, undo and redo keep working", async () => {
    // Cut C is 22.34–29.9. The fixture is flat grey, so no position is better than another and the template's own is kept.
    await openClip(2);
    await tab("Captions");
    await addCues([{start:1.2,end:2.4,text:"FIRST"},{start:3.1,end:4.7,text:"SECOND"}]);
    const wanted = [[1.2,2.4,"FIRST"],[3.1,4.7,"SECOND"]];
    const choose = value => ev(`const el = field("Position"); Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,"value").set.call(el,${q(value)});
      el.dispatchEvent(new Event("change",{bubbles:true}));`);
    const placing = () => ev(`return {select:field("Position").value,note:$('.inspector [data-placement]')?.dataset.placement ?? null,
      preview:[...($('.editMonitor .sourceCaption:not(.sourceOverlay)')?.classList ?? [])].find(name => name.startsWith("caption-")) ?? null};`);
    const measured = () => until(`const n = $('.inspector [data-placement]'); return Boolean(n) && !["","working","failed"].includes(n.dataset.placement);`,"placement measured",30);
    const own = (await ev(`return field("Template").value;`))==="bold" ? "middle" : "lower";
    await scrub(1.5);
    t.equal(await placing(),{select:"",note:null,preview:"caption-"+own},"template position before automatic is chosen");
    t.equal(await ev(`return [...field("Position").options].map(o => o.value);`),["","auto","upper","middle","lower"],"position choices");

    await choose("auto");
    await measured();
    t.equal(await placing(),{select:"auto",note:own,preview:"caption-"+own},"automatic on a flat picture keeps the template position");
    // The editor merges edits to one field made within 0.9 s into a single undo step. These are meant as separate steps.
    const pause = () => new Promise(done => setTimeout(done,1000));
    await pause();
    await choose("upper");
    await until(`return !$('.inspector [data-placement]');`,"note removed for a named position");
    t.equal(await placing(),{select:"upper",note:null,preview:"caption-upper"},"a named position overrides automatic placement");
    await pause();
    await choose("auto");
    await measured();
    t.equal((await placing()).select,"auto","automatic chosen again");
    await t.clickSelector("[aria-label=Undo]");
    await until(`return field("Position").value==="upper";`,"undo returns to the named position");
    await t.clickSelector("[aria-label=Redo]");
    await until(`return field("Position").value==="auto";`,"redo returns to automatic");
    await measured();
    t.equal((await cues()).map(c => [c.start,c.end,c.text]),wanted,"cue wording and timing are untouched by the position changes");

    await save();
    const saved = (await clipOf(clipC.id)).timeline;
    t.equal(saved.captionAppearance.position,"auto","saved caption position");
    t.equal(plain(saved.captions).map(c => [c.start,c.end,c.text]),wanted,"saved cues");
    const answer = await api.post(`projects/${project.id}/caption-placement`,saved);
    t.equal([answer.cues,answer.approximate,answer.details.status,answer.details.lowConfidence],[[own,own],false,"measured",2],"placement the preview is given");

    await t.evaluate(`${cardButton(2,"Approve")}.click()`);
    await t.waitFor(`${cardButton(2,"Approve")}.disabled && ${card(2)}.textContent.includes('Approved')`,15,"clip approved");
    await t.evaluate(`${cardButton(2,"Preview")}.click()`);
    await t.waitFor("Boolean(document.querySelector('.preview'))",10,"preview panel");
    await exportFromPreview(2,clipC.id,"Export MP4","Export this clip?");
    const detail = await waitForExport(project.id,clipC.id,null,240);
    const job = jobOutput(detail.clips.find(item => item.id===clipC.id).mediaVersion);
    t.equal(job.report.captionPlacement.positions,answer.cues,"positions the export used equal the positions the preview showed");
    t.equal([job.report.captionPlacement.status,job.report.captionPlacement.changes],["measured",0],"export placement status");
    t.equal(plain(job.rendered.captions).map(c => [c.start,c.end,c.text]),wanted,"cues in the rendered timeline");
    t.equal(job.rendered.captionAppearance.position,"auto","rendered timeline keeps the automatic setting");
    const shown = frameSpread(exported(clipC.id),1.8), gap = frameSpread(exported(clipC.id),2.8);
    t.assert(gap<1.5 && shown>gap+2,`burned-in caption inside the cue only: inside ${shown}, gap ${gap}`);
  });

  await t.test("story editor: per-segment cues, current cue, navigation, caption track and saved timeline", async () => {
    await openClip(3);
    // Segment 2 is source 40–46, output 6–12.
    await t.clickSelector(".storySegments li:nth-child(2) button");
    await until(`const r = $('.timeReadout').textContent.match(/Output (\\S+) · Source (\\S+)/); return clockSeconds(r[1])===6 && clockSeconds(r[2])===40 && !$('.editMonitor video').seeking;`,"segment 2 selected");
    await tab("Captions");
    await addCues([{start:40.5,end:42,text:"STORY ONE"},{start:43,end:45,text:"STORY TWO"}]);
    t.equal((await cues()).map(c => [c.start,c.end,c.text]),[[40.5,42,"STORY ONE"],[43,45,"STORY TWO"]],"segment 2 cues (source times)");
    const blocks = await track();
    t.equal(blocks.map(b => b.title),["STORY ONE","STORY TWO"],"caption track blocks");
    t.near(blocks[0].left,100*6.5/12,.01,"block 1 left (output 6.5 of 12)"); t.near(blocks[0].width,100*1.5/12,.01,"block 1 width");
    t.near(blocks[1].left,100*9/12,.01,"block 2 left (output 9 of 12)"); t.near(blocks[1].width,100*2/12,.01,"block 2 width");

    let now = await state();
    t.equal([now.nav,now.previous,now.next,now.current,now.caption],["2 cues",true,false,[],null],"at the segment start, before the first cue");
    const expectCue = async (index, output, source) => {
      await until(`const r = $('.timeReadout').textContent.match(/Output (\\S+) · Source (\\S+)/); const v = $('.editMonitor video');
        return !v.seeking && Math.abs(clockSeconds(r[1])-${output})<=.011 && Math.abs(v.currentTime-${source})<.011 && $('.inspector .cueNav span').textContent==='Cue ${index+1} of 2';`,`story cue ${index+1} reached`);
      now = await state();
      t.near(now.source,source,.011,`source readout at story cue ${index+1}`);
      t.equal(now.current,[index],`current cue after navigating to story cue ${index+1}`);
      t.equal(now.caption,["STORY ONE","STORY TWO"][index],`preview caption at story cue ${index+1}`);
      t.equal([now.previous,now.next],[index===0,index===1],`Previous/Next disabled at story cue ${index+1}`);
    };
    await t.click("Next cue",".cueNav button"); await expectCue(0,6.5,40.5);
    await t.click("Next cue",".cueNav button"); await expectCue(1,9,43);
    await t.click("Previous cue",".cueNav button"); await expectCue(0,6.5,40.5);

    for (const [at,expected] of [[7.5,[0]],[8.5,[]],[10.9,[1]],[11.5,[]],[2,[]]]) {
      now = await scrub(at);
      t.equal(now.current,expected,`current story cue with the playhead at output ${at}`);
      t.equal(now.caption,expected.length ? ["STORY ONE","STORY TWO"][expected[0]] : null,`story preview caption at output ${at}`);
    }
    await save();
    const saved = (await clipOf(story.id)).timeline;
    t.equal(saved.segments[1].captions,[{start:40.5,end:42,text:"STORY ONE"},{start:43,end:45,text:"STORY TWO"}],"saved segment cues");
    t.equal(saved.segments[0].captions ?? [],[],"segment 1 has no cues");
  });
});
