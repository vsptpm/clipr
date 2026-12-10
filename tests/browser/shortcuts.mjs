// Keyboard shortcuts in the story and highlight editors (apps/web/app/editor-tools.tsx useEditorShortcuts).
// Every key here is a real DevTools key event. Expectations follow the shortcut code and the product list:
// shortcuts act when no field is focused, leave fields alone (except Save), and never hit unrelated controls.
import {suite, seedProject, api, CTRL, SHIFT, META, delay} from "./driver.mjs";

await suite("shortcuts", async t => {
  const stamp = Date.now();
  const project = await seedProject("Shortcuts "+stamp,{
    clips:[{title:"Cut Alpha",startSeconds:20,endSeconds:26},{title:"Cut Beta",startSeconds:40,endSeconds:45}],
    stories:[
      {title:"Story Main",segments:[{startSeconds:10,endSeconds:14},{startSeconds:30,endSeconds:36,playbackSpeed:2},{startSeconds:50,endSeconds:52}]},
      {title:"Story Solo",segments:[{startSeconds:5,endSeconds:9}]},
      {title:"Story Save",segments:[{startSeconds:5,endSeconds:8},{startSeconds:40,endSeconds:43}]},
    ]});
  const seeded = title => project.clips.find(clip => clip.timeline.title===title);
  const q = JSON.stringify;

  // ---- helpers -------------------------------------------------------------------------------------------------
  const STATE = `(() => {
    const one = s => document.querySelector(s);
    const v = one('.editMonitor video'), range = one('input[aria-label="Timeline playhead"]');
    const rail = [...document.querySelectorAll('.storySegments > li > button')];
    const readout = one('.timeReadout')?.textContent ?? '';
    const stamp = text => { const m = /(\\d+):(\\d+\\.\\d+)/.exec(text || ''); return m ? Number(m[1])*60+Number(m[2]) : null; };
    const parts = readout.split('·');
    return {
      editor:Boolean(one('.editorPanels')), video:Boolean(v), paused:v ? v.paused : null, ct:v ? v.currentTime : null,
      seeking:v ? v.seeking : null, readout, output:stamp(parts[0]), source:stamp(parts[1]),
      slider:range ? Number(range.value) : null, rulerClock:one('.rulerControl span')?.textContent ?? null,
      segs:rail.length, selected:rail.findIndex(b => b.getAttribute('aria-pressed')==='true'),
      ranges:rail.map(b => b.querySelector('small')?.textContent),
      heading:one('.editorBar h1')?.textContent ?? null, sub:one('.editorBar h1 + span')?.textContent ?? null,
      cut:one('.singleSegment small')?.textContent ?? null,
      undo:one('[aria-label=Undo]') ? !one('[aria-label=Undo]').disabled : null,
      redo:one('[aria-label=Redo]') ? !one('[aria-label=Redo]').disabled : null,
      play:one('.monitorControls button')?.textContent.trim() ?? null, live:one('.monitorControls span')?.textContent ?? null,
      dialog:Boolean(one('dialog[open]')), alert:one('.editor [role=alert]')?.textContent ?? null,
      tab:one('.inspectorTabs [role=tab][aria-selected=true]')?.textContent ?? null,
      focus:document.activeElement ? document.activeElement.tagName+(document.activeElement.getAttribute('role') ? '['+document.activeElement.getAttribute('role')+']' : '') : null,
    };
  })()`;
  const state = () => t.evaluate(STATE);
  // Two animation frames: every state update queued by a key event has been rendered.
  const settle = () => t.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done(true))))");
  const READY = `(() => { const v = document.querySelector('.editMonitor video'), save = document.querySelector('.editorBar button.primary');
    return Boolean(v) && v.readyState>=1 && !v.seeking && Boolean(save) && !save.disabled; })()`;
  const ready = () => t.waitFor(READY,30,"editor preview and timeline ready");

  async function edit(title) {
    await t.openProject(project.title);
    await t.evaluate("localStorage.removeItem('clipr-editor-panels')");
    const card = `[...document.querySelectorAll('.candidate')].find(c => c.textContent.includes(${q(title)}))`;
    await t.waitFor(`Boolean(${card})`,20,"clip card "+title);
    await t.evaluate(`[...${card}.querySelectorAll('button')].find(b => b.textContent.trim()==='Edit').click()`);
    await t.waitFor("Boolean(document.querySelector('.editorPanels'))",20,"editor");
    await ready();
    await t.blur();
  }
  const press = {
    space:(modifiers = 0) => t.key(" ",{code:"Space",vk:32,modifiers,text:" "}),
    k:() => t.key("k",{code:"KeyK",vk:75,text:"k"}),
    left:(modifiers = 0) => t.key("ArrowLeft",{vk:37,modifiers}),
    right:(modifiers = 0) => t.key("ArrowRight",{vk:39,modifiers}),
    del:() => t.key("Delete",{vk:46}),
    back:() => t.key("Backspace",{vk:8}),
    z:(modifiers = CTRL) => t.key(modifiers&SHIFT ? "Z" : "z",{code:"KeyZ",vk:90,modifiers}),
    y:(modifiers = CTRL) => t.key("y",{code:"KeyY",vk:89,modifiers}),
    s:(modifiers = CTRL) => t.key("s",{code:"KeyS",vk:83,modifiers}),
  };
  const tab = name => t.click(name,".inspectorTabs [role=tab]");
  const PANEL = ".inspectorPanel:not([hidden]) ";
  const focusOf = selector => t.evaluate(`(() => { const e = document.querySelector(${q(selector)}); e.focus(); return document.activeElement===e; })()`);
  async function focusOn(selector, label = selector) {
    await t.waitFor(`Boolean(document.querySelector(${q(selector)}))`,10,label);
    t.assert(await focusOf(selector),`could not focus ${label}`);
  }
  const field = selector => t.evaluate(`(() => { const e = document.querySelector(${q(selector)});
    let start = null, end = null; try { start = e.selectionStart; end = e.selectionEnd; } catch {}
    return {value:e.value,start,end,checked:e.checked,focused:document.activeElement===e}; })()`);
  // Record what the app did with each keydown. Registered after the editor's listener, so it sees its verdict.
  // It also swallows Ctrl/Meta+S afterwards so an unhandled one can never reach the browser's own Save dialog.
  const probe = () => t.evaluate(`(() => { window.__marker = ${stamp}; window.__keys = [];
    if (!window.__probe) { window.__probe = true; window.addEventListener('keydown',e => {
      window.__keys.push({key:e.key,ctrl:e.ctrlKey,meta:e.metaKey,shift:e.shiftKey,prevented:e.defaultPrevented});
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase()==='s') e.preventDefault(); }); } return true; })()`);
  const keysSeen = () => t.evaluate("window.__keys");
  const clipNow = async id => (await api.get("projects/"+project.id)).clips.find(clip => clip.id===id);
  async function waitRevision(id, revision) {
    for (let i=0; i<100; i++) { const clip = await clipNow(id); if (clip.revision>=revision) return clip; await delay(100); }
    throw Error(`clip ${id} never reached revision ${revision}`);
  }
  const playing = label => t.waitFor(`(() => { const v = document.querySelector('.editMonitor video'); return Boolean(v) && !v.paused &&
    document.querySelector('.monitorControls button').textContent.trim()==='Pause'; })()`,10,label);
  const stopped = (label, text) => t.waitFor(`(() => { const v = document.querySelector('.editMonitor video'); return Boolean(v) && v.paused &&
    document.querySelector('.monitorControls button').textContent.trim()===${q(text)}; })()`,10,label);

  // Expected source second for an output second, from the seeded mapping.
  const main = seeded("Story Main").timeline.mapping;
  function storySource(output) {
    const cut = main.segments.find(item => output<item.outputEndSeconds) ?? main.segments.at(-1);
    return Math.min(cut.sourceEndSeconds,cut.sourceStartSeconds+Math.max(0,output-cut.outputStartSeconds)*cut.effectiveSpeed);
  }
  async function expectPlayhead(output, source, label) {
    try {
      await t.waitFor(`(() => { const s = ${STATE}; return s.video && !s.seeking && Math.abs(s.output-${output})<0.011 &&
        Math.abs(s.source-${source})<0.011 && Math.abs(s.slider-${output})<0.011 && Math.abs(s.ct-${source})<0.06; })()`,8,label);
    } catch (error) {
      const now = await state();
      throw Error(`${label}: expected output ${output} s / source ${source} s, got readout "${now.readout}", slider ${now.slider}, video.currentTime ${now.ct}`);
    }
  }
  // Keys must leave playback, the playhead, the segment list and the editor history alone.
  async function untouched(base, label) {
    await settle();
    const now = await state();
    t.equal({paused:now.paused,readout:now.readout,segs:now.segs,redo:now.redo},
      {paused:base.paused,readout:base.readout,segs:base.segs,redo:base.redo},label);
  }

  // ---- play / pause --------------------------------------------------------------------------------------------
  await t.test("story: Space and K toggle playback when no control is focused", async () => {
    await edit("Story Main");
    let now = await state();
    t.equal([now.paused,now.play,now.live,now.focus],[true,"Play source sequence","Source preview","BODY"],"initial state");
    await press.space();
    await playing("Space starts playback");
    await t.waitFor(`document.querySelector('.monitorControls span').textContent==='Playing segment 1 of 3'`,10,"playing label");
    await press.k();
    await stopped("K pauses","Play source sequence");
    t.equal((await state()).live,"Source preview","label after pause");
    await press.k();
    await playing("K starts playback");
    await press.space();
    await stopped("Space pauses","Play source sequence");
  });

  await t.test("highlight: Space and K toggle playback when no control is focused", async () => {
    await edit("Cut Alpha");
    const now = await state();
    t.equal([now.paused,now.play,now.focus],[true,"Play source highlight","BODY"],"initial state");
    await press.space();
    await playing("Space starts playback");
    await press.k();
    await stopped("K pauses","Play source highlight");
    await press.k();
    await playing("K starts playback");
    await press.space();
    await stopped("Space pauses","Play source highlight");
  });

  // ---- seeking -------------------------------------------------------------------------------------------------
  await t.test("story: arrows seek the output playhead 1 s, Shift+arrows 5 s, clamped at 0 and the total", async () => {
    await edit("Story Main");
    const total = main.durationSeconds;
    t.near(total,9,.01,"seeded story length");
    await expectPlayhead(0,storySource(0),"start");
    let at = 0;
    const steps = [["right",0,1],["right",SHIFT,5],["right",0,1],["right",SHIFT,5],["right",0,1],["left",0,-1],
      ["left",SHIFT,-5],["left",SHIFT,-5],["left",0,-1]];
    for (const [direction,modifiers,delta] of steps) {
      await press[direction](modifiers);
      at = Math.min(total,Math.max(0,at+delta));
      await expectPlayhead(at,storySource(at),`${modifiers ? "Shift+" : ""}Arrow${direction} -> ${at} s`);
    }
    t.equal(at,0,"walk ends clamped at 0");
    // A second cut at double speed: output 6 s is source 34 s.
    await press.right(); await press.right(SHIFT);
    await expectPlayhead(6,34,"output 6 s maps into the 2x segment");
    t.equal((await state()).rulerClock,"0:06.00","ruler clock");
    await press.right(CTRL);
    await settle();
    await expectPlayhead(6,34,"Ctrl+ArrowRight is not a seek");
    t.assert((await state()).paused,"seeking does not start playback");
  });

  await t.test("highlight: arrows seek the output playhead 1 s, Shift+arrows 5 s, clamped at 0 and the cut length", async () => {
    await edit("Cut Alpha");
    await expectPlayhead(0,20,"start");
    let at = 0;
    for (const [direction,modifiers,delta] of [["right",0,1],["right",SHIFT,5],["right",0,1],["left",0,-1],["left",SHIFT,-5],["left",0,-1],
      ["right",SHIFT,5],["right",SHIFT,5],["left",SHIFT,-5],["left",SHIFT,-5]]) {
      await press[direction](modifiers);
      at = Math.min(6,Math.max(0,at+delta));
      await expectPlayhead(at,20+at,`${modifiers ? "Shift+" : ""}Arrow${direction} -> ${at} s`);
    }
    t.equal(at,0,"walk ends clamped at 0");
    await press.right(CTRL);
    await settle();
    await expectPlayhead(0,20,"Ctrl+ArrowRight is not a seek");
  });

  // ---- delete --------------------------------------------------------------------------------------------------
  await t.test("story: Delete removes the selected segment, and is a no-op once one segment remains", async () => {
    await edit("Story Main");
    const first = await state();
    t.equal([first.segs,first.selected,first.sub],[3,0,"Story · 3 segments"],"initial segments");
    await t.evaluate("document.querySelectorAll('.storySegments > li > button')[1].click()");
    await t.waitFor(`(${STATE}).selected===1`,5,"second segment selected");
    await t.blur();
    await press.del();
    await t.waitFor(`(${STATE}).segs===2`,5,"Delete removed a segment");
    let now = await state();
    t.equal(now.ranges,[first.ranges[0],first.ranges[2]],"the selected (second) segment is the one removed");
    t.equal([now.selected,now.sub],[0,"Story · 2 segments"],"selection moves to the previous segment");
    await ready();
    // With focus on the segment's own button in the rail, Delete still removes it.
    await t.evaluate("document.querySelectorAll('.storySegments > li > button')[1].click()");
    await focusOn(".storySegments > li:nth-child(2) > button","second rail segment");
    await press.del();
    await t.waitFor(`(${STATE}).segs===1`,5,"Delete on the focused selected segment removed it");
    now = await state();
    t.equal(now.ranges,[first.ranges[0]],"first segment remains");
    await ready();
    await t.blur();
    await press.del();
    await settle();
    now = await state();
    t.equal([now.segs,now.alert,now.redo],[1,null,false],"Delete with one segment left changes nothing");
    t.assert(await t.evaluate("document.querySelector('[aria-label=\"Remove segment\"]').disabled"),"Remove button disabled with one segment");
    // Exactly two history steps exist: the no-op Delete did not add one.
    await press.z(); await t.waitFor(`(${STATE}).segs===2`,5,"first undo");
    await press.z(); await t.waitFor(`(${STATE}).segs===3`,5,"second undo");
    now = await state();
    t.equal([now.undo,now.ranges],[false,first.ranges],"both removals undone and nothing else to undo");
  });

  await t.test("story with a single segment: Delete does nothing", async () => {
    await edit("Story Solo");
    const before = await state();
    await press.del();
    await settle();
    const now = await state();
    t.equal([now.segs,now.ranges,now.undo,now.redo,now.alert,now.editor],[1,before.ranges,false,false,null,true],"unchanged after Delete");
  });

  await t.test("highlight: Delete does nothing (no segment to remove)", async () => {
    await edit("Cut Alpha");
    const before = await state();
    await press.del();
    await settle();
    let now = await state();
    t.equal([now.cut,now.heading,now.undo,now.redo,now.alert,now.editor,now.readout],
      [before.cut,"Cut Alpha",false,false,null,true,before.readout],"unchanged after Delete");
    await focusOn(".segmentBody","highlight block");
    await press.del();
    await settle();
    now = await state();
    t.equal([now.cut,now.undo,now.editor],[before.cut,false,true],"unchanged after Delete on the highlight block");
  });

  // ---- undo / redo ---------------------------------------------------------------------------------------------
  const segments = (count, label) => t.waitFor(`(${STATE}).segs===${count}`,5,label);
  await t.test("story: Ctrl+Z undoes, Ctrl+Shift+Z and Ctrl+Y redo, Meta variants behave the same", async () => {
    await edit("Story Main");
    await press.z(); await press.y(); await press.z(CTRL|SHIFT);
    await settle();
    let now = await state();
    t.equal([now.segs,now.undo,now.redo],[3,false,false],"undo and redo with empty history do nothing");
    await t.click("Duplicate");
    await segments(4,"duplicate added");
    await t.blur();
    for (const [name,run,expected] of [["Ctrl+Z",() => press.z(),3],["Ctrl+Shift+Z",() => press.z(CTRL|SHIFT),4],
      ["Ctrl+Z again",() => press.z(),3],["Ctrl+Y",() => press.y(),4],["Meta+Z",() => press.z(META),3],
      ["Meta+Shift+Z",() => press.z(META|SHIFT),4],["Meta+Z again",() => press.z(META),3],["Meta+Y",() => press.y(META),4]]) {
      await run();
      await segments(expected,name);
      now = await state();
      t.equal([now.undo,now.redo],[expected===4,expected===3],`Undo/Redo buttons after ${name}`);
    }
    await press.z(SHIFT);
    await settle();
    t.equal((await state()).segs,4,"Shift+Z alone is not undo");
  });

  await t.test("highlight: Ctrl+Z undoes, Ctrl+Shift+Z and Ctrl+Y redo, Meta variants behave the same", async () => {
    await edit("Cut Alpha");
    const title = await t.labelled("Title");
    await t.setValue(title,"Cut Alpha renamed");
    const heading = (text, label) => t.waitFor(`(${STATE}).heading===${q(text)}`,5,label);
    await heading("Cut Alpha renamed","title edit");
    await t.blur();
    for (const [name,run,undone] of [["Ctrl+Z",() => press.z(),true],["Ctrl+Shift+Z",() => press.z(CTRL|SHIFT),false],
      ["Ctrl+Z again",() => press.z(),true],["Ctrl+Y",() => press.y(),false],["Meta+Z",() => press.z(META),true],
      ["Meta+Shift+Z",() => press.z(META|SHIFT),false],["Meta+Z again",() => press.z(META),true],["Meta+Y",() => press.y(META),false]]) {
      await run();
      await heading(undone ? "Cut Alpha" : "Cut Alpha renamed",name);
      const now = await state();
      t.equal([now.undo,now.redo],[!undone,undone],`Undo/Redo buttons after ${name}`);
    }
  });

  // ---- save ----------------------------------------------------------------------------------------------------
  async function saved(id, revision, label) {
    await t.waitFor("!document.querySelector('.editorPanels')",15,label+": editor closes after saving");
    const clip = await waitRevision(id,revision);
    t.equal(clip.revision,revision,label+": revision");
    const page = await t.evaluate("({marker:window.__marker,path:location.pathname+location.search,keys:window.__keys})");
    t.equal(page.marker,stamp,label+": page was not reloaded");
    const hit = page.keys.filter(item => item.key.toLowerCase()==="s");
    t.assert(hit.length===1 && hit[0].prevented,label+": the browser default for the save key was prevented: "+q(hit));
    return clip;
  }

  await t.test("story: Ctrl+S and Meta+S save the edited timeline and bump the revision without leaving the page", async () => {
    const id = seeded("Story Save").id;
    const before = await clipNow(id);
    await edit("Story Save");
    const path = await t.evaluate("location.pathname+location.search");
    await t.click("Duplicate");
    await segments(3,"duplicate added");
    await ready();
    await t.blur();
    await probe();
    await press.s();
    let clip = await saved(id,before.revision+1,"Ctrl+S");
    t.equal(clip.timeline.segments.length,3,"persisted segment count after Ctrl+S");
    t.near(clip.timeline.mapping.durationSeconds,9,.05,"persisted mapping length");
    t.equal(await t.evaluate("location.pathname+location.search"),path,"same URL after Ctrl+S");
    await t.waitFor("document.body.innerText.includes('Changes saved')",10,"saved toast");

    await edit("Story Save");
    await press.del();
    await segments(2,"Delete removed the selected segment");
    await ready();
    await probe();
    await press.s(META);
    clip = await saved(id,before.revision+2,"Meta+S");
    t.equal(clip.timeline.segments.length,2,"persisted segment count after Meta+S");
  });

  await t.test("story: Ctrl+S still saves while typing in a text field", async () => {
    const id = seeded("Story Save").id;
    const before = await clipNow(id);
    await edit("Story Save");
    const title = await t.labelled("Story title");
    await focusOn(title,"Story title");
    await t.evaluate(`document.querySelector(${q(title)}).select()`);
    await t.typeText("Story Save typed");
    await t.waitFor(`(${STATE}).heading==='Story Save typed'`,5,"typed title");
    await probe();
    t.equal((await state()).focus,"INPUT","focus stays in the field");
    await press.s();
    const clip = await saved(id,before.revision+1,"Ctrl+S in a text field");
    t.equal(clip.timeline.title,"Story Save typed","persisted title");
  });

  await t.test("highlight: Ctrl+S saves from a number field and a select, Meta+S saves too", async () => {
    const id = seeded("Cut Beta").id;
    const before = await clipNow(id);
    await edit("Cut Beta");
    const end = await t.labelled("Source end (s)");
    await focusOn(end,"Source end");
    await t.evaluate(`document.querySelector(${q(end)}).select()`);
    await t.key("4",{code:"Digit4",vk:52,text:"4"});
    await t.key("4",{code:"Digit4",vk:52,text:"4"});
    await t.waitFor(`document.querySelector(${q(end)}).value==='44' && (${STATE}).cut.includes('0:44.00')`,5,"typed source end");
    await probe();
    await press.s();
    let clip = await saved(id,before.revision+1,"Ctrl+S in a number field");
    t.equal([clip.timeline.startSeconds,clip.timeline.endSeconds],[40,44],"persisted cut");

    await edit("Cut Beta");
    await tab("Layout");
    await focusOn(PANEL+"select","Layout select");
    await t.setValue(PANEL+"select","fit");
    await probe();
    t.equal((await state()).focus,"SELECT","focus stays in the select");
    await press.s();
    clip = await saved(id,before.revision+2,"Ctrl+S in a select");
    t.equal(clip.timeline.framing?.mode,"fit","persisted layout");

    await edit("Cut Beta");
    await t.setValue(await t.labelled("Title"),"Cut Beta meta");
    await t.waitFor(`(${STATE}).heading==='Cut Beta meta'`,5,"title edit");
    await t.blur();
    await probe();
    await press.s(META);
    clip = await saved(id,before.revision+3,"Meta+S");
    t.equal(clip.timeline.title,"Cut Beta meta","persisted title");
  });

  // ---- fields keep their keys ----------------------------------------------------------------------------------
  async function fieldsKeepKeys(story) {
    await edit(story ? "Story Main" : "Cut Alpha");
    // One history step, and a playhead away from both ends, so any leaked shortcut is visible.
    if (story) { await t.click("Duplicate"); await segments(4,"duplicate added"); await ready(); }
    else { await tab("Audio"); await t.clickSelector(PANEL+"input[type=checkbox]"); await t.waitFor(`(${STATE}).undo===true`,5,"audio edit"); await tab("Video"); }
    await t.blur();
    await press.right();
    await t.waitFor(`(() => { const s = ${STATE}; return s.output===1 && !s.seeking; })()`,8,"playhead at 1 s");
    let base = await state();
    t.equal([base.paused,base.redo,base.undo],[true,false,true],"baseline");
    // The editor's handler calls preventDefault on every shortcut it acts on; inside a field it must claim none.
    await probe();
    const unclaimed = async label => { const seen = await keysSeen();
      t.assert(seen.length>0,label+": keys were delivered");
      t.equal(seen.filter(item => item.prevented).map(item => item.key),[],label+": keys claimed by the shortcut handler"); };

    // Text field.
    const title = await t.labelled(story ? "Story title" : "Title");
    await focusOn(title,"title field");
    const original = (await field(title)).value, n = original.length;
    await t.evaluate(`document.querySelector(${q(title)}).setSelectionRange(${n},${n})`);
    await press.space();
    t.equal((await field(title)).value,original+" ","Space types a space in the text field");
    await untouched(base,"Space in text field");
    await press.k();
    t.equal((await field(title)).value,original+" k","K types a letter in the text field");
    await untouched(base,"K in text field");
    await press.left();
    t.equal((await field(title)).start,n+1,"ArrowLeft moves the caret in the text field");
    await untouched(base,"ArrowLeft in text field");
    await press.left(SHIFT);
    let caret = await field(title);
    t.equal([caret.start,caret.end],[n,n+1],"Shift+ArrowLeft extends the selection in the text field");
    await untouched(base,"Shift+ArrowLeft in text field");
    await press.right();
    t.equal((await field(title)).start,n+1,"ArrowRight moves the caret in the text field");
    await untouched(base,"ArrowRight in text field");
    await press.del();
    t.equal((await field(title)).value,original+" ","Delete removes the next character in the text field");
    await untouched(base,"Delete in text field");
    await press.z();
    await untouched(base,"Ctrl+Z in text field is not an editor undo");
    await press.z(META);
    await untouched(base,"Meta+Z in text field is not an editor undo");
    t.assert((await field(title)).focused,"text field keeps focus");
    await unclaimed("text field");

    // Number field.
    const start = await t.labelled("Source start (s)");
    await focusOn(start,"Source start");
    await t.evaluate(`document.querySelector(${q(start)}).select()`);
    const typed = story ? "11" : "21";
    for (const digit of typed) await t.key(digit,{code:"Digit"+digit,vk:48+Number(digit),text:digit});
    await t.waitFor(`document.querySelector(${q(start)}).value===${q(typed)}`,5,"digits typed into the number field");
    await ready();
    base = await state();
    t.equal([base.paused,base.redo,base.output],[true,false,1],"baseline after the number edit");
    for (const [name,run] of [["Space",() => press.space()],["K",() => press.k()],["ArrowLeft",() => press.left()],
      ["ArrowRight",() => press.right()],["Shift+ArrowRight",() => press.right(SHIFT)],["Delete",() => press.del()]]) {
      await run();
      await untouched(base,name+" in number field");
      t.equal((await field(start)).value,typed,name+" leaves the number as typed");
    }
    // Ctrl+Z here is the field's own undo: it may rewrite the number (a normal field edit), so the check is that
    // the editor's handler did not claim the key and no segment or redo step appeared.
    await press.z();
    await settle(); await ready();
    await unclaimed("number field");
    const after = await state();
    t.equal([after.segs,after.redo,after.paused],[base.segs,false,true],"Ctrl+Z in number field is not an editor undo");
    t.assert((await field(start)).focused,"number field keeps focus");

    // Textarea.
    await tab("Captions");
    await t.click("Add cue",PANEL+"button");
    await focusOn("#cue-text-0","cue textarea");
    base = await state();
    await press.space();
    await press.k();
    t.equal((await field("#cue-text-0")).value," k","Space and K type into the textarea");
    await untouched(base,"Space and K in textarea");
    await press.left();
    t.equal((await field("#cue-text-0")).start,1,"ArrowLeft moves the caret in the textarea");
    await untouched(base,"ArrowLeft in textarea");
    await press.right(SHIFT);
    caret = await field("#cue-text-0");
    t.equal([caret.start,caret.end],[1,2],"Shift+ArrowRight selects in the textarea");
    await untouched(base,"Shift+ArrowRight in textarea");
    await press.left();
    await press.del();
    t.equal((await field("#cue-text-0")).value," ","Delete removes the next character in the textarea");
    await untouched(base,"Delete in textarea");
    await press.z();
    await untouched(base,"Ctrl+Z in textarea is not an editor undo");
    await unclaimed("textarea");

    // Select.
    await tab("Layout");
    const select = PANEL+"select";
    await focusOn(select,"Layout select");
    base = await state();
    const options = await t.evaluate(`[...document.querySelector(${q(select)}).options].map(o => o.value)`);
    // Start from the segment's current layout; the list order follows the layout names, not the default.
    const first = options.indexOf((await field(select)).value);
    t.assert(first>=0 && first<options.length-1,"select starts on an option with a next one");
    // macOS leaves horizontal arrows alone on a collapsed native select. The
    // contract here is that editor shortcuts do not intercept keys in controls;
    // native popup-menu selection itself is outside this headless CDP check.
    const mac = process.platform==="darwin";
    await press.right();
    await t.waitFor(`document.querySelector(${q(select)}).value===${q(options[mac ? first : first+1])}`,5,"ArrowRight retains native select behaviour");
    await untouched(base,"ArrowRight in select");
    await press.left();
    await t.waitFor(`document.querySelector(${q(select)}).value===${q(options[first])}`,5,"ArrowLeft retains native select behaviour");
    await untouched(base,"ArrowLeft in select");
    await press.k();
    await untouched(base,"K in select");
    await press.del();
    await untouched(base,"Delete in select");
    await press.z();
    await untouched(base,"Ctrl+Z in select is not an editor undo");
    await press.space();
    await untouched(base,"Space in select");
    await unclaimed("select");
    await t.key("Escape",{vk:27});
    await settle();
    t.assert((await state()).editor,"editor still open");
  }
  await t.test("story: Space, K, arrows, Delete and Ctrl+Z stay with the focused text, number, textarea and select field", () => fieldsKeepKeys(true));
  await t.test("highlight: Space, K, arrows, Delete and Ctrl+Z stay with the focused text, number, textarea and select field", () => fieldsKeepKeys(false));

  // ---- other controls keep their keys --------------------------------------------------------------------------
  await t.test("story: Space on a focused button, checkbox or menu activates only that control", async () => {
    await edit("Story Main");
    const toggle = '[aria-label="Inspector panel"]';
    await focusOn(toggle);
    await press.space();
    await t.waitFor(`document.querySelector(${q(toggle)}).getAttribute('aria-pressed')==='false'`,5,"Space pressed the panel button");
    await settle();
    t.assert((await state()).paused,"Space on the panel button did not start playback");
    await press.space();
    await t.waitFor(`document.querySelector(${q(toggle)}).getAttribute('aria-pressed')==='true'`,5,"Space pressed the panel button again");
    t.assert((await state()).paused,"still paused");

    await focusOn(".storySegments > li:nth-child(2) > button","second rail segment");
    await press.space();
    await t.waitFor(`(${STATE}).selected===1`,5,"Space selected the focused segment");
    await settle();
    t.assert((await state()).paused,"Space on a segment did not start playback");

    await focusOn("details.shortcuts > summary","shortcut help");
    await press.space();
    await t.waitFor("document.querySelector('details.shortcuts').open",5,"Space opened the shortcut help");
    await settle();
    t.assert((await state()).paused,"Space on the help menu did not start playback");
    await press.space();
    await t.waitFor("!document.querySelector('details.shortcuts').open",5,"Space closed the shortcut help");

    await tab("Audio");
    await focusOn(PANEL+"input[type=checkbox]","Normalise audio");
    await press.space();
    await t.waitFor(`document.querySelector(${q(PANEL+"input[type=checkbox]")}).checked`,5,"Space ticked the checkbox");
    await settle();
    t.assert((await state()).paused,"Space on a checkbox did not start playback");

    // On the play button itself, Space must toggle once, not twice.
    await ready();
    await focusOn(".monitorControls button","play button");
    await press.space();
    await playing("Space on the play button starts playback");
    await settle();
    t.assert(!(await state()).paused,"playback was not toggled back by the shortcut");
    await press.space();
    await stopped("Space on the play button pauses","Play source sequence");
  });

  await t.test("highlight: Space on a focused button or checkbox activates only that control", async () => {
    await edit("Cut Alpha");
    const toggle = '[aria-label="Source cut panel"]';
    await focusOn(toggle);
    await press.space();
    await t.waitFor(`document.querySelector(${q(toggle)}).getAttribute('aria-pressed')==='false'`,5,"Space pressed the panel button");
    await settle();
    t.assert((await state()).paused,"Space on the panel button did not start playback");
    await press.space();
    await t.waitFor(`document.querySelector(${q(toggle)}).getAttribute('aria-pressed')==='true'`,5,"Space pressed the panel button again");
    await tab("Audio");
    await focusOn(PANEL+"input[type=checkbox]","Normalise audio");
    await press.space();
    await t.waitFor(`document.querySelector(${q(PANEL+"input[type=checkbox]")}).checked`,5,"Space ticked the checkbox");
    await settle();
    t.assert((await state()).paused,"Space on a checkbox did not start playback");
    await focusOn(".monitorControls button","play button");
    await press.space();
    await playing("Space on the play button starts playback");
    await settle();
    t.assert(!(await state()).paused,"playback was not toggled back by the shortcut");
    await press.space();
    await stopped("Space on the play button pauses","Play source highlight");
  });

  // Native keyboard step of a range input like the playhead's, measured on a detached copy outside the editor.
  async function nativeRangeStep(max) {
    await t.evaluate(`(() => { const e = document.createElement('input'); e.type = 'range'; e.min = 0; e.max = ${max}; e.step = 'any';
      e.value = 1; e.id = 'probe-range'; document.body.append(e); e.focus(); })()`);
    await press.right();
    const step = await t.evaluate("(() => { const e = document.getElementById('probe-range'); const v = Number(e.value)-1; e.remove(); return v; })()");
    t.assert(step>0,"probe range moved natively");
    return step;
  }

  async function arrowsOnControls(story) {
    await edit(story ? "Story Main" : "Cut Alpha");
    const total = story ? main.durationSeconds : 6;
    await press.right();
    await t.waitFor(`(() => { const s = ${STATE}; return s.output===1 && !s.seeking; })()`,8,"playhead at 1 s");
    const at = async (output, label) => { await settle(); await ready(); await settle(); t.near((await state()).output,output,.011,label); };

    // Tabs.
    await focusOn(".inspectorTabs [role=tab][aria-selected=true]","selected tab");
    await press.right();
    await t.waitFor(`(() => { const s = ${STATE}; return s.tab==='Layout' && s.focus==='BUTTON[tab]'; })()`,5,"ArrowRight moved to the Layout tab");
    await at(1,"ArrowRight on a tab did not seek");
    await press.left();
    await t.waitFor(`(${STATE}).tab==='Video'`,5,"ArrowLeft moved back to the Video tab");
    await at(1,"ArrowLeft on a tab did not seek");
    await press.left(SHIFT);
    await t.waitFor(`(${STATE}).tab==='Audio'`,5,"Shift+ArrowLeft wrapped to the Audio tab");
    await at(1,"Shift+ArrowLeft on a tab did not seek");

    // Trim handle: 0.1 s per arrow, 1 s with Shift, on the source edge.
    const handle = ".segmentBlock:nth-child(1) .trimHandle.end";
    const value = () => t.evaluate(`Number(document.querySelector(${q(handle)}).getAttribute('aria-valuenow'))`);
    const edge = await value();
    await focusOn(handle,"trim handle");
    await press.left();
    await t.waitFor(`Math.abs(Number(document.querySelector(${q(handle)}).getAttribute('aria-valuenow'))-${edge-.1})<0.001`,5,"ArrowLeft trimmed 0.1 s");
    await at(1,"ArrowLeft on a trim handle did not seek");
    await press.left(SHIFT);
    await t.waitFor(`Math.abs(Number(document.querySelector(${q(handle)}).getAttribute('aria-valuenow'))-${edge-1.1})<0.001`,5,"Shift+ArrowLeft trimmed 1 s");
    await at(1,"Shift+ArrowLeft on a trim handle did not seek");
    await press.right();
    await t.waitFor(`Math.abs(Number(document.querySelector(${q(handle)}).getAttribute('aria-valuenow'))-${edge-1})<0.001`,5,"ArrowRight trimmed back 0.1 s");
    await at(1,"ArrowRight on a trim handle did not seek");
    t.equal((await state()).focus,"SPAN[slider]","trim handle keeps focus");

    // Playhead range: the slider's own step, once.
    const nowTotal = Number(await t.evaluate(`document.querySelector('input[aria-label="Timeline playhead"]').max`));
    const step = await nativeRangeStep(nowTotal);
    const range = 'input[aria-label="Timeline playhead"]';
    await focusOn(range,"playhead range");
    const before = (await state()).slider;
    await press.right();
    await t.waitFor(`Math.abs((${STATE}).slider-${before})>1e-6`,5,"ArrowRight moved the playhead range");
    await settle(); await ready(); await settle();
    let now = await state();
    t.near(now.slider-before,step,.011,`ArrowRight on the playhead range moves it by its own step (total ${nowTotal}, was ${total})`);
    t.near(now.output,before+step,.011,"readout follows the range");
    await press.left();
    await settle(); await ready(); await settle();
    now = await state();
    t.near(now.slider,before,.011,"ArrowLeft on the playhead range steps back once");

    if (!story) {
      // Another slider in the inspector: it moves, the playhead does not.
      await tab("Layout");
      const crop = PANEL+"input[type=range]";
      await focusOn(crop,"crop centre");
      const centre = Number((await field(crop)).value);
      await press.right();
      await t.waitFor(`Number(document.querySelector(${q(crop)}).value)>${centre}`,5,"ArrowRight moved the crop slider");
      await at(before,"ArrowRight on the crop slider did not seek");
      await press.left(SHIFT);
      await at(before,"Shift+ArrowLeft on the crop slider did not seek");
    }
  }
  await t.test("story: arrows on tabs, a trim handle and the playhead range move that control, not the playhead by 1 s", () => arrowsOnControls(true));
  await t.test("highlight: arrows on tabs, trim handle, playhead range and crop slider move that control, not the playhead by 1 s", () => arrowsOnControls(false));

  // ---- Delete / Backspace and unrelated controls ---------------------------------------------------------------
  const targets = [
    ["an unrelated toolbar button",async () => { await focusOn('[aria-label="Inspector panel"]'); }],
    ["an inspector tab",async () => { await focusOn(".inspectorTabs [role=tab][aria-selected=true]","selected tab"); }],
    ["a trim handle of another segment",async () => { await focusOn(".segmentBlock:nth-child(2) .trimHandle.start","trim handle"); }],
    ["the playhead range",async () => { await focusOn('input[aria-label="Timeline playhead"]'); }],
    ["a checkbox",async () => { await tab("Audio"); await focusOn(PANEL+"input[type=checkbox]","Normalise audio"); }],
    ["the open shortcut-help menu",async () => { await t.clickSelector("details.shortcuts > summary");
      await t.waitFor("document.querySelector('details.shortcuts').open",5,"help open"); await focusOn("details.shortcuts > summary"); }],
  ];

  await t.test("story: Backspace never removes a segment (no focus, button, tab, sliders, checkbox, help menu)", async () => {
    await edit("Story Main");
    const before = await state();
    await press.back();
    await settle();
    t.equal((await state()).ranges,before.ranges,"Backspace with nothing focused");
    for (const [name,focus] of targets) {
      await focus();
      await press.back();
      await settle();
      const now = await state();
      t.equal([now.ranges,now.undo,now.editor],[before.ranges,false,true],"Backspace on "+name);
    }
  });

  for (const [name,focus] of targets) {
    await t.test(`story: Delete with focus on ${name} does not remove the selected segment`, async () => {
      await edit("Story Main");
      const before = await state();
      await focus();
      const focused = (await state()).focus;
      await press.del();
      await settle();
      const now = await state();
      t.assert(now.segs===before.segs,`Delete with focus on ${name} (${focused}) removed a segment: ${before.segs} -> ${now.segs} segments, `+
        `left ${q(now.ranges)}`);
      t.equal([now.ranges,now.undo],[before.ranges,false],"timeline untouched");
    });
  }

  await t.test("story: with the discard dialog open, Delete, undo, seek, play and save shortcuts do nothing", async () => {
    const id = seeded("Story Main").id;
    const saved = await clipNow(id);
    await edit("Story Main");
    await t.click("Duplicate");
    await segments(4,"duplicate added");
    await ready();
    await press.right();
    await t.waitFor(`(() => { const s = ${STATE}; return s.output===1 && !s.seeking; })()`,8,"playhead at 1 s");
    const base = await state();
    await t.click("Back to clips");
    await t.waitFor("Boolean(document.querySelector('dialog[open]'))",5,"discard dialog");
    await probe();
    for (const [name,run] of [["Delete",() => press.del()],["Backspace",() => press.back()],["Ctrl+Z",() => press.z()],
      ["Meta+Z",() => press.z(META)],["ArrowLeft",() => press.left()],["Shift+ArrowRight",() => press.right(SHIFT)],
      ["K",() => press.k()],["Ctrl+S",() => press.s()]]) {
      await run();
      await untouched(base,name+" behind the dialog");
      const now = await state();
      t.equal([now.dialog,now.editor,now.alert],[true,true,null],name+" leaves the dialog open");
    }
    // Space on the focused Cancel button presses Cancel, nothing else.
    t.equal(await t.evaluate("document.activeElement.textContent.trim()"),"Cancel","dialog starts on Cancel");
    await press.space();
    await t.waitFor("!document.querySelector('dialog')",5,"Space on Cancel closed the dialog");
    await untouched(base,"after cancelling");
    t.equal((await clipNow(id)).revision,saved.revision,"nothing was saved");
    // The editor's shortcuts work again once the dialog is gone.
    await t.blur();
    await press.z();
    await segments(3,"Ctrl+Z works after the dialog closes");
  });

  // ---- outside the editors -------------------------------------------------------------------------------------
  const everyKey = [["Space",() => press.space()],["K",() => press.k()],["ArrowLeft",() => press.left()],["ArrowRight",() => press.right()],
    ["Shift+ArrowRight",() => press.right(SHIFT)],["Delete",() => press.del()],["Backspace",() => press.back()],["Ctrl+Z",() => press.z()],
    ["Ctrl+Shift+Z",() => press.z(CTRL|SHIFT)],["Ctrl+Y",() => press.y()],["Ctrl+S",() => press.s()],["Meta+S",() => press.s(META)]];
  async function inert(label) {
    await t.blur();
    await probe();
    const path = await t.evaluate("location.pathname+location.search");
    for (const [,run] of everyKey) await run();
    await settle();
    const seen = await keysSeen();
    t.equal(seen.length,everyKey.length,label+": keys delivered");
    t.equal(seen.filter(item => item.prevented).map(item => item.key),[],label+": no key was claimed by a shortcut handler");
    const page = await t.evaluate("({path:location.pathname+location.search,marker:window.__marker,editor:Boolean(document.querySelector('.editorPanels')),dialog:Boolean(document.querySelector('dialog[open]'))})");
    t.equal(page,{path,marker:stamp,editor:false,dialog:false},label+": page unchanged");
  }

  await t.test("shortcuts do nothing on the dashboard, the project page, or after leaving an editor", async () => {
    const before = await api.get("projects/"+project.id);
    const snapshot = detail => detail.clips.map(clip => [clip.id,clip.revision,clip.decision]);
    await t.open("/");
    await t.waitFor("Boolean(document.querySelector('.projectCard'))",30,"dashboard");
    const cards = await t.evaluate("document.querySelectorAll('.projectCard').length");
    await inert("dashboard");
    t.equal(await t.evaluate("document.querySelectorAll('.projectCard').length"),cards,"project cards unchanged");

    await t.openProject(project.title);
    await inert("project page");
    t.equal(await t.evaluate("document.querySelectorAll('.candidate').length"),before.clips.length,"clip cards unchanged");

    await edit("Story Main");
    await t.click("Back to clips");
    await t.waitFor("!document.querySelector('.editorPanels') && Boolean(document.querySelector('.candidate'))",10,"back on the clip list");
    await inert("after leaving the editor");
    t.equal(snapshot(await api.get("projects/"+project.id)),snapshot(before),"no clip was changed");
  });

  // ---- help and labelling --------------------------------------------------------------------------------------
  async function help(story) {
    await edit(story ? "Story Main" : "Cut Alpha");
    t.assert(!await t.evaluate("document.querySelector('details.shortcuts').open"),"help starts closed");
    const summary = await t.evaluate(`(() => { const s = document.querySelector('details.shortcuts > summary');
      return [s.getAttribute('aria-label'),s.getAttribute('title')]; })()`);
    t.equal(summary,["Keyboard shortcuts","Keyboard shortcuts"],"help button name");
    await t.clickSelector("details.shortcuts > summary");
    await t.waitFor("document.querySelector('details.shortcuts').open && document.querySelector('details.shortcuts dl').offsetParent!==null",5,"help open and visible");
    const command = await t.evaluate("/Mac|iPhone|iPad/.test(navigator.platform) ? '⌘' : 'Ctrl'");
    const rows = await t.evaluate("[...document.querySelectorAll('details.shortcuts dl > div')].map(row => [row.querySelector('dt kbd').textContent,row.querySelector('dd').textContent])");
    t.equal(rows,[["Space or K","Play or pause"],["← →","Seek 1 s (Shift: 5 s)"],[command+"+Z","Undo"],[command+"+Shift+Z","Redo"],
      [command+"+S","Save changes"],...(story ? [["Delete","Remove selected segment"]] : []),["← → on a trim handle","Trim 0.1 s (Shift: 1 s)"]],"listed shortcuts");
    t.equal(await t.evaluate("document.querySelector('details.shortcuts .hint').textContent"),"Shortcuts pause while you type in a field.","field note");
    const labels = await t.evaluate(`(() => { const a = s => { const e = document.querySelector(s); return e ? [e.getAttribute('aria-keyshortcuts'),e.getAttribute('title')] : null; };
      return {undo:a('[aria-label=Undo]'),redo:a('[aria-label=Redo]'),save:a('.editorBar button.primary'),remove:a('[aria-label="Remove segment"]')}; })()`);
    t.equal(labels.undo,["Control+Z",`Undo (${command}+Z)`],"Undo button");
    t.equal(labels.redo,["Control+Shift+Z",`Redo (${command}+Shift+Z)`],"Redo button");
    t.equal(labels.save,["Control+S",`Save changes (${command}+S)`],"Save button");
    t.equal(labels.remove,story ? ["Delete","Remove segment (Delete)"] : null,"Remove segment button");
  }
  await t.test("story: the shortcut help lists every shortcut and Undo/Redo/Save/Remove expose aria-keyshortcuts", () => help(true));
  await t.test("highlight: the shortcut help lists every shortcut (no Delete) and Undo/Redo/Save expose aria-keyshortcuts", () => help(false));
});
