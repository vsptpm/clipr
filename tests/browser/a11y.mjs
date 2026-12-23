// Editor accessibility and navigation fixes: trim handle limits (UIX-002), arrow keys on a focused button (UIX-003),
// the unsaved-changes flag after undoing everything (UIX-004), the monitor's volume control (UIX-005) and deep links
// to a project and its tab (UIX-008). Generated footage only; no provider request.
import {suite, seedProject, api, API, WEB, FIXTURE_SECONDS, CTRL, SHIFT} from "./driver.mjs";

await suite("a11y", async t => {
  const stamp = Date.now();
  const q = JSON.stringify;
  const title = "A11y "+stamp;
  const CUT = "A11y cut "+stamp, STORY = "A11y story "+stamp;
  const project = await seedProject(title,{
    clips:[{title:CUT,startSeconds:20,endSeconds:26}],
    stories:[{title:STORY,segments:[{startSeconds:10,endSeconds:14},{startSeconds:30,endSeconds:36}]}]});

  // ---- helpers -------------------------------------------------------------------------------------------------
  // Two animation frames: every state update queued by the last event has been rendered.
  const settle = () => t.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done(true))))");
  const dialogOpen = "Boolean(document.querySelector('dialog[open]'))";
  const readout = () => t.evaluate("document.querySelector('.timeReadout').textContent");
  async function edit(name) {
    await t.openProject(title);
    const card = `[...document.querySelectorAll('.candidate')].find(c => c.textContent.includes(${q(name)}))`;
    await t.waitFor(`Boolean(${card})`,20,"clip card "+name);
    await t.evaluate(`[...${card}.querySelectorAll('button')].find(b => b.textContent.trim()==='Edit').click()`);
    await t.waitFor("Boolean(document.querySelector('.editorPanels'))",20,"editor");
    await t.waitFor("(() => { const v = document.querySelector('.editMonitor video'); return Boolean(v) && v.readyState>=1 && !v.seeking; })()",30,"preview metadata");
    await t.blur();
  }
  const focusOn = async (selector, label = selector) => {
    await t.waitFor(`Boolean(document.querySelector(${q(selector)}))`,10,label);
    t.assert(await t.evaluate(`(() => { const e = document.querySelector(${q(selector)}); e.focus(); return document.activeElement===e; })()`),"could not focus "+label);
  };
  const right = (modifiers = 0) => t.key("ArrowRight",{vk:39,modifiers});
  const left = (modifiers = 0) => t.key("ArrowLeft",{vk:37,modifiers});
  // Record every keydown after the app's own listener has seen it, so a test can wait for the key and read the verdict.
  const probe = () => t.evaluate(`(() => { window.__a11yKeys = [];
    if (!window.__a11yProbe) { window.__a11yProbe = true;
      window.addEventListener('keydown',e => window.__a11yKeys.push({key:e.key,prevented:e.defaultPrevented})); } return true; })()`);
  const handles = () => t.evaluate(`[...document.querySelectorAll('.storyTrack .trimHandle')].map(e => ({
    name:e.getAttribute('aria-label'),end:e.classList.contains('end'),
    min:e.getAttribute('aria-valuemin'),max:e.getAttribute('aria-valuemax'),now:e.getAttribute('aria-valuenow')}))`);
  /** Leave the editor by "Back to clips" and say whether the discard dialog was shown. A shown dialog is answered. */
  async function leaveAsked() {
    await settle();
    await t.click("Back to clips");
    await t.waitFor(`${dialogOpen} || !document.querySelector('.editorPanels')`,10,"clip list or discard dialog");
    const asked = await t.evaluate(dialogOpen);
    if (asked) {
      await t.click("Discard changes","dialog[open] button");
      await t.waitFor("!document.querySelector('.editorPanels') && !document.querySelector('dialog')",10,"clip list after discarding");
    }
    return asked;
  }

  // ---- UIX-002 -------------------------------------------------------------------------------------------------
  await t.test("UIX-002: both trim handles expose minimum, maximum and current value in source seconds", async () => {
    const duration = (await api.get("projects/"+project.id)).duration;
    t.assert(duration>=52,"source duration from the API: "+duration);
    function check(list, expected, context) {
      t.equal(list.length,expected.length,context+": trim handles");
      list.forEach((handle,index) => {
        const [min,now,max] = expected[index];
        for (const key of ["min","max","now"])
          t.assert(handle[key]!==null && handle[key]!=="" && Number.isFinite(Number(handle[key])),`${context}: ${handle.name} aria-value${key} is ${handle[key]}`);
        t.equal([Number(handle.min),Number(handle.now),Number(handle.max)],[min,now,max],`${context}: ${handle.name} min, now, max`);
        t.assert(Number(handle.min)<=Number(handle.now) && Number(handle.now)<=Number(handle.max),`${context}: ${handle.name} value inside its limits`);
      });
    }
    await edit(CUT);
    check(await handles(),[[0,20,26],[20,26,duration]],"highlight");
    // The limits follow a trim: one second off the end by keyboard moves the start handle's maximum with it.
    await focusOn(".storyTrack .trimHandle.end","end handle");
    await left(SHIFT);
    await t.waitFor("document.querySelector('.storyTrack .trimHandle.end').getAttribute('aria-valuenow')==='25'",10,"end trimmed to 25 s");
    check(await handles(),[[0,20,25],[20,25,duration]],"highlight after a trim");
    t.assert(await leaveAsked(),"the trim left an unsaved draft");

    await edit(STORY);
    check(await handles(),[[0,10,14],[10,14,duration],[0,30,36],[30,36,duration]],"story");
    t.assert(!(await leaveAsked()),"reading the handles is not an edit");
  });

  // ---- UIX-003 -------------------------------------------------------------------------------------------------
  async function arrowsLeavePlayhead(story) {
    await edit(story ? STORY : CUT);
    await right();
    await t.waitFor("document.querySelector('.timeReadout').textContent.startsWith('Output 0:01.00')",10,"ArrowRight with nothing focused seeks 1 s");
    await t.waitFor("!document.querySelector('.editMonitor video').seeking",10,"seek finished");
    const before = await readout();
    const targets = [
      ["a plain button",story ? '[aria-label="Segments panel"]' : '[aria-label="Source cut panel"]'],
      ["the selected timeline block",".storyTrack .segmentBody"],
      ["the shortcut-help summary","details.shortcuts > summary"],
      ["the skip link","a.skipLink"],
    ];
    for (const [name,selector] of targets) {
      await focusOn(selector,name);
      await probe();
      await right(); await right(SHIFT); await left();
      await t.waitFor("window.__a11yKeys.length===3",5,"three arrow keys delivered on "+name);
      await settle();
      const keys = await t.evaluate("window.__a11yKeys");
      t.equal(keys.map(item => item.key),["ArrowRight","ArrowRight","ArrowLeft"],"keys seen on "+name);
      t.equal(keys.filter(item => item.prevented).length,0,"no arrow key was claimed by the seek shortcut on "+name);
      t.equal(await readout(),before,"playhead unchanged with focus on "+name);
      t.assert(await t.evaluate(`document.activeElement===document.querySelector(${q(selector)})`),name+" keeps focus");
    }
    t.assert(!(await t.evaluate("document.querySelector('details.shortcuts').open")),"arrow keys did not open the shortcut list");
    // The shortcut is still there once nothing is focused.
    await t.blur();
    await right();
    await t.waitFor("document.querySelector('.timeReadout').textContent.startsWith('Output 0:02.00')",10,"ArrowRight seeks again after focus leaves the button");
    t.assert(!(await leaveAsked()),"seeking is not an edit");
  }
  await t.test("UIX-003: highlight editor: arrow keys leave the playhead alone while a button, summary or link has focus", () => arrowsLeavePlayhead(false));
  await t.test("UIX-003: story editor: arrow keys leave the playhead alone while a button, summary or link has focus", () => arrowsLeavePlayhead(true));

  // ---- UIX-004 -------------------------------------------------------------------------------------------------
  async function undoClearsPrompt(story) {
    const name = story ? STORY : CUT;
    await edit(name);
    const field = await t.labelled(story ? "Story title" : "Title");
    t.assert(field,"title field");
    const undoDisabled = "document.querySelector('[aria-label=Undo]').disabled";
    t.assert(await t.evaluate(undoDisabled),"fresh editor has nothing to undo");
    await t.setValue(field,name+" edited");
    await t.waitFor("!"+undoDisabled,5,"the edit is undoable");
    // Edited: leaving asks. Cancel keeps the draft.
    await settle();
    await t.click("Back to clips");
    await t.waitFor(dialogOpen,10,"discard dialog while edited");
    t.equal(await t.evaluate("document.querySelector('dialog[open] h2').textContent"),"Discard unsaved changes?","dialog title");
    await t.click("Cancel","dialog[open] button");
    await t.waitFor("!document.querySelector('dialog')",5,"dialog closed");
    t.equal(await t.evaluate(`document.querySelector(${q(field)}).value`),name+" edited","draft kept after Cancel");
    // Undo everything, then redo: edited again.
    await t.clickSelector("[aria-label=Undo]");
    await t.waitFor(`${undoDisabled} && document.querySelector(${q(field)}).value===${q(name)}`,5,"undo returned to the saved title");
    await t.clickSelector("[aria-label=Redo]");
    await t.waitFor(`!${undoDisabled} && document.querySelector(${q(field)}).value===${q(name+" edited")}`,5,"redo reapplied the edit");
    await settle();
    await t.click("Back to clips");
    await t.waitFor(dialogOpen,10,"discard dialog after redo");
    await t.click("Cancel","dialog[open] button");
    await t.waitFor("!document.querySelector('dialog')",5,"dialog closed");
    // Undo everything again, by the keyboard this time: back at the saved state, leaving does not ask.
    await t.blur();
    await t.key("z",{code:"KeyZ",vk:90,modifiers:CTRL});
    await t.waitFor(`${undoDisabled} && document.querySelector(${q(field)}).value===${q(name)}`,5,"Ctrl+Z returned to the saved title");
    t.assert(!(await leaveAsked()),"every edit was undone, yet leaving asked \"Discard unsaved changes?\"");
    const saved = (await api.get("projects/"+project.id)).clips.find(clip => clip.timeline.title===name);
    t.assert(saved,"the saved title is unchanged on the server");
  }
  await t.test("UIX-004: highlight editor: undoing every edit clears the unsaved-changes prompt; redo brings it back", () => undoClearsPrompt(false));
  await t.test("UIX-004: story editor: undoing every edit clears the unsaved-changes prompt; redo brings it back", () => undoClearsPrompt(true));

  // ---- UIX-005 -------------------------------------------------------------------------------------------------
  async function volumeControl(story) {
    await edit(story ? STORY : CUT);
    const SOUND = `(() => { const v = document.querySelector('.editMonitor video'), slider = document.querySelector('.editMonitor [data-player-volume]'),
      mute = document.querySelector('.editMonitor [data-player-mute]');
      return {volume:v.volume,muted:v.muted,slider:slider ? Number(slider.value) : null,text:slider?.getAttribute('aria-valuetext'),
        name:slider?.getAttribute('aria-label'),type:slider?.type,pressed:mute?.getAttribute('aria-pressed'),label:mute?.getAttribute('aria-label')}; })()`;
    const sound = () => t.evaluate(SOUND);
    const soundIs = (condition, label) => t.waitFor(`(() => { const s = ${SOUND}; return ${condition}; })()`,10,label,SOUND);
    t.equal(await sound(),{volume:1,muted:false,slider:1,text:"100%",name:"Volume",type:"range",pressed:"false",label:"Mute"},"sound controls on the monitor");
    await t.setValue(".editMonitor [data-player-volume]","0.4");
    await soundIs("Math.abs(s.volume-0.4)<1e-6 && !s.muted && s.slider===0.4 && s.text==='40%' && s.pressed==='false'","slider sets the volume to 40%");
    // Zero is mute; the button turns the sound back on at full volume.
    await t.setValue(".editMonitor [data-player-volume]","0");
    await soundIs("s.muted && s.slider===0 && s.text==='0%' && s.pressed==='true' && s.label==='Turn sound on'","slider at zero mutes");
    await t.clickSelector(".editMonitor [data-player-mute]");
    await soundIs("!s.muted && s.volume===1 && s.slider===1 && s.pressed==='false' && s.label==='Mute'","the button turns the sound on");
    // The mute button keeps the level for when the sound returns.
    await t.setValue(".editMonitor [data-player-volume]","0.6");
    await soundIs("Math.abs(s.volume-0.6)<1e-6 && !s.muted","volume 60%");
    await t.clickSelector(".editMonitor [data-player-mute]");
    await soundIs("s.muted && s.slider===0 && s.pressed==='true'","the button mutes");
    await t.clickSelector(".editMonitor [data-player-mute]");
    await soundIs("!s.muted && Math.abs(s.volume-0.6)<1e-6 && Math.abs(s.slider-0.6)<1e-6","unmuting returns to 60%");
    // Keyboard: the focused slider is shown, the arrows change the volume and never seek.
    const before = await readout();
    await focusOn(".editMonitor [data-player-volume]","volume slider");
    const shown = await t.evaluate(`(() => { const e = document.querySelector('.editMonitor [data-player-volume]'), r = e.getBoundingClientRect(), s = getComputedStyle(e);
      return {width:r.width,height:r.height,opacity:Number(s.opacity),events:s.pointerEvents}; })()`);
    t.assert(shown.width>=40 && shown.height>0 && shown.opacity===1 && shown.events!=="none","the focused volume slider is visible: "+q(shown));
    await left();
    await soundIs("Math.abs(s.volume-0.55)<1e-6 && !s.muted","ArrowLeft on the slider lowers the volume one step");
    await settle();
    t.equal(await readout(),before,"ArrowLeft on the volume slider did not seek");
    t.assert(!(await leaveAsked()),"changing the volume is not an edit");
  }
  await t.test("UIX-005: highlight editor: the monitor has a mute button and a volume slider that drive the preview's sound", () => volumeControl(false));
  await t.test("UIX-005: story editor: the monitor has a mute button and a volume slider that drive the preview's sound", () => volumeControl(true));

  // ---- UIX-008 -------------------------------------------------------------------------------------------------
  const LINK = "#project="+project.id;
  const PAGE = `({hash:location.hash,path:location.pathname+location.search,
    tab:document.querySelector('.projectTabs button[aria-pressed=true]')?.textContent.trim().replace(/\\s+/g,' ') ?? null,
    cards:document.querySelectorAll('.projectCard').length,alert:document.querySelector('[role=alert]')?.textContent ?? null,
    skeleton:Boolean(document.querySelector('.projectSkeleton')),heading:document.querySelector('.workHead')?.innerText ?? ''})`;
  const pageIs = (condition, label) => t.waitFor(`(() => { const s = ${PAGE}; return ${condition}; })()`,30,label,PAGE);
  /** A real page load of `path`. Leaving the app first makes it a load even when only the hash differs. */
  async function load(path) {
    await t.send("Page.navigate",{url:"about:blank"});
    await t.waitFor("location.href==='about:blank'",10,"blank page");
    await t.open(path);
  }

  await t.test("UIX-008: without a link the dashboard opens as before; opening a project and a tab writes the link", async () => {
    await load("/");
    await pageIs("s.cards>0 && s.tab===null","dashboard");
    await settle();
    t.equal(await t.evaluate("location.href"),WEB+"/","the address is untouched without a link");
    const entries = await t.evaluate("history.length");
    await t.evaluate(`[...document.querySelectorAll('.projectCard')].find(c => c.textContent.includes(${q(title)})).click()`);
    await pageIs(`s.hash===${q(LINK)} && s.tab!==null && s.tab.startsWith('Clips')`,"project link in the address");
    t.equal((await t.evaluate(PAGE)).path,"/","path and query unchanged");
    t.equal(await t.evaluate("history.length"),entries+1,"opening a project adds one history entry");
    await t.click("Source assets",".projectTabs button");
    await pageIs(`s.hash===${q(LINK+"&tab=source")} && s.tab==='Source assets'`,"Source assets in the link");
    await t.click("Processing",".projectTabs button");
    await pageIs(`s.hash===${q(LINK+"&tab=activity")} && s.tab==='Processing'`,"Processing in the link");
    t.equal(await t.evaluate("history.length"),entries+1,"a tab change replaces the entry");
    await t.clickSelector(".projectTabs button");
    await pageIs(`s.hash===${q(LINK)} && s.tab.startsWith('Clips')`,"Clips is the plain project link");
  });

  await t.test("UIX-008: a link reloads the project and its tab", async () => {
    for (const [hash,tab] of [[LINK+"&tab=source","Source assets"],[LINK+"&tab=activity","Processing"],[LINK,"Clips"],[LINK+"&tab=nonsense","Clips"]]) {
      await load("/"+hash);
      await pageIs(`s.tab!==null && s.tab.startsWith(${q(tab)}) && s.heading.includes(${q(title)}) && !s.skeleton`,`${hash} opens the project on ${tab}`);
      const now = await t.evaluate(PAGE);
      t.equal([now.alert,now.path],[null,"/"],hash+": no error");
      t.equal(now.hash,hash,hash+": the address is kept");
    }
    await t.waitFor("Boolean(document.querySelector('.candidate'))",30,"clip list from the Clips link");
  });

  await t.test("UIX-008: Back and Forward move between the dashboard and the project", async () => {
    await load("/");
    await pageIs("s.cards>0 && s.tab===null","dashboard");
    await t.evaluate(`[...document.querySelectorAll('.projectCard')].find(c => c.textContent.includes(${q(title)})).click()`);
    await pageIs(`s.hash===${q(LINK)} && s.tab!==null`,"project open");
    await t.click("Source assets",".projectTabs button");
    await pageIs(`s.hash===${q(LINK+"&tab=source")}`,"Source assets");
    await t.evaluate("history.back(); true");
    await pageIs("s.hash==='' && s.tab===null && s.cards>0","Back returns to the dashboard");
    t.equal((await t.evaluate(PAGE)).alert,null,"no error after Back");
    await t.evaluate("history.forward(); true");
    await pageIs(`s.hash===${q(LINK+"&tab=source")} && s.tab==='Source assets' && s.heading.includes(${q(title)})`,"Forward reopens the project on its tab");
    // The breadcrumb leaves the project and clears the link.
    await t.click("Projects",".breadcrumbs button");
    await pageIs("s.hash==='' && s.tab===null && s.cards>0","dashboard from the breadcrumb");
    await t.evaluate("history.back(); true");
    await pageIs(`s.hash===${q(LINK+"&tab=source")} && s.tab==='Source assets'`,"Back from the dashboard reopens the project");
  });

  await t.test("UIX-008: Back with unsaved editor changes asks before leaving", async () => {
    await load("/");
    await pageIs("s.cards>0 && s.tab===null","dashboard");
    await t.evaluate(`[...document.querySelectorAll('.projectCard')].find(c => c.textContent.includes(${q(title)})).click()`);
    await pageIs(`s.hash===${q(LINK)} && s.tab!==null`,"project open");
    const card = `[...document.querySelectorAll('.candidate')].find(c => c.textContent.includes(${q(CUT)}))`;
    await t.waitFor(`Boolean(${card})`,20,"clip card");
    await t.evaluate(`[...${card}.querySelectorAll('button')].find(b => b.textContent.trim()==='Edit').click()`);
    await t.waitFor("Boolean(document.querySelector('.editorPanels'))",20,"editor");
    const field = await t.labelled("Title");
    await t.setValue(field,CUT+" draft");
    await t.waitFor("!document.querySelector('[aria-label=Undo]').disabled",5,"edited");
    await settle();
    await t.evaluate("history.back(); true");
    await t.waitFor(dialogOpen,10,"discard dialog on Back");
    t.equal(await t.evaluate("document.querySelector('dialog[open] h2').textContent"),"Discard unsaved changes?","dialog title");
    await t.click("Cancel","dialog[open] button");
    await t.waitFor("!document.querySelector('dialog')",5,"dialog closed");
    const kept = await t.evaluate(`({editor:Boolean(document.querySelector('.editorPanels')),value:document.querySelector(${q(field)}).value,hash:location.hash})`);
    t.equal(kept,{editor:true,value:CUT+" draft",hash:LINK},"Cancel keeps the editor, the draft and the project link");
    t.assert(await leaveAsked(),"the draft is still unsaved");
  });

  await t.test("UIX-008: a link to an unknown or deleted project opens the dashboard without an error", async () => {
    const gone = await api.post("projects",{url:"https://youtu.be/iZtwPJCZzws",duration:FIXTURE_SECONDS,title:"A11y gone "+stamp,config:{audio:"original"}});
    const removed = await fetch(`${API}/api/projects/${gone.id}`,{method:"DELETE"});
    t.assert(removed.ok,"deleting the second project failed: "+removed.status);
    for (const [name,hash] of [["unknown","#project=no-such-project-"+stamp+"&tab=source"],["deleted","#project="+gone.id]]) {
      await load("/"+hash);
      await pageIs("s.hash==='' && s.cards>0 && s.tab===null && !s.skeleton",name+" project link falls back to the dashboard");
      await settle();
      const now = await t.evaluate(PAGE);
      t.equal([now.alert,now.path,now.hash],[null,"/",""],name+" project link: no error, clean address");
      t.assert(await t.evaluate(`Boolean([...document.querySelectorAll('.projectCard')].find(c => c.textContent.includes(${q(title)})))`),name+" project link: the dashboard lists the projects");
    }
  });
});
