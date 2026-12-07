// Undo and redo in the story editor and the highlight editor.
// State is observed through the DOM only: rail, timeline blocks, caption track, inspector fields, total, readout, preview.
import {suite, seedProject, api, CTRL, SHIFT, delay} from "./driver.mjs";

const q = JSON.stringify;
const secs = text => { const m = /(\d+):(\d+(?:\.\d+)?)/.exec(text || ""); return m ? Number(m[1])*60+Number(m[2]) : NaN; };
const range = text => text.replace(/^(Source|src)\s*/,"").split("–").map(secs);
const A = "0:05.00–0:09.00", B = "0:20.00–0:26.00", C = "0:40.00–0:45.00";

// One raw reading of whichever editor is open. Hidden inspector tabs stay in the DOM, so every field is readable.
const READ = `(() => {
  const root = document.querySelector(".editorWorkspace");
  if (!root) return null;
  const t = e => e ? e.textContent.replace(/\\s+/g," ").trim() : null;
  const control = label => { const hit = [...root.querySelectorAll(".inspector label")].find(e => t(e).startsWith(label));
    return hit ? hit.querySelector("input,select,textarea") : null; };
  const value = label => { const c = control(label); return !c ? null : c.type==="checkbox" ? c.checked : c.value; };
  const story = root.classList.contains("storyEditor");
  const track = root.querySelector(".storyTrack"), width = track.getBoundingClientRect().width;
  const video = root.querySelector(".editMonitor video");
  const pct = text => Math.round(parseFloat(text)*100)/100;
  const railItems = story ? [...root.querySelectorAll(".storySegments li")] : [...root.querySelectorAll(".singleSegment")];
  const spans = [...root.querySelectorAll(".rulerControl > span")];
  const monitor = root.querySelector(".sourceMonitor");
  return {
    kind: story ? "story" : "highlight",
    heading: t(root.querySelector(".editorBar h1")), sub: t(root.querySelector(".editorBar h1 + span")),
    title: story ? value("Story title") : value("Title"),
    rail: railItems.map(li => { const small = [...li.querySelectorAll("small")].map(t);
      return {name:t(li.querySelector("strong")),source:small[0],output:small[1] ?? null}; }),
    selected: story ? railItems.findIndex(li => li.querySelector("button").getAttribute("aria-pressed")==="true") : 0,
    blocks: [...track.querySelectorAll(".segmentBlock")].map(b => ({label:t(b.querySelector("strong")),src:t(b.querySelector("small")),
      share:b.getBoundingClientRect().width/width,selected:b.dataset.selected==="true"})),
    trackWidth: width,
    captionTrack: [...root.querySelectorAll(".captionTrack i")].map(i => ({title:i.title,left:pct(i.style.left),width:pct(i.style.width)})),
    total: t(root.querySelector(".timelinePanel h2 small")),
    readout: t(root.querySelector(".timeReadout")),
    slider: Number(root.querySelector('input[aria-label="Timeline playhead"]').value),
    rulerNow: t(spans[0]), rulerEnd: t(spans[spans.length-1]),
    video: video ? {time:video.currentTime,seeking:video.seeking,ready:video.readyState,paused:video.paused} : null,
    framing: monitor ? [...monitor.classList].find(name => name.startsWith("framing-")) : null,
    shownCaptions: [...root.querySelectorAll(".sourceMonitor .sourceCaption")].map(t),
    monitor: t(root.querySelector(".monitorControls span")),
    fields: {start:value("Source start (s)"),end:value("Source end (s)"),speed:value("Playback speed"),layout:value("Layout"),
      showCaptions:value("Show captions"),template:story ? value("Caption template") : value("Template"),position:value("Position"),
      normalise:value("Normalise audio"),fade:value("Soften discontinuous audio cuts"),
      cues:[...root.querySelectorAll(".cue")].map(cue => { const n = cue.querySelectorAll("input[type=number]");
        return {text:cue.querySelector("textarea").value,start:n[0].value,end:n[1].value,mode:cue.querySelector("select").value}; })},
    undo: !root.querySelector("[aria-label=Undo]").disabled, redo: !root.querySelector("[aria-label=Redo]").disabled,
    alert: t(root.querySelector("[role=alert]")),
  };
})()`;
// The draft has a validated mapping (Save enabled) and the preview has finished loading and seeking.
const SETTLED = `(() => { const root = document.querySelector(".editorWorkspace"); if (!root) return false;
  const save = root.querySelector(".editorBar button.primary"), v = root.querySelector(".editMonitor video");
  return !save.disabled && Boolean(v) && v.readyState>=1 && !v.seeking; })()`;

function diff(expected, actual, path = "") {
  if (q(expected)===q(actual)) return null;
  if (expected && actual && typeof expected==="object" && typeof actual==="object") {
    for (const key of new Set([...Object.keys(expected),...Object.keys(actual)])) {
      const inner = diff(expected[key],actual[key],path+"."+key);
      if (inner) return inner;
    }
  }
  return `${path || "state"}: expected ${q(expected)}, got ${q(actual)}`;
}

await suite("history", async t => {
  const stamp = Date.now();
  const first = await seedProject("History A "+stamp, {
    clips:[{title:"Hist highlight "+stamp,startSeconds:10,endSeconds:20}],
    stories:[{title:"Hist story "+stamp,segments:[
      {startSeconds:5,endSeconds:9,captions:[{start:5.5,end:7,text:"s1 cue"}]},
      {startSeconds:20,endSeconds:26},{startSeconds:40,endSeconds:45}]}]});
  const second = await seedProject("History B "+stamp, {
    clips:[{title:"Other highlight "+stamp,startSeconds:30,endSeconds:36}],
    stories:[{title:"Other story "+stamp,segments:[{startSeconds:1,endSeconds:4},{startSeconds:50,endSeconds:52}]}]});
  const STORY = "Hist story "+stamp, HIGHLIGHT = "Hist highlight "+stamp;

  // Poll a check until it stops throwing. Used instead of sleeping while React, the mapping request and the video settle.
  async function eventually(check, seconds = 6) {
    const end = Date.now()+seconds*1000;
    for (;;) {
      try { return await check(); }
      catch (error) { if (Date.now()>end) throw error; }
      await delay(100);
    }
  }
  const settle = () => t.waitFor(SETTLED,20,"editor settled (mapping validated, preview ready)");
  const read = async () => { await settle(); return t.evaluate(READ); };

  /** Full observable document state. In the story editor every segment is selected in turn to read its inspector
   *  fields, then the original selection is restored. Selecting is not an edit (it only moves the playhead). */
  async function state() {
    const now = await read();
    const doc = {heading:now.heading,sub:now.sub,title:now.title,total:now.total,rail:now.rail,
      blocks:now.blocks.map(({label,src,share}) => ({label,src,share:Math.round(share*1000)/1000})),captionTrack:now.captionTrack};
    if (now.kind==="highlight") return {...doc,fields:now.fields};
    const segments = [];
    for (let i=0; i<now.rail.length; i++) {
      await t.evaluate(`document.querySelectorAll(".storySegments li button")[${i}].click()`);
      const row = await t.evaluate(READ);
      if (row.selected!==i) throw Error(`rail item ${i} did not become selected`);
      segments.push(row.fields);
    }
    await t.evaluate(`document.querySelectorAll(".storySegments li button")[${now.selected}].click()`);
    await settle();
    return {...doc,segments};
  }
  const expectState = (expected, label) => eventually(async () => {
    const actual = await state(), problem = diff(expected,actual);
    if (problem) throw Error(`${label}: ${problem}`);
    return actual;
  });
  const availability = async () => { const now = await t.evaluate(READ); return {undo:now.undo,redo:now.redo}; };
  const expectAvailability = (undo, redo, label) => eventually(async () => t.equal(await availability(),{undo,redo},label+" undo/redo availability"),3);

  async function undo(via = "button") {
    if (via==="keys") { await t.blur(); await t.key("z",{code:"KeyZ",vk:90,modifiers:CTRL}); return; }
    await t.waitFor("!document.querySelector('[aria-label=Undo]').disabled",5,"Undo enabled");
    await t.clickSelector("[aria-label=Undo]");
  }
  async function redo(via = "button") {
    if (via==="keys") { await t.blur(); await t.key("Z",{code:"KeyZ",vk:90,modifiers:CTRL|SHIFT}); return; }
    await t.waitFor("!document.querySelector('[aria-label=Redo]').disabled",5,"Redo enabled");
    await t.clickSelector("[aria-label=Redo]");
  }

  /** Rail, blocks, inspector, total, readout and preview must describe the same timeline.
   *  `cues` gives, per rail row, {showCaptions,cues} so the preview caption can be checked against the playhead. */
  function checkStory(r, cues) {
    const n = r.rail.length;
    t.equal(r.sub,`Story · ${n} segments`,"segment count in the header");
    t.equal(r.heading,r.title || "Untitled story","header title and title field");
    t.equal(r.blocks.map(b => b.src),r.rail.map(item => "src "+item.source.replace("Source ","")),"block source labels vs rail");
    let out = 0;
    const cuts = r.rail.map((item,i) => {
      const [start,end] = range(item.source), m = /Output ([\d.]+) s(?: at ([\d.]+)×)?/.exec(item.output || "");
      t.assert(m,`rail row ${i+1} has an output duration (${item.output})`);
      const cut = {start,end,duration:Number(m[1]),speed:m[2] ? Number(m[2]) : 1,out};
      t.near(cut.duration,(end-start)/cut.speed,.011,`rail row ${i+1} output duration`);
      out += cut.duration;
      return cut;
    });
    t.near(parseFloat(r.total),out,.006*n+.005,"timeline total vs sum of rail outputs");
    t.near(secs(r.rulerEnd),parseFloat(r.total),.011,"ruler end vs total");
    cuts.forEach((cut,i) => t.near(r.blocks[i].share,cut.duration/out,.02,`block ${i+1} width share`));
    t.equal(r.blocks.findIndex(b => b.selected),r.selected,"selected block vs selected rail row");
    const chosen = cuts[r.selected];
    t.equal([Number(r.fields.start),Number(r.fields.end),Number(r.fields.speed)],[chosen.start,chosen.end,chosen.speed],"inspector fields vs selected rail row");
    const m = /Output (\S+) · Source (\S+)/.exec(r.readout);
    const output = secs(m[1]), source = secs(m[2]);
    t.near(r.slider,output,.011,"playhead slider vs readout");
    t.equal(r.rulerNow,m[1],"ruler time vs readout");
    t.assert(output<=parseFloat(r.total)+.011,`playhead ${output} is inside the ${r.total}`);
    const at = cuts.findIndex(cut => output<cut.out+cut.duration), cut = cuts[at<0 ? n-1 : at];
    t.near(source,Math.min(cut.end,cut.start+Math.max(0,output-cut.out)*cut.speed),.03,"readout source time vs mapping");
    t.near(r.video.time,source,.06,"preview video position vs readout source time");
    if (cues) {
      const entry = cues[at<0 ? n-1 : at], time = r.video.time;
      const list = entry.showCaptions===false ? [] : entry.cues.filter(cue =>
        Number(cue.start)>=cut.start && Number(cue.end)<=cut.end);
      if (!list.some(cue => Math.abs(time-Number(cue.start))<.06 || Math.abs(time-Number(cue.end))<.06))
        t.equal(r.shownCaptions,list.filter(cue => Number(cue.start)<=time && time<Number(cue.end)).map(cue => cue.text),"preview caption at the playhead");
    }
  }
  function checkHighlight(r) {
    const [start,end] = range(r.rail[0].source), span = end-start;
    t.equal(r.heading,r.title || "Untitled highlight","header title and title field");
    t.equal([Number(r.fields.start),Number(r.fields.end)],[start,end],"inspector fields vs rail");
    t.equal(r.blocks.map(b => b.src),["src "+r.rail[0].source.replace("Source ","")],"block source label vs rail");
    for (const [label,text] of [["header duration",r.sub],["rail output",r.rail[0].output],["timeline total",r.total],
      ["ruler end",r.rulerEnd],["monitor duration",(r.monitor || "").split("/")[1]]]) t.near(secs(text),span,.011,label+" vs source range");
    const m = /Output (\S+) · Source (\S+)/.exec(r.readout);
    const output = secs(m[1]), source = secs(m[2]);
    t.near(source,start+output,.011,"readout source vs start + output");
    t.near(r.slider,output,.011,"playhead slider vs readout");
    t.assert(output<=span+.011,`playhead ${output} is inside the ${span} s cut`);
    t.near(r.video.time,source,.06,"preview video position vs readout source time");
    t.near(secs((r.monitor || "").split("/")[0]),output,.011,"monitor time vs readout");
    const shown = r.fields.cues.map(cue => ({text:cue.text,start:Number(cue.start),end:Number(cue.end)}))
      .filter(cue => cue.start>=0 && cue.end<=span+1e-9 && cue.start<cue.end);
    t.equal(r.captionTrack.map(i => i.title),shown.map(cue => cue.text),"caption track vs cue list");
    if (!shown.some(cue => Math.abs(output-cue.start)<.06 || Math.abs(output-cue.end)<.06))
      t.equal(r.shownCaptions,shown.filter(cue => cue.start<=output && output<cue.end).map(cue => cue.text),"preview caption at the playhead");
  }
  const consistent = (label, cues) => eventually(async () => {
    const r = await read();
    try { if (r.kind==="story") checkStory(r,cues); else checkHighlight(r); }
    catch (error) { throw Error(`${label}: ${error.message}`); }
    return r;
  });
  const cuesOf = st => st.segments;

  /** Edit, then undo, then redo. After each step the whole state must equal the snapshot, the views must agree
   *  with each other, and availability must be right. `verify(before, after)` asserts what the edit itself did. */
  async function roundTrip(label, via, edit, verify, probe) {
    const before = await state(), had = await availability();
    await edit();
    const after = await eventually(async () => { const now = await state(); verify(before,now); return now; });
    t.assert(diff(before,after),`${label}: the edit changed the observable state`);
    await expectAvailability(true,false,label+" after edit");
    await consistent(label+" after edit",after.segments);
    if (probe) await probe("edit");
    await undo(via);
    await expectState(before,label+" after undo");
    await expectAvailability(had.undo,true,label+" after undo");
    await consistent(label+" after undo",before.segments);
    if (probe) await probe("undo");
    await redo(via);
    await expectState(after,label+" after redo");
    await expectAvailability(true,false,label+" after redo");
    await consistent(label+" after redo",after.segments);
    if (probe) await probe("redo");
    return after;
  }

  // Navigation and field helpers.
  const clipIndex = title => t.waitFor(`(() => { const i = [...document.querySelectorAll('.candidate')].findIndex(c => c.textContent.includes(${q(title)})); return i<0 ? false : String(i); })()`,20,"clip card "+title).then(Number);
  async function editClip(title) { await t.openEditor(await clipIndex(title)); await settle(); }
  async function fresh(project, title) { await t.openProject(project.title); await editClip(title); }
  /** Dashboard -> project, inside the single-page app (no reload). */
  async function switchProject(project) {
    await t.click("Projects",".breadcrumbs button");
    await t.waitFor(`Boolean([...document.querySelectorAll('.projectCard')].find(c => c.textContent.includes(${q(project.title)})))`,20,"project card");
    await t.evaluate(`[...document.querySelectorAll('.projectCard')].find(c => c.textContent.includes(${q(project.title)})).click()`);
    await t.waitFor("Boolean(document.querySelector('.candidate'))",20,"clip list");
  }
  const tab = name => t.click(name,".inspectorTabs [role=tab]");
  async function field(label, value) { const selector = await t.labelled(label); t.assert(selector,`visible field "${label}"`); await t.setValue(selector,value); }
  async function toggle(label) { const selector = await t.labelled(label); t.assert(selector,`visible checkbox "${label}"`); await t.clickSelector(selector); }
  const selectSegment = index => t.evaluate(`document.querySelectorAll(".storySegments li button")[${index}].click()`);
  async function caretToEnd(selector) {
    await t.waitFor(`Boolean(document.querySelector(${q(selector)}))`,10,selector);
    await t.evaluate(`(() => { const e = document.querySelector(${q(selector)}); e.focus(); e.setSelectionRange(e.value.length,e.value.length); })()`);
  }
  /** Real key events, one per character (letters only), as fast as the protocol allows. */
  async function typeKeys(text) {
    for (const char of text) await t.key(char,{code:"Key"+char.toUpperCase(),vk:char.toUpperCase().charCodeAt(0),text:char});
  }
  const sources = st => st.rail.map(item => item.source.replace("Source ",""));
  const handle = (block, edge) => `.storyTrack .segmentBlock:nth-child(${block}) .trimHandle.${edge}`;
  const dialogOpen = "Boolean(document.querySelector('dialog[open]'))";

  // ---------------------------------------------------------------- story editor: undo then redo per edit kind

  await t.test("story: reorder (Move later / Move earlier) undoes and redoes", async () => {
    await fresh(first,STORY);
    const initial = await state();
    t.equal(sources(initial),[A,B,C],"seeded order");
    t.equal(initial.total,"15.00 s output","seeded total");
    await roundTrip("move later","button",() => t.clickSelector('[aria-label="Move later"]'),(before,after) => {
      t.equal(sources(after),[B,A,C],"order after Move later");
      t.equal(after.total,"15.00 s output","total unchanged by reorder");
    });
    await selectSegment(2);
    await roundTrip("move earlier","keys",() => t.clickSelector('[aria-label="Move earlier"]'),(before,after) =>
      t.equal(sources(after),[B,C,A],"order after Move earlier"));
    await undo("keys"); await undo("keys");
    await expectState(initial,"two undos return to the seeded story");
    await expectAvailability(false,true,"back at the start");
  });

  await t.test("story: trim (inspector field, keyboard trim handle) undoes and redoes", async () => {
    await fresh(first,STORY);
    await roundTrip("trim end by field","keys",() => field("Source end (s)","8"),(before,after) => {
      t.equal(sources(after),["0:05.00–0:08.00",B,C],"source ranges");
      t.equal(after.total,"14.00 s output","total");
      t.equal(after.segments[0].end,"8","inspector end");
    });
    // Two quick Shift+Right presses on one handle are one trim step (same handle within the merge window).
    await roundTrip("trim start by handle keys","button",async () => {
      await t.focus(handle(2,"start"));
      await t.key("ArrowRight",{vk:39,modifiers:SHIFT});
      await t.key("ArrowRight",{vk:39,modifiers:SHIFT});
    },(before,after) => {
      t.equal(sources(after),["0:05.00–0:08.00","0:22.00–0:26.00",C],"source ranges");
      t.equal(after.total,"12.00 s output","total");
    });
  });

  await t.test("story: add segment and duplicate undo and redo", async () => {
    await fresh(first,STORY);
    await roundTrip("add segment","button",() => t.click("Add segment"),(before,after) => {
      t.equal(sources(after),[A,"0:00.00–0:03.00",B,C],"new segment after the selected one");
      t.equal([after.total,after.sub],["18.00 s output","Story · 4 segments"],"total and count");
    });
    await selectSegment(2);
    await roundTrip("duplicate","keys",() => t.click("Duplicate"),(before,after) => {
      t.equal(sources(after),[A,"0:00.00–0:03.00",B,B,C],"duplicate follows its original");
      t.equal([after.total,after.sub],["24.00 s output","Story · 5 segments"],"total and count");
    });
  });

  await t.test("story: delete (button and Delete key) undoes and redoes", async () => {
    await fresh(first,STORY);
    await selectSegment(1);
    await roundTrip("remove by button","button",() => t.clickSelector('[aria-label="Remove segment"]'),(before,after) => {
      t.equal(sources(after),[A,C],"remaining segments");
      t.equal([after.total,after.sub],["9.00 s output","Story · 2 segments"],"total and count");
    });
    await roundTrip("remove by Delete key","keys",async () => { await t.blur(); await t.key("Delete",{vk:46}); },(before,after) => {
      t.equal(after.rail.length,1,"one segment left");
      t.equal(after.sub,"Story · 1 segments","count");
    });
  });

  await t.test("story: caption edits (text, cue time, template, show captions) undo and redo", async () => {
    await fresh(first,STORY);
    await tab("Captions");
    await roundTrip("caption text","button",async () => { await caretToEnd("#cue-text-0"); await typeKeys("xy"); },(before,after) => {
      t.equal(after.segments[0].cues[0].text,"s1 cuexy","cue text");
      t.equal(after.captionTrack.map(i => i.title),["s1 cuexy"],"caption track title");
    });
    await roundTrip("cue start time","keys",() => t.setValue('input[aria-label="Cue 1 start seconds"]',"6"),(before,after) => {
      t.equal(after.segments[0].cues[0].start,"6","cue start");
      t.assert(after.captionTrack[0].left>before.captionTrack[0].left && after.captionTrack[0].width<before.captionTrack[0].width,"caption track bar moved and shrank");
    });
    await roundTrip("caption template","button",() => field("Caption template","bold"),(before,after) =>
      t.equal(after.segments.map(s => s.template),["bold","karaoke","karaoke"],"template only on the selected segment"));
    await roundTrip("show captions off","keys",() => toggle("Show captions"),(before,after) => {
      t.equal(after.segments[0].showCaptions,false,"show captions");
      t.equal(after.captionTrack,[],"caption track empty");
    });
  });

  await t.test("story: layout change undoes and redoes", async () => {
    await fresh(first,STORY);
    await tab("Layout");
    const framing = async expected => eventually(async () => t.equal((await read()).framing,expected,"preview framing class"),3);
    await roundTrip("layout","button",() => field("Layout","fit"),(before,after) =>
      t.equal(after.segments.map(s => s.layout),["fit","full-frame","full-frame"],"layout per segment"),
      phase => framing(phase==="undo" ? "framing-full-frame" : "framing-fit"));
    await selectSegment(1);
    await roundTrip("layout on second segment","keys",() => field("Layout","center"),(before,after) =>
      t.equal(after.segments.map(s => s.layout),["fit","center","full-frame"],"layout per segment"));
  });

  await t.test("story: speed change undoes and redoes", async () => {
    await fresh(first,STORY);
    await selectSegment(2);
    await roundTrip("speed 2x","button",() => field("Playback speed","2"),(before,after) => {
      t.equal(after.rail[2].output,"Output 2.50 s at 2×","rail output");
      t.equal(after.total,"12.50 s output","total");
      t.equal(after.segments[2].speed,"2","inspector speed");
    });
    await selectSegment(0);
    await roundTrip("speed 0.5x","keys",() => field("Playback speed","0.5"),(before,after) => {
      t.equal(after.rail[0].output,"Output 8.00 s at 0.5×","rail output");
      t.equal(after.total,"16.50 s output","total");
    });
  });

  await t.test("story: audio toggles undo and redo as separate steps", async () => {
    await fresh(first,STORY);
    await tab("Audio");
    const audio = st => st.segments.map(s => [s.normalise,s.fade]);
    await roundTrip("normalise audio","button",() => toggle("Normalise audio"),(before,after) =>
      t.equal(audio(after),[[true,false],[false,false],[false,false]],"audio flags"));
    await roundTrip("soften cuts","keys",() => toggle("Soften discontinuous audio cuts"),(before,after) =>
      t.equal(audio(after),[[true,true],[false,false],[false,false]],"audio flags"));
    await undo();
    await eventually(async () => t.equal(audio(await state())[0],[true,false],"first undo removes only the second toggle"));
    await undo();
    await eventually(async () => t.equal(audio(await state())[0],[false,false],"second undo removes the first toggle"));
    await expectAvailability(false,true,"both toggles undone");
  });

  await t.test("story: title change undoes and redoes", async () => {
    await fresh(first,STORY);
    await roundTrip("title","button",() => field("Story title","Renamed story"),(before,after) =>
      t.equal([after.title,after.heading],["Renamed story","Renamed story"],"title field and header"));
    await roundTrip("empty title","keys",() => field("Story title",""),(before,after) =>
      t.equal([after.title,after.heading],["","Untitled story"],"title field and header"));
  });

  await t.test("story: a chain of different edits undoes in reverse order and redoes in order", async () => {
    await fresh(first,STORY);
    const steps = [
      () => field("Story title","Chain"),
      () => t.clickSelector('[aria-label="Move later"]'),
      () => field("Source start (s)","6"),
      () => t.click("Duplicate"),
      () => field("Playback speed","2"),
      () => t.clickSelector('[aria-label="Remove segment"]'),
    ];
    const snapshots = [await state()];
    for (const step of steps) {
      const previous = snapshots.at(-1);
      await step();
      snapshots.push(await eventually(async () => { const now = await state(); t.assert(diff(previous,now),"edit applied"); return now; }));
    }
    for (let i=steps.length-1; i>=0; i--) {
      await undo(i%2 ? "keys" : "button");
      await expectState(snapshots[i],`undo to step ${i}`);
      await consistent(`undo to step ${i}`,snapshots[i].segments);
    }
    await expectAvailability(false,true,"all undone");
    for (let i=1; i<=steps.length; i++) {
      await redo(i%2 ? "keys" : "button");
      await expectState(snapshots[i],`redo to step ${i}`);
      await consistent(`redo to step ${i}`,snapshots[i].segments);
    }
    await expectAvailability(true,false,"all redone");
  });

  // ---------------------------------------------------------------- story editor: step granularity

  await t.test("story: one trim drag is exactly one undo step", async () => {
    await fresh(first,STORY);
    const initial = await state();
    await tab("Layout");
    await field("Layout","fit");
    const preDrag = await eventually(async () => { const now = await state(); t.equal(now.segments[0].layout,"fit","prior edit"); return now; });
    const width = (await read()).trackWidth, grip = await t.rect(handle(2,"end"));
    await t.drag({x:grip.cx,y:grip.cy},{x:grip.cx-100,y:grip.cy},20);
    const expected = Math.round((26-100/width*15)*100)/100;
    const dragged = await eventually(async () => {
      const now = await state();
      t.near(Number(now.segments[1].end),expected,.03,"source end after dragging 100 px left");
      return now;
    });
    t.equal(sources(dragged)[0],A,"other segments untouched by the drag");
    await undo();
    await expectState(preDrag,"one undo returns to the state before the drag");
    await expectAvailability(true,true,"after undoing the drag");
    await undo("keys");
    await expectState(initial,"second undo goes back past the earlier edit");
    await expectAvailability(false,true,"at the start");
    await redo("keys"); await redo();
    await expectState(dragged,"two redos restore the dragged trim");
    await consistent("after redoing the drag",dragged.segments);
  });

  await t.test("story: one reorder drag is exactly one undo step", async () => {
    await fresh(first,STORY);
    const initial = await state();
    await field("Story title","Before drag");
    const preDrag = await eventually(async () => { const now = await state(); t.equal(now.title,"Before drag","prior edit"); return now; });
    const from = await t.rect(".storyTrack .segmentBlock:nth-child(1) .segmentBody");
    const to = await t.rect(".storyTrack .segmentBlock:nth-child(3) .segmentBody");
    await t.drag({x:from.cx,y:from.cy},{x:to.cx,y:to.cy},20);
    const dragged = await eventually(async () => { const now = await state(); t.equal(sources(now),[B,C,A],"order after dragging block 1 onto block 3"); return now; });
    await consistent("after the reorder drag",dragged.segments);
    await undo("keys");
    await expectState(preDrag,"one undo returns to the state before the drag");
    await expectAvailability(true,true,"after undoing the drag");
    await undo();
    await expectState(initial,"second undo goes back past the earlier edit");
    await expectAvailability(false,true,"at the start");
    await redo(); await redo("keys");
    await expectState(dragged,"two redos restore the reorder");
  });

  await t.test("story: a typing burst in the title is one step, typing after a pause is another", async () => {
    await fresh(first,STORY);
    const title = await t.labelled("Story title");
    await caretToEnd(title);
    await typeKeys("abc");
    await eventually(async () => t.equal((await read()).title,STORY+"abc","typed title"),3);
    await undo();
    await eventually(async () => t.equal((await read()).title,STORY,"one undo removes the whole burst"),3);
    await expectAvailability(false,true,"burst undone");
    await redo("keys");
    await eventually(async () => t.equal((await read()).title,STORY+"abc","redo restores the whole burst"),3);
    await caretToEnd(title);
    await typeKeys("d");
    // A real wait: the editor merges keystrokes typed within 900 ms, so the second burst must start later than that.
    await delay(1100);
    await typeKeys("ef");
    await eventually(async () => t.equal((await read()).title,STORY+"abcdef","typed title"),3);
    await undo("keys");
    await eventually(async () => t.equal((await read()).title,STORY+"abcd","undo removes only the burst after the pause"),3);
    await undo();
    await eventually(async () => t.equal((await read()).title,STORY+"abc","next undo removes the burst before the pause"),3);
    await undo();
    await eventually(async () => t.equal((await read()).title,STORY,"last undo removes the first burst"),3);
    await expectAvailability(false,true,"all typing undone");
  });

  await t.test("story: a typing burst in a caption is one step, typing after a pause is another", async () => {
    await fresh(first,STORY);
    await tab("Captions");
    const text = async () => (await read()).fields.cues[0].text;
    await caretToEnd("#cue-text-0");
    await typeKeys("abc");
    await eventually(async () => t.equal(await text(),"s1 cueabc","typed caption"),3);
    // A real wait, as above: longer than the 900 ms merge window.
    await delay(1100);
    await typeKeys("de");
    await eventually(async () => t.equal(await text(),"s1 cueabcde","typed caption"),3);
    await undo();
    await eventually(async () => t.equal(await text(),"s1 cueabc","undo removes only the second burst"),3);
    await expectAvailability(true,true,"one burst left");
    await undo("keys");
    await eventually(async () => t.equal(await text(),"s1 cue","undo removes the first burst"),3);
    await expectAvailability(false,true,"all typing undone");
    await redo(); await redo("keys");
    await eventually(async () => t.equal(await text(),"s1 cueabcde","redo restores both bursts"),3);
  });

  await t.test("story: a new edit after undo clears redo", async () => {
    await fresh(first,STORY);
    await field("Story title","Kept");
    const kept = await eventually(async () => { const now = await state(); t.equal(now.title,"Kept","first edit"); return now; });
    await t.clickSelector('[aria-label="Move later"]');
    await eventually(async () => t.equal(sources(await state()),[B,A,C],"second edit"));
    await undo();
    await expectState(kept,"after undo");
    await expectAvailability(true,true,"redo available after undo");
    await tab("Audio");
    await toggle("Normalise audio");
    const branched = await eventually(async () => { const now = await state(); t.equal(now.segments[0].normalise,true,"new edit"); return now; });
    await expectAvailability(true,false,"redo cleared by the new edit");
    await redo("keys");
    await expectState(branched,"Ctrl+Shift+Z does nothing once redo is cleared");
    await undo("keys");
    await expectState(kept,"undo of the new edit returns to the kept state, not the discarded branch");
  });

  await t.test("story: switching theme adds no history entry and keeps undo/redo availability", async () => {
    await fresh(first,STORY);
    const theme = () => t.evaluate("JSON.stringify([localStorage.getItem('clipr-appearance'),document.documentElement.classList.contains('dark')])");
    const original = (await t.evaluate("localStorage.getItem('clipr-appearance')")) || "system";
    async function switchBoth(label, undoable, redoable) {
      const before = await state();
      for (const [name,dark] of [["Light",false],["Dark",true]]) {
        await t.clickSelector(`.appearance button[aria-label="${name} appearance"]`);
        await t.waitFor(`localStorage.getItem('clipr-appearance')===${q(name.toLowerCase())} && document.documentElement.classList.contains('dark')===${dark}`,5,name+" theme applied");
        await expectAvailability(undoable,redoable,`${label}, ${name} theme`);
        await expectState(before,`${label}, ${name} theme`);
      }
    }
    await switchBoth("no history",false,false);
    await field("Story title","Themed");
    await t.clickSelector('[aria-label="Move later"]');
    await eventually(async () => t.equal(sources(await state()),[B,A,C],"edits applied"));
    await switchBoth("two steps to undo",true,false);
    await undo();
    await switchBoth("one undo, one redo",true,true);
    // The theme switches in between added nothing: one undo and one redo are exactly what is left.
    await undo("keys");
    await expectAvailability(false,true,"after the second undo");
    await redo(); await redo();
    await expectAvailability(true,false,"after two redos");
    t.equal(await theme(),q(["dark",true]),"theme unaffected by undo and redo");
    await t.clickSelector(`.appearance button[aria-label="${original[0].toUpperCase()+original.slice(1)} appearance"]`);
  });

  await t.test("story: undo and redo keep preview, readout and timeline in step", async () => {
    await fresh(first,STORY);
    const cuesFor = r => r.rail.map(item => ({showCaptions:true,cues:range(item.source)[1]<=9 ? [{text:"s1 cue",start:5.5,end:7}] : []}));
    const check = async (label, source, caption) => {
      const r = await eventually(async () => {
        const now = await read();
        try {
          checkStory(now,cuesFor(now));
          t.near(now.video.time,source,.06,"preview source time");
          t.equal(now.shownCaptions,caption ? [caption] : [],"preview caption");
        } catch (error) { throw Error(`${label}: ${error.message}`); }
        return now;
      });
      return r;
    };
    await t.setValue('input[aria-label="Timeline playhead"]',"1.5");
    await check("scrubbed to 1.5 s",6.5,"s1 cue");
    await field("Source start (s)","6");
    await check("after trimming the start to 6",7.5,null);
    await undo();
    await check("after undoing the trim",6.5,"s1 cue");
    await redo("keys");
    await check("after redoing the trim",7.5,null);
    await undo("keys");
    await check("trim undone again",6.5,"s1 cue");
    await field("Playback speed","0.5");
    await check("after slowing segment 1 to 0.5x",5.75,"s1 cue");
    await undo();
    await check("after undoing the speed change",6.5,"s1 cue");
    await redo();
    await check("after redoing the speed change",5.75,"s1 cue");
    await undo("keys");
    // Removing the first segment puts output 1.5 s inside the old second segment.
    await t.clickSelector('[aria-label="Remove segment"]');
    await check("after removing segment 1",21.5,null);
    await undo();
    await check("after undoing the removal",6.5,"s1 cue");
    await redo("keys");
    await check("after redoing the removal",21.5,null);
    await undo();
    // A late playhead, then an edit that makes the story shorter than the playhead.
    await t.setValue('input[aria-label="Timeline playhead"]',"14");
    await check("scrubbed to 14 s",44,null);
    await selectSegment(1);
    await consistent("second segment selected",null);
    await t.clickSelector('[aria-label="Remove segment"]');
    await consistent("after removing the middle segment with the playhead beyond it",null);
    await undo();
    await consistent("after undoing that removal",null);
    await redo();
    await consistent("after redoing that removal",null);
  });

  // ---------------------------------------------------------------- highlight editor

  await t.test("highlight: trim (field, keyboard handle) undoes and redoes, cues keep their source moment", async () => {
    await fresh(first,HIGHLIGHT);
    const initial = await state();
    t.equal([initial.rail[0].source,initial.total],["Source 0:10.00–0:20.00","0:10.00 output"],"seeded cut");
    await tab("Captions");
    await t.click("Add cue");
    await eventually(async () => t.equal((await read()).fields.cues.length,1,"cue added"),3);
    await t.setValue("#cue-text-0","hello");
    await eventually(async () => t.equal((await read()).fields.cues[0].text,"hello","cue text"),3);
    await tab("Video");
    await roundTrip("trim start by field","button",() => field("Source start (s)","11"),(before,after) => {
      t.equal([after.rail[0].source,after.total,after.sub],["Source 0:11.00–0:20.00","0:09.00 output","Highlight · 0:09.00"],"cut");
      t.equal([after.fields.cues[0].start,after.fields.cues[0].end],["-1","1"],"cue shifted with the start");
      t.equal(before.fields.cues[0].start,"0","cue started at 0 before the trim");
    });
    await roundTrip("trim end by handle keys","keys",async () => {
      await t.focus(handle(1,"end"));
      await t.key("ArrowLeft",{vk:37,modifiers:SHIFT});
      await t.key("ArrowLeft",{vk:37,modifiers:SHIFT});
    },(before,after) => t.equal([after.rail[0].source,after.total],["Source 0:11.00–0:18.00","0:07.00 output"],"cut"));
  });

  await t.test("highlight: preview follows the cut start through edit, undo and redo when the playhead was never scrubbed", async () => {
    await fresh(first,HIGHLIGHT);
    const problems = [];
    const check = async (label, source) => {
      try {
        await eventually(async () => {
          const now = await read();
          try { checkHighlight(now); t.near(now.video.time,source,.06,"preview source time"); }
          catch (error) { throw Error(`${label}: ${error.message}`); }
        },3);
      } catch (error) { problems.push(error.message); }
    };
    await check("fresh editor",10);
    await field("Source start (s)","11");
    await check("after moving the start later (10 -> 11)",11);
    await undo();
    await check("after undoing the later start",10);
    await redo();
    await check("after redoing the later start",11);
    await undo("keys");
    await field("Source start (s)","8");
    await check("after moving the start earlier (10 -> 8)",8);
    await undo("keys");
    await check("after undoing the earlier start",10);
    t.assert(!problems.length,problems.join(" || "));
  });

  await t.test("highlight: caption edits (add cue, text, template, position) undo and redo", async () => {
    await fresh(first,HIGHLIGHT);
    await tab("Captions");
    await roundTrip("add cue","button",() => t.click("Add cue"),(before,after) =>
      t.equal(after.fields.cues,[{text:"",start:"0",end:"2",mode:"verbatim"}],"new cue"));
    await roundTrip("caption text","keys",async () => { await caretToEnd("#cue-text-0"); await typeKeys("hello"); },(before,after) => {
      t.equal(after.fields.cues[0].text,"hello","cue text");
      t.equal(after.captionTrack.map(i => i.title),["hello"],"caption track title");
    });
    await roundTrip("template","button",() => field("Template","bold"),(before,after) => t.equal(after.fields.template,"bold","template"));
    await roundTrip("position","keys",() => field("Position","upper"),(before,after) => t.equal(after.fields.position,"upper","position"));
  });

  await t.test("highlight: layout change undoes and redoes", async () => {
    await fresh(first,HIGHLIGHT);
    await tab("Layout");
    const framing = async expected => eventually(async () => t.equal((await read()).framing,expected,"preview framing class"),3);
    await roundTrip("layout","button",() => field("Layout","fit"),(before,after) => {
      t.equal([before.fields.layout,after.fields.layout],["center","fit"],"layout");
    },phase => framing(phase==="undo" ? "framing-center" : "framing-fit"));
    await roundTrip("layout again","keys",() => field("Layout","split"),(before,after) => t.equal(after.fields.layout,"split","layout"));
  });

  await t.test("highlight: audio toggle undoes and redoes", async () => {
    await fresh(first,HIGHLIGHT);
    await tab("Audio");
    await roundTrip("normalise on","button",() => toggle("Normalise audio"),(before,after) => t.equal(after.fields.normalise,true,"normalise"));
    await roundTrip("normalise off","keys",() => toggle("Normalise audio"),(before,after) => t.equal(after.fields.normalise,false,"normalise"));
  });

  await t.test("highlight: title change undoes and redoes", async () => {
    await fresh(first,HIGHLIGHT);
    await roundTrip("title","button",() => field("Title","Renamed highlight"),(before,after) =>
      t.equal([after.title,after.heading],["Renamed highlight","Renamed highlight"],"title field and header"));
    await roundTrip("empty title","keys",() => field("Title",""),(before,after) =>
      t.equal([after.title,after.heading],["","Untitled highlight"],"title field and header"));
  });

  await t.test("highlight: one trim drag is exactly one undo step", async () => {
    await fresh(first,HIGHLIGHT);
    const initial = await state();
    await field("Title","Before drag");
    const preDrag = await eventually(async () => { const now = await state(); t.equal(now.title,"Before drag","prior edit"); return now; });
    const width = (await read()).trackWidth, grip = await t.rect(handle(1,"start"));
    await t.drag({x:grip.cx,y:grip.cy},{x:grip.cx+100,y:grip.cy},20);
    const expected = Math.round((10+100/width*10)*100)/100;
    const dragged = await eventually(async () => {
      const now = await state();
      t.near(Number(now.fields.start),expected,.03,"source start after dragging 100 px right");
      return now;
    });
    await consistent("after the trim drag");
    await undo();
    await expectState(preDrag,"one undo returns to the state before the drag");
    await expectAvailability(true,true,"after undoing the drag");
    await consistent("after undoing the trim drag");
    await undo("keys");
    await expectState(initial,"second undo goes back past the earlier edit");
    await expectAvailability(false,true,"at the start");
    await redo("keys"); await redo();
    await expectState(dragged,"two redos restore the dragged trim");
    await consistent("after redoing the trim drag");
  });

  await t.test("highlight: typing bursts in the title and a caption are one step each, a pause splits them", async () => {
    await fresh(first,HIGHLIGHT);
    const title = await t.labelled("Title");
    await caretToEnd(title);
    await typeKeys("abc");
    await eventually(async () => t.equal((await read()).title,HIGHLIGHT+"abc","typed title"),3);
    // A real wait: keystrokes merge within 900 ms, so the next burst must start later than that.
    await delay(1100);
    await typeKeys("de");
    await eventually(async () => t.equal((await read()).title,HIGHLIGHT+"abcde","typed title"),3);
    await undo();
    await eventually(async () => t.equal((await read()).title,HIGHLIGHT+"abc","undo removes only the burst after the pause"),3);
    await undo("keys");
    await eventually(async () => t.equal((await read()).title,HIGHLIGHT,"undo removes the first burst"),3);
    await expectAvailability(false,true,"title typing undone");
    await tab("Captions");
    await t.click("Add cue");
    await eventually(async () => t.equal((await read()).fields.cues.length,1,"cue added"),3);
    await expectAvailability(true,false,"adding a cue clears redo");
    const text = async () => (await read()).fields.cues[0].text;
    await caretToEnd("#cue-text-0");
    await typeKeys("hey");
    await eventually(async () => t.equal(await text(),"hey","typed caption"),3);
    await undo();
    await eventually(async () => t.equal(await text(),"","one undo removes the whole caption burst"),3);
    await undo("keys");
    await eventually(async () => t.equal((await read()).fields.cues.length,0,"next undo removes the cue"),3);
    await expectAvailability(false,true,"all undone");
  });

  await t.test("highlight: a new edit after undo clears redo", async () => {
    await fresh(first,HIGHLIGHT);
    await field("Title","Kept");
    const kept = await eventually(async () => { const now = await state(); t.equal(now.title,"Kept","first edit"); return now; });
    await field("Source end (s)","18");
    await eventually(async () => t.equal((await state()).total,"0:08.00 output","second edit"));
    await undo("keys");
    await expectState(kept,"after undo");
    await expectAvailability(true,true,"redo available after undo");
    await tab("Layout");
    await field("Layout","fit");
    const branched = await eventually(async () => { const now = await state(); t.equal(now.fields.layout,"fit","new edit"); return now; });
    await expectAvailability(true,false,"redo cleared by the new edit");
    await redo("keys");
    await expectState(branched,"Ctrl+Shift+Z does nothing once redo is cleared");
    await undo();
    await expectState(kept,"undo of the new edit returns to the kept state");
  });

  await t.test("highlight: switching theme adds no history entry and keeps undo/redo availability", async () => {
    await fresh(first,HIGHLIGHT);
    const original = (await t.evaluate("localStorage.getItem('clipr-appearance')")) || "system";
    async function switchBoth(label, undoable, redoable) {
      const before = await state();
      for (const [name,dark] of [["Dark",true],["Light",false]]) {
        await t.clickSelector(`.appearance button[aria-label="${name} appearance"]`);
        await t.waitFor(`localStorage.getItem('clipr-appearance')===${q(name.toLowerCase())} && document.documentElement.classList.contains('dark')===${dark}`,5,name+" theme applied");
        await expectAvailability(undoable,redoable,`${label}, ${name} theme`);
        await expectState(before,`${label}, ${name} theme`);
      }
    }
    await switchBoth("no history",false,false);
    await field("Title","Themed");
    await field("Source end (s)","18");
    await eventually(async () => t.equal((await state()).total,"0:08.00 output","edits applied"));
    await switchBoth("two steps to undo",true,false);
    await undo("keys");
    await switchBoth("one undo, one redo",true,true);
    await undo();
    await expectAvailability(false,true,"after the second undo");
    await t.clickSelector(`.appearance button[aria-label="${original[0].toUpperCase()+original.slice(1)} appearance"]`);
  });

  await t.test("highlight: undo and redo keep preview, readout and timeline in step", async () => {
    await fresh(first,HIGHLIGHT);
    await tab("Captions");
    await t.click("Add cue");
    await eventually(async () => t.equal((await read()).fields.cues.length,1,"cue added"),3);
    await t.setValue("#cue-text-0","hello");
    await tab("Video");
    const check = async (label, source, caption) => eventually(async () => {
      const now = await read();
      try {
        checkHighlight(now);
        if (source!==null) t.near(now.video.time,source,.06,"preview source time");
        if (caption!==undefined) t.equal(now.shownCaptions,caption ? [caption] : [],"preview caption");
      } catch (error) { throw Error(`${label}: ${error.message}`); }
      return now;
    });
    await t.setValue('input[aria-label="Timeline playhead"]',"1.5");
    await check("scrubbed to 1.5 s",11.5,"hello");
    // Later start: the cue stays on source 10-12, so output 1.5 s (source 13.5) is past it.
    await field("Source start (s)","12");
    await check("after trimming the start to 12",13.5,null);
    await undo();
    await check("after undoing the trim",11.5,"hello");
    await redo("keys");
    await check("after redoing the trim",13.5,null);
    await undo("keys");
    await check("trim undone again",11.5,"hello");
    // Earlier start: output 1.5 s is now source 9.5, before the cue.
    await field("Source start (s)","8");
    await check("after trimming the start to 8",9.5,null);
    await undo();
    await check("after undoing the earlier start",11.5,"hello");
    await redo();
    await check("after redoing the earlier start",9.5,null);
    await undo();
    // A playhead beyond the new end.
    await t.setValue('input[aria-label="Timeline playhead"]',"9");
    await check("scrubbed to 9 s",19,null);
    await field("Source end (s)","15");
    await check("after trimming the end below the playhead",null);
    await undo("keys");
    await check("after undoing the end trim",null);
    await redo("keys");
    await check("after redoing the end trim",null);
  });

  // ---------------------------------------------------------------- isolation between editors and projects

  await t.test("history does not leak between clips, projects or editor instances; leaving discards unsaved edits", async () => {
    await fresh(first,STORY);
    const story = await state();
    await field("Story title","Leaky");
    await t.clickSelector('[aria-label="Move later"]');
    const edited = await eventually(async () => { const now = await state(); t.equal([now.title,sources(now)],["Leaky",[B,A,C]],"edits applied"); return now; });
    await undo();
    await expectAvailability(true,true,"edited story has undo and redo");
    const undone = await state();
    // Leaving with unsaved edits asks first. Cancel keeps the editor and its history.
    await t.click("Back to clips");
    await t.waitFor(dialogOpen,5,"discard dialog");
    t.equal(await t.evaluate("document.querySelector('dialog[open] h2').textContent"),"Discard unsaved changes?","dialog title");
    await t.click("Cancel","dialog[open] button");
    await t.waitFor("!"+dialogOpen,5,"dialog closed");
    await expectState(undone,"state kept after cancelling the leave");
    await expectAvailability(true,true,"history kept after cancelling the leave");
    await redo();
    await expectState(edited,"redo still works after cancelling the leave");
    // Discard and open the other clip of the same project.
    await t.click("Back to clips");
    await t.waitFor(dialogOpen,5,"discard dialog");
    await t.click("Discard changes","dialog[open] button");
    await t.waitFor("!document.querySelector('.editorWorkspace') && Boolean(document.querySelector('.candidate'))",10,"clip list");
    await editClip(HIGHLIGHT);
    const highlight = await state();
    await expectAvailability(false,false,"other clip opens with empty history");
    t.equal([highlight.title,highlight.rail[0].source],[HIGHLIGHT,"Source 0:10.00–0:20.00"],"other clip untouched");
    await t.blur();
    await t.key("z",{code:"KeyZ",vk:90,modifiers:CTRL});
    await t.key("Z",{code:"KeyZ",vk:90,modifiers:CTRL|SHIFT});
    await expectState(highlight,"undo/redo shortcuts change nothing in the other clip");
    // Another project, without reloading the page. (Ctrl+Z above marks the editor dirty, see the last test,
    // so a discard dialog may appear here; it is answered through the UI.)
    await t.click("Projects",".breadcrumbs button");
    await t.waitFor(`${dialogOpen} || Boolean(document.querySelector('.projectCard'))`,10,"dashboard or dialog");
    if (await t.evaluate(dialogOpen)) await t.click("Discard changes","dialog[open] button");
    await t.waitFor(`Boolean([...document.querySelectorAll('.projectCard')].find(c => c.textContent.includes(${q(second.title)})))`,20,"project card");
    await t.evaluate(`[...document.querySelectorAll('.projectCard')].find(c => c.textContent.includes(${q(second.title)})).click()`);
    await t.waitFor("Boolean(document.querySelector('.candidate'))",20,"clip list");
    await editClip("Other story "+stamp);
    const other = await state();
    await expectAvailability(false,false,"other project's story opens with empty history");
    t.equal([other.title,sources(other),other.total],["Other story "+stamp,["0:01.00–0:04.00","0:50.00–0:52.00"],"5.00 s output"],"other project's story untouched");
    await t.click("Back to clips");
    await t.waitFor("!document.querySelector('.editorWorkspace') && Boolean(document.querySelector('.candidate'))",10,"clip list without a dialog (nothing was edited)");
    await editClip("Other highlight "+stamp);
    await expectAvailability(false,false,"other project's highlight opens with empty history");
    t.equal((await state()).rail[0].source,"Source 0:30.00–0:36.00","other project's highlight untouched");
    // Back to the first story: unsaved edits were discarded, so it shows the saved (seeded) state with no history.
    await switchProject(first);
    await editClip(STORY);
    await expectState(story,"first story reopens in its saved state");
    await expectAvailability(false,false,"first story reopens with empty history");
    const saved = (await api.get("projects/"+first.id)).clips.find(clip => clip.timeline.title===STORY);
    t.assert(saved,"the server still has the seeded story title (the discarded edit was never saved)");
    t.equal(saved.timeline.segments.map(s => s.startSeconds),[5,20,40],"server order unchanged");
  });

  await t.test("saving closes the editor; reopening shows the saved edit with empty history", async () => {
    await fresh(second,"Other story "+stamp);
    await field("Story title","Saved story "+stamp);
    await t.clickSelector('[aria-label="Move later"]');
    const edited = await eventually(async () => { const now = await state(); t.equal(sources(now),["0:50.00–0:52.00","0:01.00–0:04.00"],"edits applied"); return now; });
    await t.click("Save changes");
    await t.waitFor("!document.querySelector('.editorWorkspace') && Boolean(document.querySelector('.candidate'))",20,"clip list after saving");
    const saved = (await api.get("projects/"+second.id)).clips.find(clip => clip.timeline.title==="Saved story "+stamp);
    t.assert(saved,"saved title on the server");
    t.equal(saved.timeline.segments.map(s => s.startSeconds),[50,1],"saved order on the server");
    await editClip("Saved story "+stamp);
    await expectState(edited,"reopened story shows what was saved");
    await expectAvailability(false,false,"history does not survive saving");
    await t.blur();
    await t.key("z",{code:"KeyZ",vk:90,modifiers:CTRL});
    await expectState(edited,"Ctrl+Z after reopening does not revert the saved edit");
  });

  // ---------------------------------------------------------------- shortcuts

  await t.test("shortcuts: Ctrl+Y redoes; Ctrl+Z inside a text field leaves the editor history alone", async () => {
    await fresh(first,HIGHLIGHT);
    const initial = await state();
    await field("Source end (s)","18");
    const edited = await eventually(async () => { const now = await state(); t.equal(now.total,"0:08.00 output","edit applied"); return now; });
    const title = await t.labelled("Title");
    await caretToEnd(title);
    await t.key("z",{code:"KeyZ",vk:90,modifiers:CTRL});
    await expectState(edited,"Ctrl+Z while typing in the title field");
    await expectAvailability(true,false,"history untouched by Ctrl+Z in a field");
    await undo("keys");
    await expectState(initial,"Ctrl+Z outside a field undoes");
    await t.blur();
    await t.key("y",{code:"KeyY",vk:89,modifiers:CTRL});
    await expectState(edited,"Ctrl+Y redoes");
    await expectAvailability(true,false,"after Ctrl+Y");
  });

  for (const [kind,title] of [["story",STORY],["highlight",HIGHLIGHT]]) {
    await t.test(`${kind}: Ctrl+Z / Ctrl+Shift+Z with empty history change nothing and do not mark the editor as edited`, async () => {
      await fresh(first,title);
      const initial = await state();
      await expectAvailability(false,false,"fresh editor");
      await t.blur();
      await t.key("z",{code:"KeyZ",vk:90,modifiers:CTRL});
      await t.key("Z",{code:"KeyZ",vk:90,modifiers:CTRL|SHIFT});
      await expectState(initial,"shortcuts with nothing to undo or redo");
      await expectAvailability(false,false,"still no history");
      await t.click("Back to clips");
      await t.waitFor(`${dialogOpen} || !document.querySelector('.editorWorkspace')`,10,"clip list or dialog");
      const asked = await t.evaluate(dialogOpen);
      // Leave the page clean for the next test before asserting.
      if (asked) await t.click("Discard changes","dialog[open] button");
      t.assert(!asked,"nothing was edited, yet leaving asked \"Discard unsaved changes?\"");
    });
  }
});
