// Workspace and accessibility: remembered panels, confirmation dialogs, keyboard focus, axe checks and
// horizontal overflow at common desktop sizes, in Light and Dark.
import {readFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {suite, seedProject, api, waitForExport, API, CTRL, SHIFT, delay} from "./driver.mjs";

const q = JSON.stringify;
const AXE = readFileSync(fileURLToPath(new URL("../../apps/web/node_modules/axe-core/axe.min.js",import.meta.url)),"utf8");
const AXE_TAGS = ["wcag2a","wcag2aa","wcag21a","wcag21aa"];
const SIZES = [[768,1024],[1024,768],[1280,720],[1280,800],[1366,768],[1440,900],[1920,1080]];
const THEMES = ["light","dark"];
const VIEWS = ["dashboard","project","source","processing","highlight","story"];
const VIEW_NAMES = {dashboard:"dashboard",project:"project page with preview",source:"source assets with the full video",processing:"processing list",highlight:"highlight editor",story:"story editor"};
const HIGHLIGHT = 0, STORY = 1;   // A seeded project lists highlights first, then stories.

await suite("workspace", async t => {
  const stamp = Date.now();
  const title = "Workspace "+stamp, doomedTitle = "Workspace doomed "+stamp;
  const project = await seedProject(title,{
    clips:[{title:"Workspace highlight "+stamp,startSeconds:10,endSeconds:20}],
    stories:[{title:"Workspace story "+stamp,segments:[{startSeconds:2,endSeconds:8},{startSeconds:20,endSeconds:26},{startSeconds:40,endSeconds:46}]}],
  });
  const doomed = await seedProject(doomedTitle,{clips:[{title:"Doomed highlight "+stamp,startSeconds:5,endSeconds:9}]});
  const doomedAgainTitle = "Workspace doomed again "+stamp;
  const doomedAgain = await seedProject(doomedAgainTitle,{clips:[{title:"Doomed highlight "+stamp,startSeconds:5,endSeconds:9}]});
  const highlightClip = project.clips[HIGHLIGHT];
  const notes = [];
  const note = text => { notes.push(text); };

  // ---------- helpers ----------
  const settle = () => t.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done(true))))");
  const noDialog = () => t.waitFor("!document.querySelector('dialog')",10,"dialog closed");
  const dialogOpen = heading => t.waitFor(`(() => { const d = document.querySelector('dialog[open]');
    return Boolean(d) && d.querySelector('h2').textContent.trim()===${q(heading)}; })()`,10,`dialog "${heading}"`);
  /** What holds focus inside the open dialog. */
  const dialogFocus = () => t.evaluate(`(() => { const a = document.activeElement; const d = document.querySelector('dialog[open]');
    return {inside:Boolean(d && d.contains(a)),tag:a.tagName,text:a.textContent.trim(),label:a.getAttribute('aria-label'),
      modal:Boolean(d && d.matches(':modal'))}; })()`);
  async function assertCancelFocused(context) {
    const focus = await dialogFocus();
    t.assert(focus.modal,`${context}: the dialog is not modal`);
    t.assert(focus.inside && focus.tag==="BUTTON" && focus.text==="Cancel",
      `${context}: initial focus should be the Cancel button, got ${q(focus)}`);
  }
  const escape = () => t.key("Escape",{vk:27});
  const tab = (modifiers = 0) => t.key("Tab",{vk:9,modifiers});
  const space = () => t.key(" ",{code:"Space",vk:32,text:" "});

  async function setTheme(theme) {
    const name = theme==="dark" ? "Dark" : "Light";
    await t.clickSelector(`.sidebar .appearance button[aria-label="${name} appearance"]`);
    await t.waitFor(`document.documentElement.classList.contains('dark')===${theme==="dark"} &&
      localStorage.getItem('clipr-appearance')===${q(theme)} &&
      document.querySelector('.sidebar .appearance button[aria-label="${name} appearance"]').getAttribute('aria-pressed')==='true'`,10,theme+" theme");
  }
  async function confirmTheme(theme) {
    t.equal(await t.evaluate("document.documentElement.classList.contains('dark')"),theme==="dark",`html.dark in ${theme}`);
  }
  async function storyReady() {
    await t.waitFor("document.querySelectorAll('.storyTrack .segmentBlock').length===3 && Boolean(document.querySelector('.editMonitor video'))",20,"story timeline");
  }
  /** Navigate from scratch so every test stands on its own. */
  async function goto(view, name = title) {
    if (view==="dashboard") {
      await t.open("/");
      await t.waitFor(`Boolean([...document.querySelectorAll('.projectCard')].find(c => c.textContent.includes(${q(name)})))`,30,"project card");
      return;
    }
    await t.openProject(name);
    if (view==="clips") return;
    if (view==="project") {
      await t.evaluate(`[...document.querySelector('.candidate').querySelectorAll('button')].find(b => b.textContent.trim()==='Preview').click()`);
      await t.waitFor("Boolean(document.querySelector('.preview'))",10,"preview panel");
      await t.waitFor("(() => { const v = document.querySelector('.preview video'); return Boolean(v) && v.readyState>=1; })()",30,"preview media");
    } else if (view==="source") {
      await t.click("Source assets",".projectTabs button");
      await t.waitFor("(() => { const v = document.querySelector('.sourcePlayback video'); return Boolean(v) && v.readyState>=1; })()",30,"full video");
      await t.waitFor("Boolean(document.querySelector('[data-source-facts]'))",10,"source facts");
    } else if (view==="processing") {
      await t.click("Processing",".projectTabs button");
      await t.waitFor("Boolean(document.querySelector('.jobs'))",10,"processing list");
    } else if (view==="highlight") {
      await t.openEditor(HIGHLIGHT);
      await t.waitFor("Boolean(document.querySelector('.highlightEditor .storyTrack .segmentBlock'))",10,"highlight editor");
    } else {
      await t.openEditor(STORY);
      await storyReady();
    }
  }
  const panels = () => t.evaluate(`(() => { const p = document.querySelector('.editorPanels'); const rail = document.querySelector('.segmentRail');
    const inspector = document.querySelector('aside.inspector'); const pressed = l => document.querySelector('.editorBar [aria-label="'+l+'"]')?.getAttribute('aria-pressed');
    return {rail:p.getAttribute('data-rail'),inspector:p.getAttribute('data-inspector'),
      railShown:rail.getBoundingClientRect().width>0,inspectorShown:inspector.getBoundingClientRect().width>0,
      railPressed:pressed('Segments panel') ?? pressed('Source cut panel'),inspectorPressed:pressed('Inspector panel'),
      // Sprint 26 (UIX-046): the panels are a flex row with resize handles between them; count the panels that take space
      // in the first row (under 851 px the inspector wraps below the preview).
      columns:(shown => shown.filter(c => Math.abs(c.getBoundingClientRect().top-Math.min(...shown.map(x => x.getBoundingClientRect().top)))<2).length)
        ([...p.children].filter(c => !c.matches('.splitter') && c.getBoundingClientRect().width>0)),
      stored:(s => s && {rail:s.rail,inspector:s.inspector})(JSON.parse(localStorage.getItem('clipr-editor-panels') || 'null'))}; })()`);
  const CLOSED = {rail:"closed",inspector:"closed",railShown:false,inspectorShown:false,railPressed:"false",inspectorPressed:"false",columns:1,stored:{rail:false,inspector:false}};
  const OPENED = {rail:null,inspector:null,railShown:true,inspectorShown:true,railPressed:"true",inspectorPressed:"true",columns:3,stored:{rail:true,inspector:true}};

  // The Chrome profile is reused between runs, so start from known preferences.
  await t.open("/");
  await t.evaluate("localStorage.removeItem('clipr-editor-panels')");
  await setTheme("light");

  // ---------- 1. panel preferences ----------
  await t.test("collapsed panel preferences are stored, survive a reload and apply to both editors", async () => {
    await goto("story");
    const first = await panels();
    t.equal({...first,stored:null},{...OPENED,stored:null},"panels start open");
    await t.clickSelector('.editorBar [aria-label="Segments panel"]');
    await t.waitFor("document.querySelector('.editorPanels').getAttribute('data-rail')==='closed'",5,"rail closed");
    const half = await panels();
    t.equal(half,{...CLOSED,inspector:null,inspectorShown:true,inspectorPressed:"true",columns:2,stored:{rail:false,inspector:true}},"only the rail closed");
    await t.clickSelector('.editorBar [aria-label="Inspector panel"]');
    await t.waitFor("document.querySelector('.editorPanels').getAttribute('data-inspector')==='closed'",5,"inspector closed");
    t.equal(await panels(),CLOSED,"both closed in the story editor");
    t.assert(await t.evaluate("Boolean(document.querySelector('.editMonitor video')) && document.querySelector('.editMonitor').getBoundingClientRect().width>300"),
      "the monitor should fill the freed space");

    await goto("story");   // full page reload, then the editor again
    t.equal(await panels(),CLOSED,"story editor after reload");
    await t.click("Back to clips");
    await t.waitFor("!document.querySelector('.editorPanels') && Boolean(document.querySelector('.candidate'))",10,"clip list");
    t.assert(!(await t.evaluate("Boolean(document.querySelector('dialog'))")),"toggling panels must not mark the draft as unsaved");
    await t.openEditor(HIGHLIGHT);
    t.equal(await panels(),CLOSED,"highlight editor shares the collapsed panels");

    await t.clickSelector('.editorBar [aria-label="Source cut panel"]');
    await t.clickSelector('.editorBar [aria-label="Inspector panel"]');
    await t.waitFor("!document.querySelector('.editorPanels').hasAttribute('data-rail') && !document.querySelector('.editorPanels').hasAttribute('data-inspector')",5,"panels reopened");
    t.equal(await panels(),OPENED,"both reopened in the highlight editor");
    await goto("story");
    t.equal(await panels(),OPENED,"story editor after reopening and reload");
    await goto("highlight");
    t.equal(await panels(),OPENED,"highlight editor after reopening and reload");
  });

  await t.test("the side panels resize from their handles, by keyboard and by drag, and the widths are remembered (UIX-046)", async () => {
    await goto("highlight");
    const width = selector => t.evaluate(`document.querySelector(${q(selector)}).getBoundingClientRect().width`);
    const before = await width("aside.inspector");
    await t.focus('.splitter[aria-label="Resize inspector"]');
    await t.key("ArrowLeft",{vk:37,modifiers:SHIFT});
    await t.waitFor(`Math.abs(document.querySelector('aside.inspector').getBoundingClientRect().width-${before+64})<2`,5,"inspector 64 px wider");
    t.equal(await t.evaluate("document.activeElement.getAttribute('aria-valuenow')"),String(Math.round(before+64)),"handle reports the width");
    t.assert(!(await t.evaluate("Boolean(document.querySelector('dialog'))")),"resizing is not an edit");
    const rail = await width(".segmentRail");
    const handle = await t.rect('.splitter[aria-label="Resize source cut panel"]');
    await t.drag({x:Math.round(handle.cx),y:Math.round(handle.cy)},{x:Math.round(handle.cx+40),y:Math.round(handle.cy)},8);
    await t.waitFor(`document.querySelector('.segmentRail').getBoundingClientRect().width>${rail+30}`,5,"rail wider after the drag");
    const stored = await t.evaluate("JSON.parse(localStorage.getItem('clipr-editor-panels'))");
    t.near(stored.inspectorWidth,before+64,1,"inspector width remembered");
    t.assert(stored.railWidth>rail+30,"rail width remembered: "+JSON.stringify(stored));
    await goto("story");
    t.near(await width("aside.inspector"),before+64,2,"the story editor uses the remembered width");
    // End widens to the most the window allows; the preview keeps at least 360 px. Home goes back to the minimum.
    await t.focus('.splitter[aria-label="Resize inspector"]');
    await t.key("End",{vk:35});
    await delay(200);
    const widest = await t.evaluate("({inspector:document.querySelector('aside.inspector').getBoundingClientRect().width,monitor:document.querySelector('.editMonitor').getBoundingClientRect().width,max:Number(document.activeElement.getAttribute('aria-valuemax'))})");
    t.assert(widest.monitor>=355 && Math.abs(widest.inspector-widest.max)<2,"End fits the window: "+JSON.stringify(widest));
    await t.key("Home",{vk:36});
    await t.waitFor("Math.abs(document.querySelector('aside.inspector').getBoundingClientRect().width-285)<2",5,"Home narrows to the minimum");
    // A remembered width too wide for the window is fitted on load, keeping the preview's minimum.
    await t.evaluate("localStorage.setItem('clipr-editor-panels',JSON.stringify({rail:true,inspector:true,railWidth:380,inspectorWidth:600}))");
    await goto("highlight");
    const fitted = await t.evaluate("({monitor:document.querySelector('.editMonitor').getBoundingClientRect().width,overflow:document.documentElement.scrollWidth>innerWidth,viewport:innerWidth})");
    t.assert(fitted.monitor>=355 && !fitted.overflow,"stored widths are fitted to the window: "+JSON.stringify(fitted));
    await t.evaluate("localStorage.removeItem('clipr-editor-panels')");
  });

  // ---------- 2. confirmation dialogs ----------
  const editorTitle = () => t.evaluate("document.querySelector('.editorBar h1')?.textContent.trim()");
  async function dirtyTitle(label, value) {
    await t.setValue(await t.labelled(label),value);
    await t.waitFor(`document.querySelector('.editorBar h1').textContent.trim()===${q(value)}`,5,"draft title");
  }
  const triggers = [
    ["Back to clips","[...document.querySelectorAll('header.top button')].find(b => b.textContent.trim()==='Back to clips')"],
    ["breadcrumb project title","document.querySelector('.breadcrumbs button.crumbTitle')"],
    ["breadcrumb Projects","document.querySelector('.breadcrumbs button:not(.crumbTitle)')"],
    ["sidebar brand","document.querySelector('.sidebar .brand')"],
    ["sidebar Projects","[...document.querySelectorAll('.sidebar nav button')].find(b => b.textContent.trim()==='Projects')"],
    ["sidebar Settings","[...document.querySelectorAll('.sidebar nav button')].find(b => b.textContent.trim()==='Settings')"],
  ];
  const dismissals = {
    Escape:escape,
    "Cancel button":() => t.evaluate("[...document.querySelectorAll('dialog[open] .actions button')].find(b => b.textContent.trim()==='Cancel').click()"),
    "Close button":() => t.evaluate("document.querySelector('dialog[open] [aria-label=Close]').click()"),
    "backdrop click":() => t.mouseClick(6,6),
  };

  await t.test("discard-changes dialog focuses Cancel from every exit; dismissing keeps the draft, Discard leaves", async () => {
    await goto("highlight");
    const draft = "Unsaved draft "+stamp;
    await dirtyTitle("Title",draft);
    const ways = Object.keys(dismissals);
    for (const [index,[name,expression]] of triggers.entries()) {
      const way = ways[index%ways.length];
      await t.evaluate(`(() => { const e = ${expression}; e.focus(); e.click(); })()`);
      await dialogOpen("Discard unsaved changes?");
      await assertCancelFocused(name);
      await dismissals[way]();
      await noDialog();
      t.equal(await editorTitle(),draft,`${name} then ${way}: the editor and its draft stay`);
      t.assert(await t.evaluate("Boolean(document.querySelector('.editorPanels')) && !document.querySelector('.settings')"),`${name} then ${way}: must not navigate`);
      const back = await t.evaluate(`document.activeElement===(${expression})`);
      t.assert(back,`${name} then ${way}: focus should return to the control that opened the dialog, it is on ${await t.evaluate("document.activeElement.tagName+'.'+document.activeElement.className")}`);
    }
    await t.evaluate(`(${triggers[0][1]}).click()`);
    await dialogOpen("Discard unsaved changes?");
    await assertCancelFocused("Back to clips");
    await t.evaluate("document.querySelector('dialog[open] .actions button.danger').click()");
    await t.waitFor("!document.querySelector('.editorPanels') && Boolean(document.querySelector('.candidate')) && !document.querySelector('dialog')",10,"clip list after discard");
    const saved = (await api.get("projects/"+project.id)).clips[HIGHLIGHT];
    t.equal(saved.timeline.title,highlightClip.timeline.title,"saved title after discard");
    t.equal(saved.revision,highlightClip.revision,"revision after discard");
    await t.openEditor(HIGHLIGHT);
    t.equal(await editorTitle(),highlightClip.timeline.title,"the reopened editor shows the saved title");
    await t.click("Back to clips");
    await t.waitFor("!document.querySelector('.editorPanels')",10,"clean editor leaves without asking");
    t.assert(!(await t.evaluate("Boolean(document.querySelector('dialog'))")),"a clean editor must not ask for confirmation");
  });

  await t.test("story editor asks before discarding too, and Discard from the sidebar navigates", async () => {
    await goto("story");
    const draft = "Unsaved story "+stamp;
    await dirtyTitle("Story title",draft);
    await t.evaluate(`(() => { const e = ${triggers[5][1]}; e.focus(); e.click(); })()`);
    await dialogOpen("Discard unsaved changes?");
    await assertCancelFocused("story editor, sidebar Settings");
    await escape();
    await noDialog();
    t.equal(await editorTitle(),draft,"story draft kept after Escape");
    await t.evaluate(`(${triggers[5][1]}).click()`);
    await dialogOpen("Discard unsaved changes?");
    await t.evaluate("document.querySelector('dialog[open] .actions button.danger').click()");
    await t.waitFor("Boolean(document.querySelector('.settings')) && !document.querySelector('.editorPanels') && !document.querySelector('dialog')",10,"settings after discard");
    t.equal((await api.get("projects/"+project.id)).clips[STORY].timeline.title,project.clips[STORY].timeline.title,"saved story title after discard");
  });

  await t.test("delete-project dialog focuses Cancel; Escape keeps the project, Delete project removes it", async () => {
    const exists = async () => (await fetch(`${API}/api/projects/${doomed.id}`)).status;
    await goto("clips",doomedTitle);
    const openDelete = async () => {
      await t.evaluate(`(() => { const d = document.querySelector('.workHead details.menu'); if (!d.open) d.querySelector('summary').click(); })()`);
      await t.waitFor("document.querySelector('.workHead details.menu').open",5,"project actions menu");
      await t.evaluate("(() => { const b = document.querySelector('.workHead details.menu button.danger'); b.focus(); b.click(); })()");
      await dialogOpen("Delete project?");
    };
    await openDelete();
    await assertCancelFocused("Delete project");
    await escape();
    await noDialog();
    t.equal(await exists(),200,"project still exists after Escape");
    t.assert(await t.evaluate(`document.querySelector('.workHead h1').textContent.trim()===${q(doomedTitle)}`),"still on the project page after Escape");
    t.assert(await t.evaluate("document.activeElement===document.querySelector('.workHead details.menu button.danger')"),
      "focus should return to the Delete project menu button after Escape");
    await openDelete();
    await assertCancelFocused("Delete project (second time)");
    await t.evaluate("document.querySelector('dialog[open] .actions button.danger').click()");
    let status = 200;
    for (let i=0; i<100 && status!==404; i++) { status = await exists(); if (status!==404) await delay(100); }
    t.equal(status,404,"project deleted through the dialog action");
    await t.waitFor(`!document.querySelector('.workHead') && !document.querySelector('dialog') &&
      ![...document.querySelectorAll('.projectCard')].some(c => c.textContent.includes(${q(doomedTitle)}))`,15,"dashboard without the deleted project");
  });

  await t.test("deleting a project is confirmed with a toast and shows no error", async () => {
    await goto("clips",doomedAgainTitle);
    await t.evaluate("document.querySelector('.workHead details.menu summary').click()");
    await t.evaluate("document.querySelector('.workHead details.menu button.danger').click()");
    await dialogOpen("Delete project?");
    await t.evaluate("document.querySelector('dialog[open] .actions button.danger').click()");
    await t.waitFor("!document.querySelector('.workHead') && !document.querySelector('dialog')",15,"dashboard after deleting");
    t.equal((await fetch(`${API}/api/projects/${doomedAgain.id}`)).status,404,"project deleted");
    const outcome = await t.waitFor(`(() => { const toast = document.querySelector('.toast')?.textContent.trim();
      const error = document.querySelector('.content > .error span')?.textContent.trim();
      return toast || error ? {toast:toast || null,error:error || null} : null; })()`,10,"feedback after deleting");
    t.equal(outcome,{toast:"Project deleted",error:null},"feedback after deleting a project");
  });

  // ---------- 3. keyboard focus ----------
  const DESCRIBE = `(() => {
    const el = document.activeElement;
    if (!el || el===document.body || el===document.documentElement) return {none:true};
    const seen = window.__walk ||= new Map();
    if (!seen.has(el)) seen.set(el,seen.size);
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    const at = document.elementFromPoint(Math.min(innerWidth-1,Math.max(0,r.left+r.width/2)),Math.min(innerHeight-1,Math.max(0,r.top+r.height/2)));
    const field = el.closest('label');
    const name = el.getAttribute('aria-label') || (field ? [...field.childNodes].filter(n => n.nodeType===3).map(n => n.textContent).join(' ').trim() : '') ||
      el.textContent.trim().replace(/\\s+/g,' ').slice(0,40);
    return {id:seen.get(el),tag:el.tagName.toLowerCase(),type:el.getAttribute('type'),role:el.getAttribute('role'),cls:String(el.className || ''),name,
      w:Math.round(r.width),h:Math.round(r.height),
      inView:r.width>0 && r.height>0 && r.bottom>0 && r.right>0 && r.top<innerHeight && r.left<innerWidth,
      onTop:Boolean(at) && (at===el || el.contains(at) || at.contains(el)),
      focusVisible:el.matches(':focus-visible'),
      outline:s.outlineStyle!=='none' && parseFloat(s.outlineWidth)>0 ? s.outlineStyle+' '+s.outlineWidth : 'none',shadow:s.boxShadow,
      opacity:s.opacity,visibility:s.visibility,
      region:el.closest('.editorBar') ? 'bar' : el.closest('.segmentRail') ? 'rail' : el.closest('.editMonitor') ? 'monitor' :
        el.closest('.inspectorTabs') ? 'tabs' : el.closest('.inspectorPanel') ? 'panel' : el.closest('.timelinePanel') ? 'timeline' :
        el.closest('.sidebar') ? 'sidebar' : el.closest('header.top') ? 'top' : 'other',
      aria:{now:el.getAttribute('aria-valuenow'),min:el.getAttribute('aria-valuemin'),max:el.getAttribute('aria-valuemax'),
        text:el.getAttribute('aria-valuetext'),orientation:el.getAttribute('aria-orientation'),selected:el.getAttribute('aria-selected'),
        tabindex:el.getAttribute('tabindex')}};
  })()`;
  const show = stop => stop.none ? "(nothing focused)" : `${stop.tag}${stop.role ? "[role="+stop.role+"]" : ""}${stop.cls ? "."+stop.cls.trim().split(/\s+/).join(".") : ""} "${stop.name}"`;
  /** Tab through the whole page once. Returns the stops in DOM order starting at the skip link. */
  async function walk(modifiers = 0) {
    await t.evaluate("window.__walk = new Map(); document.activeElement && document.activeElement.blur()");
    const stops = [];
    let closed = false;
    for (let i=0; i<200; i++) {
      await tab(modifiers);
      const stop = await t.evaluate(DESCRIBE);
      if (stop.none) { if (stops.length && stops.at(-1).none) throw Error("Tab left the page twice in a row"); stops.push(stop); continue; }
      const seen = stops.find(item => item.id===stop.id);
      if (seen) {
        const firstReal = stops.find(item => !item.none);
        t.assert(seen===firstReal,`keyboard trap: Tab returned to ${show(seen)} after ${show(stops.at(-1))} instead of finishing the cycle`);
        closed = true;
        break;
      }
      stops.push(stop);
    }
    t.assert(closed,"Tab did not come back to its starting point within 200 presses: "+stops.slice(-6).map(show).join(" → "));
    const real = stops.filter(item => !item.none);
    const start = real.findIndex(item => item.cls.includes("skipLink"));
    return start>0 ? [...real.slice(start),...real.slice(0,start)] : real;
  }
  function assertVisible(stops, context) {
    const bad = stops.filter(stop => !(stop.w>0 && stop.h>0 && stop.inView && stop.visibility==="visible" && Number(stop.opacity)>0))
      .map(stop => `${show(stop)} ${stop.w}x${stop.h} inView=${stop.inView}`);
    t.assert(!bad.length,`${context}: focused elements that are not visible: ${bad.join("; ")}`);
    const covered = stops.filter(stop => !stop.onTop).map(show);
    t.assert(!covered.length,`${context}: focused elements covered by something else: ${covered.join("; ")}`);
    const plain = stops.filter(stop => !(stop.focusVisible && (stop.outline!=="none" || stop.shadow!=="none")))
      .map(stop => `${show(stop)} focus-visible=${stop.focusVisible} outline=${stop.outline} shadow=${stop.shadow}`);
    t.assert(!plain.length,`${context}: focused elements without a visible focus indicator: ${plain.join("; ")}`);
  }
  function assertOrder(stops, groups, context) {
    let cursor = -1;
    for (const [label,match] of groups) {
      const index = stops.findIndex((stop,i) => i>cursor && match(stop));
      t.assert(index>=0,`${context}: Tab never reached ${label} (after position ${cursor}). Order: ${stops.map(show).join(" → ")}`);
      cursor = index;
    }
  }
  function assertSliders(stops, count, context) {
    const sliders = stops.filter(stop => stop.role==="slider" && stop.cls.includes("trimHandle"));
    t.equal(sliders.length,count,`${context}: trim handles in the Tab order`);
    for (const slider of sliders) {
      const start = slider.cls.includes("start");
      t.assert(/source (start|end)$/.test(slider.name),`${context}: trim handle needs an accessible name, got "${slider.name}"`);
      t.assert(slider.aria.now!==null && Number.isFinite(Number(slider.aria.now)),`${context}: ${slider.name} aria-valuenow is ${slider.aria.now}`);
      t.assert(/^\d+:\d\d\.\d\d in the source$/.test(slider.aria.text || ""),`${context}: ${slider.name} aria-valuetext is ${slider.aria.text}`);
      t.equal(slider.aria.orientation,"horizontal",`${context}: ${slider.name} aria-orientation`);
      t.assert(slider.aria.min!==null && Number(slider.aria.min)<=Number(slider.aria.now),`${context}: ${slider.name} aria-valuemin ${slider.aria.min} vs now ${slider.aria.now}`);
      if (start) t.assert(slider.aria.max!==null && Number(slider.aria.max)>=Number(slider.aria.now),`${context}: ${slider.name} aria-valuemax ${slider.aria.max}`);
    }
    return sliders;
  }
  const active = () => t.evaluate(DESCRIBE);
  const readout = () => t.evaluate("document.querySelector('.timeReadout').textContent");

  async function tabsRove(context, firstField) {
    const tabState = () => t.evaluate(`(() => { const tabs = [...document.querySelectorAll('.inspectorTabs [role=tab]')];
      const shown = [...document.querySelectorAll('.inspectorPanel')].filter(p => !p.hidden);
      return {focused:document.activeElement.textContent.trim(),inTabs:tabs.includes(document.activeElement),
        selected:tabs.filter(x => x.getAttribute('aria-selected')==='true').map(x => x.textContent.trim()),
        tabbable:tabs.filter(x => x.tabIndex===0).map(x => x.textContent.trim()),
        panel:shown.map(p => document.getElementById(p.getAttribute('aria-labelledby'))?.textContent.trim()),
        ring:document.activeElement.matches(':focus-visible') && getComputedStyle(document.activeElement).outlineStyle!=='none'}; })()`);
    await t.evaluate("document.querySelector('.inspectorTabs [role=tab][aria-selected=true]').focus()");
    const before = await readout();
    for (const [key,vk,expected] of [["ArrowRight",39,"Layout"],["ArrowRight",39,"Captions"],["End",35,"Audio"],["ArrowRight",39,"Video"],
      ["ArrowLeft",37,"Audio"],["Home",36,"Video"]]) {
      await t.key(key,{vk});
      await t.waitFor(`document.activeElement.textContent.trim()===${q(expected)}`,5,`${context}: ${key} moves to ${expected}`);
      t.equal(await tabState(),{focused:expected,inTabs:true,selected:[expected],tabbable:[expected],panel:[expected],ring:true},`${context}: tabs after ${key}`);
    }
    t.equal(await readout(),before,`${context}: arrow keys on a tab must not move the playhead`);
    await tab();
    const next = await active();
    t.assert(next.region==="panel" && next.name===firstField,`${context}: Tab from the tab list should enter the panel at "${firstField}", got ${show(next)} in ${next.region}`);
    await tab(SHIFT);
    t.equal((await tabState()).focused,"Video",`${context}: Shift+Tab returns to the selected tab`);
  }

  /** Open the discard dialog from the keyboard, walk it, and check where focus lands when it closes. */
  async function dialogByKeyboard(context) {
    await t.evaluate(`(${triggers[0][1]}).focus()`);
    await space();
    await dialogOpen("Discard unsaved changes?");
    await assertCancelFocused(context+" (keyboard)");
    const order = [];
    for (let i=0; i<6; i++) {
      const focus = await dialogFocus();
      const ring = await t.evaluate("document.activeElement.matches(':focus-visible') && getComputedStyle(document.activeElement).outlineStyle!=='none'");
      if (focus.inside) t.assert(ring,`${context}: dialog control "${focus.label || focus.text}" has no focus indicator`);
      order.push(focus.inside ? focus.label || focus.text : "(outside the dialog: "+focus.tag+")");
      await tab();
    }
    t.assert(order.includes("Discard changes") && order.includes("Close"),`${context}: Tab inside the dialog should reach Close and the action, got ${order.join(" → ")}`);
    t.assert(order.every(name => ["Cancel","Discard changes","Close"].includes(name) || name==="(outside the dialog: BODY)"),
      `${context}: Tab must not reach the page behind the modal dialog, got ${order.join(" → ")}`);
    note(`${context}: Tab order inside the discard dialog starting at Cancel: ${order.join(" → ")}`);
    await escape();
    await noDialog();
    const back = await active();
    note(`${context}: after Escape focus is on ${show(back)}`);
    t.assert(back.name==="Back to clips" && back.focusVisible,`${context}: focus should return to "Back to clips" with a focus ring, got ${show(back)} focus-visible=${back.focusVisible}`);
    t.assert(await t.evaluate("Boolean(document.querySelector('.editorPanels'))"),`${context}: Escape must leave the editor open`);
  }

  await t.test("story editor: Tab reaches bar, rail, tabs, fields, trim handles and segments, all visibly focused, no trap", async () => {
    await goto("story");
    const stops = await walk();
    const context = "story editor";
    assertVisible(stops,context);
    assertOrder(stops,[
      ["the skip link",s => s.cls.includes("skipLink")],
      ["Back to clips",s => s.region==="top" && s.name==="Back to clips"],
      ["Segments panel toggle",s => s.region==="bar" && s.name==="Segments panel"],
      ["Inspector panel toggle",s => s.region==="bar" && s.name==="Inspector panel"],
      ["Keyboard shortcuts",s => s.region==="bar" && s.name==="Keyboard shortcuts"],
      ["Save changes",s => s.region==="bar" && s.name==="Save changes"],
      ["a segment in the rail",s => s.region==="rail" && s.cls===""],
      ["Add segment",s => s.region==="rail" && s.name==="Add segment"],
      ["the play button",s => s.region==="monitor" && s.tag==="button"],
      ["the selected inspector tab",s => s.role==="tab" && s.aria.selected==="true"],
      ["Story title",s => s.region==="panel" && s.name==="Story title"],
      ["Source start (s)",s => s.region==="panel" && s.name==="Source start (s)"],
      ["Source end (s)",s => s.region==="panel" && s.name==="Source end (s)"],
      ["Playback speed",s => s.region==="panel" && s.name==="Playback speed"],
      ["segment 1 start handle",s => s.role==="slider" && s.name==="1 Segment source start"],
      ["segment 1 body",s => s.cls==="segmentBody" && s.name.startsWith("1 Segment")],
      ["segment 1 end handle",s => s.role==="slider" && s.name==="1 Segment source end"],
      ["segment 3 end handle",s => s.role==="slider" && s.name==="3 Segment source end"],
      ["Timeline playhead",s => s.name==="Timeline playhead"],
      ["Timeline zoom",s => s.name==="Timeline zoom"],
    ],context);
    assertSliders(stops,6,context);
    t.equal(stops.filter(s => s.cls==="segmentBody").length,3,"segment bodies in the Tab order");
    t.equal(stops.filter(s => s.role==="tab").length,1,"one roving tab stop for the inspector tabs");
    t.equal(stops.filter(s => s.region==="rail" && s.cls==="").length,3,"rail segment buttons in the Tab order");

    // The reverse direction closes the cycle as well.
    const reverse = await walk(SHIFT);
    t.equal(reverse.length,stops.length,"Shift+Tab visits the same number of stops");
    t.equal(new Set(reverse.map(show)).size,new Set(stops.map(show)).size,"Shift+Tab reaches the same controls");

    // A trim handle works from the keyboard, keeps focus, and lets Tab move on.
    await t.evaluate("document.querySelector('.storyTrack .segmentBlock:nth-child(2) .trimHandle.start').focus()");
    const handle = await active();
    t.equal([handle.role,handle.name,Number(handle.aria.now)],["slider","2 Segment source start",20],"focused handle");
    await t.key("ArrowRight",{vk:39});
    await t.waitFor("document.activeElement.getAttribute('aria-valuenow')==='20.1'",10,"ArrowRight trims the start by 0.1 s");
    await t.key("ArrowLeft",{vk:37,modifiers:SHIFT});
    await t.waitFor("document.activeElement.getAttribute('aria-valuenow')==='19.1'",10,"Shift+ArrowLeft trims the start by 1 s");
    const moved = await active();
    t.assert(moved.id===handle.id && moved.focusVisible && moved.outline!=="none" && moved.w>0,
      `the handle keeps focus and its focus ring while trimming, got ${show(moved)} outline=${moved.outline}`);
    t.equal(moved.aria.text,"0:19.10 in the source","aria-valuetext follows the trim");
    await storyReady();
    await tab();
    const body = await active();
    t.assert(body.cls==="segmentBody" && body.name.startsWith("2 Segment"),`Tab leaves the handle for its segment body, got ${show(body)}`);
    await space();
    await t.waitFor("document.activeElement.getAttribute('aria-pressed')==='true' && document.activeElement.closest('.segmentBlock').dataset.selected==='true'",5,"Space selects the focused segment");
    t.assert((await active()).cls==="segmentBody","focus stays on the segment body after selecting it");
    await t.waitFor("document.querySelector('.inspectorPanel:not([hidden]) h3 span')?.textContent.trim()==='Segment 2'",5,"inspector follows the selection");
    await tab();
    t.equal((await active()).name,"2 Segment source end","Tab continues to the end handle");

    await tabsRove(context,"Story title");
    await dialogByKeyboard(context);   // the trims above left an unsaved draft
  });

  await t.test("highlight editor: Tab reaches bar, tabs, fields, trim handles and the cut, all visibly focused, no trap", async () => {
    await goto("highlight");
    const stops = await walk();
    const context = "highlight editor";
    assertVisible(stops,context);
    assertOrder(stops,[
      ["the skip link",s => s.cls.includes("skipLink")],
      ["Back to clips",s => s.region==="top" && s.name==="Back to clips"],
      ["Source cut panel toggle",s => s.region==="bar" && s.name==="Source cut panel"],
      ["Inspector panel toggle",s => s.region==="bar" && s.name==="Inspector panel"],
      ["Keyboard shortcuts",s => s.region==="bar" && s.name==="Keyboard shortcuts"],
      ["Convert to story",s => s.region==="bar" && s.name==="Convert to story"],
      ["Save changes",s => s.region==="bar" && s.name==="Save changes"],
      ["the play button",s => s.region==="monitor" && s.tag==="button"],
      ["the selected inspector tab",s => s.role==="tab" && s.aria.selected==="true"],
      ["Title",s => s.region==="panel" && s.name==="Title"],
      ["Source start (s)",s => s.region==="panel" && s.name==="Source start (s)"],
      ["Source end (s)",s => s.region==="panel" && s.name==="Source end (s)"],
      ["start handle",s => s.role==="slider" && s.name==="Highlight source start"],
      ["cut body",s => s.cls==="segmentBody"],
      ["end handle",s => s.role==="slider" && s.name==="Highlight source end"],
      ["Timeline playhead",s => s.name==="Timeline playhead"],
      ["Timeline zoom",s => s.name==="Timeline zoom"],
    ],context);
    assertSliders(stops,2,context);
    t.equal(stops.filter(s => s.role==="tab").length,1,"one roving tab stop for the inspector tabs");

    await t.evaluate("document.querySelector('.storyTrack .trimHandle.end').focus()");
    const handle = await active();
    t.equal([handle.name,Number(handle.aria.now)],["Highlight source end",20],"focused handle");
    await t.key("ArrowLeft",{vk:37});
    await t.waitFor("document.activeElement.getAttribute('aria-valuenow')==='19.9'",10,"ArrowLeft trims the end by 0.1 s");
    const moved = await active();
    t.assert(moved.id===handle.id && moved.focusVisible && moved.outline!=="none",`the handle keeps focus and its ring, got ${show(moved)}`);
    await tab();
    t.equal((await active()).name,"Timeline playhead","Tab leaves the end handle for the playhead slider");

    // Undo became available after the trim and is reachable; the shortcut menu opens from the keyboard.
    await t.evaluate("document.querySelector('.editorBar [aria-label=\"Keyboard shortcuts\"]').focus()");
    await space();
    await t.waitFor("document.querySelector('.editorBar details.shortcuts').open",5,"Space opens the shortcut list");
    await space();
    await t.waitFor("!document.querySelector('.editorBar details.shortcuts').open",5,"Space closes the shortcut list");
    await tab();
    const undo = await active();
    t.assert(undo.name==="Undo" && undo.focusVisible && undo.outline!=="none",`Tab reaches the enabled Undo button, got ${show(undo)}`);

    await tabsRove(context,"Title");
    await dialogByKeyboard(context);
  });

  // ---------- 4. axe ----------
  async function axe(context) {
    await settle();
    if (!(await t.evaluate("Boolean(window.axe)"))) await t.evaluate(AXE+"\n;true");
    const found = await t.evaluate(`axe.run(document,{runOnly:{type:'tag',values:${q(AXE_TAGS)}},resultTypes:['violations']}).then(result =>
      result.violations.map(v => ({id:v.id,impact:v.impact,help:v.help,tags:v.tags.filter(x => /^wcag2/.test(x)).join(','),
        nodes:v.nodes.map(n => ({target:n.target.join(' '),why:(n.any.concat(n.all,n.none)[0]?.message || '').slice(0,220)}))})))`);
    return found.map(v => `[${context}] ${v.id} (${v.impact}; ${v.tags}) ${v.help}\n` +
      v.nodes.map(n => `            ${n.target} — ${n.why}`).join("\n"));
  }
  async function axeEditor(view, theme) {
    const failures = [];
    for (const name of ["Video","Layout","Captions","Audio"]) {
      await t.click(name,".inspectorTabs [role=tab]");
      await t.waitFor(`document.querySelector('.inspectorTabs [role=tab][aria-selected=true]').textContent.trim()===${q(name)}`,5,name+" tab");
      if (name==="Captions") {
        // Include a caption cue and the advanced styling fields in the scan.
        await t.evaluate(`(() => { const p = document.querySelector('.inspectorPanel:not([hidden])');
          [...p.querySelectorAll('button')].find(b => b.textContent.trim()==='Add cue').click();
          const d = p.querySelector('details.formDisclosure'); if (d) d.open = true; })()`);
        await t.waitFor("Boolean(document.querySelector('.inspectorPanel:not([hidden]) .cue'))",10,"caption cue");
      }
      failures.push(...await axe(`${view} editor, ${theme}, ${name} tab`));
    }
    // The shortcut list and a collapsed workspace are part of the editor too.
    await t.evaluate("document.querySelector('.editorBar details.shortcuts').open = true");
    failures.push(...await axe(`${view} editor, ${theme}, shortcut list open`));
    await t.evaluate("document.querySelector('.editorBar details.shortcuts').open = false");
    // The cue above made the draft unsaved, so the discard dialog can be scanned as well.
    await t.evaluate(`(${triggers[0][1]}).click()`);
    await dialogOpen("Discard unsaved changes?");
    failures.push(...await axe(`${view} editor, ${theme}, discard dialog`));
    await escape();
    await noDialog();
    return failures;
  }
  await t.test("axe check itself reports a planted missing alt text and a low-contrast label", async () => {
    await goto("dashboard");
    await t.evaluate(`(() => { const box = document.createElement('div'); box.id = 'planted-axe';
      box.innerHTML = '<img src="data:image/gif;base64,R0lGODlhAQABAAAAACw="><p style="color:#999;background:#aaa">Low contrast</p>';
      document.querySelector('main').append(box); })()`);
    const found = (await axe("planted")).join(" | ");
    await t.evaluate("document.getElementById('planted-axe').remove()");
    t.assert(/image-alt/.test(found) && /color-contrast/.test(found) && /#planted-axe/.test(found),"axe should report the planted problems, got: "+found);
  });

  for (const theme of THEMES) for (const view of VIEWS) {
    await t.test(`axe: ${VIEW_NAMES[view]} has no WCAG 2 A/AA violations in ${theme==="dark" ? "Dark" : "Light"}`, async () => {
      await goto("dashboard");
      await setTheme(theme);
      await goto(view);
      await confirmTheme(theme);
      const failures = view==="highlight" || view==="story" ? await axeEditor(view,theme) : await axe(`${VIEW_NAMES[view]}, ${theme}`);
      if (view==="project") {
        await t.evaluate(`(() => { const d = document.querySelector('.workHead details.menu'); d.open = true; d.querySelector('button.danger').click(); })()`);
        await dialogOpen("Delete project?");
        failures.push(...await axe(`project page, ${theme}, delete dialog`));
        await escape();
        await noDialog();
      }
      t.assert(!failures.length,`${failures.length} axe violation(s):\n${failures.join("\n")}`);
    });
  }

  // The read-only System section on Settings (GET /api/system): three headed cards, text status badges, no axe violations.
  await t.test("Settings shows the System section with Health, Storage and Jobs, and axe passes in Light and Dark", async () => {
    const failures = [];
    for (const theme of THEMES) {
      await goto("dashboard");
      await setTheme(theme);
      await t.evaluate("[...document.querySelectorAll('.sidebar nav button')].find(b => b.textContent.trim()==='Settings').click()");
      await t.waitFor("document.querySelectorAll('[data-system-card]').length===3",20,"system cards");
      await confirmTheme(theme);
      const view = await t.evaluate(`(() => { const s = document.querySelector('[data-system]'); return {
        heading: s.querySelector('h2').textContent.trim(), cards: [...s.querySelectorAll('[data-system-card] h3')].map(h => h.textContent.trim()),
        badges: [...s.querySelectorAll('[data-system-status]')].map(b => b.textContent.trim()), text: s.innerText}; })()`);
      t.equal(view.heading,"System","section heading");
      t.equal(view.cards,["Health","Storage","Jobs"],"card headings");
      t.assert(view.badges.length>=5 && view.badges.every(Boolean),"text badges: "+view.badges);
      t.assert(/Nothing is deleted automatically/.test(view.text),"no-deletion statement");
      failures.push(...await axe(`settings with System section, ${theme}`));
    }
    t.assert(!failures.length,`${failures.length} axe violation(s):\n${failures.join("\n")}`);
  });

  // ---------- 5. horizontal overflow ----------
  // An element counts as overflowing when the part of it that is actually painted (its box cut down to every
  // ancestor that clips or scrolls horizontally, such as .rulerScroll) reaches past the viewport edge.
  // Separately: no container may scroll sideways at 100% zoom, and no control may be cut off by a clipping ancestor.
  const OVERFLOW = `(() => {
    const limit = document.documentElement.clientWidth;
    const name = e => e.tagName.toLowerCase()+(e.id ? '#'+e.id : '')+(typeof e.className==='string' && e.className ? '.'+e.className.trim().split(/\\s+/).join('.') : '')+
      (e.getAttribute('aria-label') ? '[aria-label="'+e.getAttribute('aria-label')+'"]' : '');
    const path = e => { const parts = []; for (let n=e; n && n!==document.body && parts.length<4; n=n.parentElement) parts.unshift(name(n)); return parts.join(' > '); };
    const result = {innerWidth,clientWidth:limit,scrollWidth:document.documentElement.scrollWidth,bodyScrollWidth:document.body.scrollWidth,
      past:[],scrolling:[],cut:[]};
    for (const e of document.body.querySelectorAll('*')) {
      if (e.closest('svg') && e.tagName.toLowerCase()!=='svg') continue;
      const r = e.getBoundingClientRect();
      if (!r.width || !r.height) continue;
      const s = getComputedStyle(e);
      if (s.visibility!=='visible') continue;
      let left = r.left, right = r.right, cutBy = null;
      for (let a=e.parentElement; a && a!==document.body; a=a.parentElement) {
        const as = getComputedStyle(a);
        if (as.overflowX==='visible') continue;
        const ar = a.getBoundingClientRect();
        if ((as.overflowX==='hidden' || as.overflowX==='clip') && (r.left<ar.left-1 || r.right>ar.right+1) && !cutBy) cutBy = a;
        left = Math.max(left,ar.left); right = Math.min(right,ar.right);
      }
      if (right>left && (right>limit+1 || left<-1) && result.past.length<25)
        result.past.push(path(e)+' ['+Math.round(left)+'..'+Math.round(right)+' of '+limit+']');
      if ((s.overflowX==='auto' || s.overflowX==='scroll') && e.scrollWidth>e.clientWidth+1)
        result.scrolling.push(path(e)+' scrollWidth '+e.scrollWidth+' > clientWidth '+e.clientWidth);
      if (cutBy && e.matches('button,a[href],input,select,textarea,summary,[role=slider],[role=tab]') && result.cut.length<25)
        result.cut.push(path(e)+' ['+Math.round(r.left)+'..'+Math.round(r.right)+'] cut by '+name(cutBy));
    }
    return result;
  })()`;
  await t.test("overflow check itself reports a planted wide element, a clipped control and a sideways-scrolling box", async () => {
    await goto("dashboard");
    await t.evaluate(`(() => { const box = document.createElement('div'); box.id = 'planted-overflow';
      box.innerHTML = '<div id="planted-wide" style="width:3000px;height:10px"></div>' +
        '<div id="planted-clip" style="width:200px;overflow:hidden"><button id="planted-button" style="width:400px">Cut</button></div>' +
        '<div id="planted-scroll" style="width:200px;overflow-x:auto"><div style="width:500px;height:10px"></div></div>';
      document.querySelector('.content').append(box); })()`);
    await settle();
    const found = await t.evaluate(OVERFLOW);
    await t.evaluate("document.getElementById('planted-overflow').remove()");
    t.assert(found.scrollWidth>found.clientWidth,"planted wide element should make the page scroll sideways");
    t.assert(found.past.some(item => item.includes("#planted-wide")),"planted wide element should be listed: "+found.past.join("; "));
    t.assert(!found.past.some(item => item.includes("#planted-button")),"a clipped element is not counted as extending past the viewport");
    t.assert(found.cut.some(item => item.includes("#planted-button")),"planted clipped button should be listed: "+found.cut.join("; "));
    t.assert(found.scrolling.some(item => item.includes("#planted-scroll")),"planted scrolling box should be listed: "+found.scrolling.join("; "));
    await settle();
    const clean = await t.evaluate(OVERFLOW);
    t.equal([clean.scrollWidth<=clean.clientWidth,clean.past,clean.cut,clean.scrolling],[true,[],[],[]],"dashboard is clean again once the planted elements are removed");
  });

  for (const theme of THEMES) for (const view of VIEWS) {
    await t.test(`no horizontal overflow: ${VIEW_NAMES[view]} in ${theme==="dark" ? "Dark" : "Light"} at ${SIZES.map(([w,h]) => w+"x"+h).join(", ")}`, async () => {
      const problems = [];
      try {
        await goto("dashboard");
        await setTheme(theme);
        await goto(view);
        for (const [width,height] of SIZES) {
          await t.viewport(width,height);
          await t.waitFor(`innerWidth===${width} && innerHeight===${height}`,10,`viewport ${width}x${height}`);
          await settle();
          await confirmTheme(theme);
          if (view==="highlight" || view==="story") {
            const state = await panels();
            // Under 1024 px the inspector moves under the preview: two columns, both panels still shown.
            t.assert(state.railShown && state.inspectorShown && state.columns===(width>=1024 ? 3 : 2),`${width}x${height}: both editor panels should be open for this check (columns ${state.columns})`);
          }
          const found = await t.evaluate(OVERFLOW);
          await t.shot(`overflow-${view}-${theme}-${width}x${height}.jpg`);
          const at = `${width}x${height}`;
          if (found.innerWidth!==width) problems.push(`${at}: innerWidth is ${found.innerWidth}`);
          if (found.scrollWidth>found.clientWidth || found.scrollWidth>found.innerWidth || found.bodyScrollWidth>found.clientWidth)
            problems.push(`${at}: the page scrolls sideways (html scrollWidth ${found.scrollWidth}, body ${found.bodyScrollWidth}, clientWidth ${found.clientWidth}, innerWidth ${found.innerWidth})`);
          for (const item of found.past) problems.push(`${at}: extends past the viewport: ${item}`);
          for (const item of found.scrolling) problems.push(`${at}: container scrolls sideways: ${item}`);
          for (const item of found.cut) problems.push(`${at}: control cut off: ${item}`);
        }
      } finally {
        await t.viewport(1366,768);
        await t.waitFor("innerWidth===1366 && innerHeight===768",10,"default viewport");
      }
      t.assert(!problems.length,`${problems.length} overflow problem(s):\n${problems.join("\n")}`);
    });
  }

  // ---------- 6. export confirmation (runs a local render, so it goes last) ----------
  await t.test("export and re-export dialogs focus Cancel; Escape renders nothing, Render MP4 queues the export", async () => {
    await goto("dashboard");
    await setTheme("light");
    await t.openProject(title);
    const renders = async () => (await api.get("projects/"+project.id)).jobs.filter(job => job.kind==="render").length;
    await t.evaluate(`[...document.querySelector('.candidate').querySelectorAll('button')].find(b => b.textContent.trim()==='Approve').click()`);
    await t.waitFor("document.querySelector('.candidate .statusPill').textContent.trim()==='Approved'",10,"clip approved");
    await t.evaluate(`[...document.querySelector('.candidate').querySelectorAll('button')].find(b => b.textContent.trim()==='Preview').click()`);
    await t.waitFor("Boolean(document.querySelector('.preview'))",10,"preview panel");
    const exportButton = "[...document.querySelectorAll('.preview .actions button')].find(b => /xport MP4$/.test(b.textContent.trim()))";
    const openExport = async heading => {
      await t.waitFor(`(() => { const b = ${exportButton}; return Boolean(b) && !b.disabled; })()`,15,"export button enabled");
      await t.evaluate(`(() => { const b = ${exportButton}; b.focus(); b.click(); })()`);
      await dialogOpen(heading);
    };
    await openExport("Export this clip?");
    await assertCancelFocused("Export this clip");
    await escape();
    await noDialog();
    t.assert(await t.evaluate(`document.activeElement===${exportButton}`),"focus should return to the Export MP4 button after Escape");
    await settle();
    t.equal(await renders(),0,"render jobs after Escape");
    t.assert(!(await t.evaluate("Boolean(document.querySelector('.toast'))")) || (await t.evaluate("document.querySelector('.toast').textContent.trim()"))!=="Export queued","no export toast after Escape");

    await openExport("Export this clip?");
    await assertCancelFocused("Export this clip (second time)");
    await t.evaluate("document.querySelector('dialog[open] .actions button.primary').click()");
    await t.waitFor("document.querySelector('.toast')?.textContent.trim()==='Export queued'",15,"export toast");
    t.equal(await renders(),1,"render jobs after Render MP4");
    const done = await waitForExport(project.id,highlightClip.id);
    const version = done.clips[HIGHLIGHT].mediaVersion;
    await t.waitFor(`(() => { const b = ${exportButton}; return Boolean(b) && b.textContent.trim()==='Re-export MP4' && !b.disabled; })()`,30,"re-export button");

    await openExport("Re-export this clip?");
    await assertCancelFocused("Re-export this clip");
    await escape();
    await noDialog();
    await settle();
    const after = await api.get("projects/"+project.id);
    t.equal(after.jobs.filter(job => job.kind==="render").length,1,"render jobs after cancelling the re-export");
    t.equal(after.clips[HIGHLIGHT].mediaVersion,version,"exported media untouched after cancelling the re-export");
  });

  if (notes.length) console.log("  notes:\n"+[...new Set(notes)].map(text => "    - "+text).join("\n"));
});
