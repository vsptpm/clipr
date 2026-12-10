// End-to-end browser workflow on a sandbox Studio (never the live ports), sprints 16 and 17:
//   YouTube URL -> project -> download (cancelled once, then retried) -> watch source -> mark a moment -> offline
//   highlights with clip building -> review -> edit layout -> approve -> export (cancelled once, then exported),
//   with screenshots of each step and samples of the progress bars.
//   node tests/ui_workflow.mjs WEB_URL OUT_DIR YOUTUBE_URL DURATION LANGUAGE
// The download needs the owner's rights confirmation for the video; the analysis is the offline rules route.
import {spawn} from "node:child_process";
import {existsSync, mkdirSync, writeFileSync} from "node:fs";
import {join} from "node:path";

const [web, out, url, duration, language = "ml"] = process.argv.slice(2);
if (!web || !out || !url || !duration) { console.error("usage: node tests/ui_workflow.mjs WEB OUT URL DURATION [LANGUAGE]"); process.exit(2); }
// The live Studio only with an explicit owner-approved acceptance run; it then works in its own labelled project.
const LIVE = /:(3011|8010)\b/.test(web);
if (LIVE && process.env.CLIPR_LIVE_ACCEPTANCE!=="1") { console.error("Refusing to drive the live Studio"); process.exit(2); }
const LABEL = process.env.CLIPR_WORKFLOW_LABEL || "[Sprint 17 workflow]";
mkdirSync(out,{recursive:true});
const delay = ms => new Promise(r => setTimeout(r,ms));
const chrome = [process.env.CLIPR_TEST_CHROME,"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "C:/Program Files/Google/Chrome/Application/chrome.exe","/usr/bin/google-chrome"].filter(Boolean).find(p => existsSync(p));
const port = 9382;
const browser = spawn(chrome,["--headless=new","--disable-gpu","--no-first-run","--mute-audio","--autoplay-policy=no-user-gesture-required",
  "--remote-debugging-port="+port,"--user-data-dir="+join(out,".chrome"),"--window-size=1280,800","about:blank"],{stdio:"ignore"});
let page;
for (let i=0; i<60 && !page; i++) {
  try { page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(r => r.type==="page"); } catch {}
  if (!page) await delay(250);
}
const socket = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((res,rej) => { socket.onopen=res; socket.onerror=rej; });
let seq = 0; const pending = new Map(); const errors = [];
socket.onmessage = ({data}) => {
  const m = JSON.parse(data);
  if (m.id && pending.has(m.id)) { const h = pending.get(m.id); pending.delete(m.id); m.error ? h.reject(Error(m.error.message)) : h.resolve(m.result); }
  else if (m.method==="Runtime.exceptionThrown") errors.push(m.params.exceptionDetails.exception?.description?.slice(0,200));
  else if (m.method==="Page.javascriptDialogOpening") void send("Page.handleJavaScriptDialog",{accept:true});
};
const send = (method,params={}) => new Promise((resolve,reject) => { const id=++seq; pending.set(id,{resolve,reject}); socket.send(JSON.stringify({id,method,params})); });
for (const d of ["Page","Runtime"]) await send(d+".enable");
await send("Emulation.setDeviceMetricsOverride",{width:1280,height:800,deviceScaleFactor:1,mobile:false});
async function evaluate(expression) {
  const r = await send("Runtime.evaluate",{expression,returnByValue:true,awaitPromise:true});
  if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result.value;
}
async function waitFor(expression, seconds, label) {
  for (let i=0; i<seconds*5; i++) { try { const v = await evaluate(expression); if (v) return v; } catch {} await delay(200); }
  throw Error("Timed out: "+label);
}
let shotIndex = 0;
async function shot(name) {
  const {data} = await send("Page.captureScreenshot",{format:"png"});
  writeFileSync(join(out,`${String(++shotIndex).padStart(2,"0")}-${name}.png`),Buffer.from(data,"base64"));
}
const q = JSON.stringify;
const click = (text, scope = "button") => waitFor(`(() => { const e = [...document.querySelectorAll(${q(scope)})].find(e => e.offsetParent!==null && e.textContent.trim().startsWith(${q(text)}) && !e.disabled); if (e) { e.click(); return true; } })()`,30,"click "+text);
const setValue = (selector, value) => evaluate(`(() => { const el = document.querySelector(${q(selector)});
  const proto = el.tagName==="SELECT" ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto,"value").set.call(el,${q(String(value))});
  el.dispatchEvent(new Event(el.tagName==="SELECT" ? "change" : "input",{bubbles:true})); return true; })()`);
const log = [];
const step = (name, detail = "") => { const line = `${new Date().toISOString().slice(11,19)} ${name}${detail ? ": "+detail : ""}`; log.push(line); console.log(line); };
/** Sample the visible progress UI while a job runs, keeping a few screenshots. */
async function watchJob(name, done, seconds) {
  const samples = [];
  const started = Date.now();
  let shots = 0;
  while (Date.now()-started < seconds*1000) {
    const state = await evaluate(`(() => { const p = [...document.querySelectorAll('[data-job-progress]')].map(e => ({mode:e.dataset.jobProgress,
      text:e.innerText.replace(/\\s+/g," ").slice(0,160), value:e.querySelector('[role=progressbar]')?.getAttribute('aria-valuenow')}));
      return {p, done: ${done}}; })()`);
    if (state.p.length) samples.push({t:Math.round((Date.now()-started)/1000),...state.p[0]});
    if (state.p.length && shots<3 && (Date.now()-started) > shots*8000) { await shot(`${name}-progress-${shots}`); shots++; }
    if (state.done) break;
    await delay(1500);
  }
  step(name+" progress samples",JSON.stringify(samples.filter((s,i,a) => i===0 || s.text!==a[i-1].text).slice(0,12)));
  return samples;
}

try {
  await send("Page.navigate",{url:web});
  await waitFor("Boolean(document.querySelector('.urlbar input'))",60,"dashboard");
  await shot("dashboard");
  await setValue(".urlbar input",url);
  await evaluate("document.querySelector('.urlbar').requestSubmit()");
  await waitFor("Boolean(document.querySelector('input[name=duration]'))",20,"project form");
  await delay(2500);
  if (!(await evaluate("document.querySelector('input[name=duration]').value"))) await setValue("input[name=duration]",duration);
  await setValue("select[name=language]",language);
  await setValue("input[name=title]",LABEL+" "+new Date().toISOString().slice(0,16));
  await shot("project-form");
  await click("Create project");
  step("project created");
  await waitFor("Boolean(document.querySelector('[data-source-empty]'))",30,"source tab without video");
  await waitFor("[...document.querySelectorAll('h3')].some(h => h.textContent==='Download from YouTube')",20,"download form");
  await setValue(".assets select","480");
  await evaluate("[...document.querySelectorAll('.assets label.check input')].find(i => i.closest('form')?.querySelector('h3')?.textContent==='Download from YouTube').click()");
  await shot("download-form");
  await click("Download source video");
  step("download queued");
  // Cancel once a measured percentage shows (or after 40 s), then retry: recovery starts a fresh transfer.
  await watchJob("download-before-cancel","document.querySelector('[data-job-progress=determinate]') && Number(document.querySelector('[data-job-progress] [role=progressbar]')?.getAttribute('aria-valuenow'))>=5",40);
  await shot("download-measured");
  await click("Processing",".projectTabs button");
  await click("Cancel",".jobs .job[data-job-state=running] button");
  await waitFor("document.querySelector('.jobs .job')?.dataset.jobState==='cancelled'",60,"download cancelled");
  step("download cancelled",await evaluate("document.querySelector('.jobs .job').innerText.replace(/\\s+/g,' ').slice(0,200)"));
  await shot("download-cancelled");
  await click("Retry",".jobs .job[data-job-state=cancelled] button");
  step("download retried");
  await click("Source assets",".projectTabs button");
  await watchJob("download","Boolean(document.querySelector('.sourcePlayback video'))",900);
  await waitFor("(() => { const v = document.querySelector('.sourcePlayback video'); return v && v.readyState>=1 && v.duration>0; })()",60,"player metadata");
  const facts = await evaluate("document.querySelector('[data-source-facts]').innerText.replace(/\\s+/g,' ')");
  step("source facts",facts);
  // Watch: play two seconds, then seek near the end of the full source.
  const played = await evaluate(`(async () => { const v = document.querySelector('.sourcePlayback video'); v.muted = true;
    await v.play(); const a = v.currentTime; await new Promise(r => setTimeout(r,2200)); v.pause(); return [a, v.currentTime, v.duration]; })()`);
  step("played",JSON.stringify(played));
  const seekTo = async s => evaluate(`(async () => { const v = document.querySelector('.sourcePlayback video');
    await new Promise(r => { v.addEventListener('seeked',r,{once:true}); v.currentTime=${s}; }); return v.currentTime; })()`);
  step("seek late",String(await seekTo(Math.floor(played[2])-20)));
  await delay(600);
  await shot("source-player");
  await seekTo(600); await evaluate("document.querySelector('[data-mark-start]').click()");
  await seekTo(614); await evaluate("document.querySelector('[data-mark-end]').click()");
  await setValue('[data-visual-moment] input[placeholder="Milk boils over"]',"Workflow visual moment");
  await shot("mark-moment");
  await evaluate("document.querySelector('[data-visual-moment]').requestSubmit()");
  await waitFor("Boolean(document.querySelector('[data-visual-origin=manual]'))",20,"visual clip");
  step("visual moment created");
  // The same form makes a clip with captions (UIX-028).
  await click("Source assets",".projectTabs button");
  await waitFor("Boolean(document.querySelector('[data-visual-moment]'))",20,"marking form again");
  await waitFor("(() => { const v = document.querySelector('.sourcePlayback video'); return v && v.readyState>=1; })()",30,"player again");
  await evaluate("document.querySelector('[data-visual-moment] input[value=captioned]').click()");
  await seekTo(300); await evaluate("document.querySelector('[data-mark-start]').click()");
  await seekTo(330); await evaluate("document.querySelector('[data-mark-end]').click()");
  await setValue('[data-visual-moment] input[placeholder="Milk boils over"]',"Workflow clip with captions");
  await shot("mark-captioned");
  await evaluate("document.querySelector('[data-visual-moment]').requestSubmit()");
  await waitFor("[...document.querySelectorAll('.candidate h3')].some(h => h.textContent==='Workflow clip with captions')",20,"captioned clip");
  step("clip with captions created");
  // Analyse offline with local clip building.
  await evaluate("document.querySelector('[data-build-clips] input').click()");
  await evaluate("document.querySelector('.workHead details.menu').open = true");
  await click("Highlights without AI");
  await waitFor("Boolean(document.querySelector('dialog[open]'))",10,"confirm dialog");
  await shot("analyse-confirm");
  await click("Find highlights locally","dialog[open] button");
  step("offline highlights queued");
  // Wait for the job to show as running before watching for it to finish (it can be quick when parts are cached).
  // Done when the analysis's own clips are listed (the two marked clips are already there), or its job has ended.
  await watchJob("analysis",`document.querySelectorAll('.reviewSection .candidate').length>0 || document.querySelectorAll('.candidate').length>2 ||
    [...document.querySelectorAll('.jobs .job')].some(j => /highlights/i.test(j.innerText) && ['completed','failed','cancelled'].includes(j.dataset.jobState))`,1500);
  await shot("analysis-finished");
  await click("Clips",".projectTabs button");
  await waitFor("document.querySelectorAll('.candidate').length>1",30,"clips");
  await delay(1000);
  await shot("review-clips");
  const summary = await evaluate(`(() => ({cards: document.querySelectorAll('.candidate').length,
    review: document.querySelectorAll('.reviewSection .candidate').length, scores: /AI score/.test(document.body.innerText),
    estimated: document.querySelectorAll('[data-caption-timing=estimated]').length}))()`);
  step("review list",JSON.stringify(summary));
  await evaluate("document.querySelector('.reviewSection')?.scrollIntoView()");
  await delay(400);
  await shot("needs-review-section");
  // Edit the first review clip: automatic layout, then save.
  await evaluate("[...(document.querySelector('.reviewSection .candidate') ?? document.querySelector('.candidate')).querySelectorAll('button')].find(b => b.textContent.trim()==='Edit').click()");
  await waitFor("Boolean(document.querySelector('.editorPanels'))",30,"editor");
  await waitFor("(() => { const v = document.querySelector('.editMonitor video'); return v && v.readyState>=1; })()",30,"editor preview");
  // Rebuild captions from inside the editor (UIX-022); the editor reopens on the new revision.
  await click("Captions",".inspector [role=tab]");
  if (await evaluate("Boolean(document.querySelector('[data-rebuild-captions]'))")) {
    const revision = await evaluate("document.querySelector('.editorBar span')?.innerText");
    await evaluate("document.querySelector('[data-rebuild-captions]').click()");
    await waitFor("/Captions rebuilt/.test(document.body.innerText)",60,"captions rebuilt");
    await waitFor("Boolean(document.querySelector('.editorPanels'))",30,"editor reopened");
    step("captions rebuilt in the editor",revision);
    await shot("editor-captions-rebuilt");
  } else step("rebuild captions not offered","the clip has no saved captions");
  const chooseLayout = value => evaluate(`(() => { const label = [...document.querySelectorAll('.inspectorPanel:not([hidden]) label')].find(l => l.textContent.trim().startsWith('Layout'));
    const s = label.querySelector('select'); Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(s,${q(value)});
    s.dispatchEvent(new Event('change',{bubbles:true})); })()`);
  await click("Layout",".inspector [role=tab]");
  await chooseLayout("split");
  await waitFor("Boolean(document.querySelector('[data-split-preview]'))",10,"split preview");
  await delay(800);
  await shot("editor-split-preview");
  step("split preview shown",await evaluate("document.querySelector('.sourceCaption')?.className || 'no caption at this moment'"));
  await chooseLayout("auto");
  await waitFor("document.querySelector('[data-auto-plan]')?.dataset.autoPlan==='not-planned' && Boolean(document.querySelector('[data-layout-unplanned]'))",10,"automatic not calculated");
  await evaluate("document.querySelector('[data-plan-layout]').click()");
  await waitFor("document.querySelector('[data-auto-plan]')?.dataset.autoPlan==='planned'",120,"automatic planned");
  step("automatic layout planned",await evaluate("document.querySelector('[data-auto-plan]').innerText.replace(/\\s+/g,' ')"));
  await delay(600);
  await shot("editor-layout");
  await click("Save changes",".editorBar button");
  await waitFor("Boolean(document.querySelector('.candidate')) && !document.querySelector('.editorPanels')",30,"back to clips");
  step("edit saved");
  await evaluate("[...(document.querySelector('.reviewSection .candidate') ?? document.querySelector('.candidate')).querySelectorAll('button')].find(b => b.textContent.trim()==='Approve').click()");
  await waitFor("[...document.querySelectorAll('.candidate')].some(c => c.dataset.review!==undefined && c.innerText.includes('Approved'))",30,"approved");
  await evaluate("[...document.querySelectorAll('.candidate')].find(c => c.dataset.review!==undefined && c.innerText.includes('Approved')).querySelector('.primary').click()");
  await waitFor("Boolean(document.querySelector('.preview'))",20,"preview panel");
  await click("Export MP4",".preview button");
  await click("Render MP4","dialog[open] button");
  step("export queued");
  // Cancel the first render once it reports rendered time, then export again.
  const exportSamples = async (seconds, done) => {
    const seen = []; const started = Date.now();
    while (Date.now()-started < seconds*1000) {
      const s = await evaluate(`(() => { const e = document.querySelector('[data-export-progress]'); return {text: e?.innerText.replace(/\\s+/g,' ') ?? null,
        value: e?.querySelector('[role=progressbar]')?.getAttribute('aria-valuenow') ?? null, done: Boolean(${done})}; })()`);
      if (s.text && (!seen.length || seen.at(-1).text!==s.text)) seen.push({t:Math.round((Date.now()-started)/1000),...s});
      if (s.done) break;
      await delay(700);
    }
    return seen;
  };
  const beforeCancel = await exportSamples(120,"document.querySelector('[data-export-progress] [role=progressbar][aria-valuenow]')");
  step("export before cancel",JSON.stringify(beforeCancel.slice(0,10)));
  await shot("export-measured");
  await click("Processing",".projectTabs button");
  await click("Cancel",".jobs .job[data-job-state=running] button");
  await waitFor("[...document.querySelectorAll('.jobs .job')].some(j => j.dataset.jobState==='cancelled' && /Rendering|Export/i.test(j.innerText))",60,"export cancelled");
  step("export cancelled");
  await click("Clips",".projectTabs button");
  await waitFor("[...document.querySelectorAll('.candidate')].some(c => c.dataset.review!==undefined && c.innerText.includes('Approved'))",30,"clips again");
  await evaluate("[...document.querySelectorAll('.candidate')].find(c => c.dataset.review!==undefined && c.innerText.includes('Approved')).querySelector('.primary').click()");
  await waitFor("Boolean(document.querySelector('.preview'))",20,"preview panel again");
  await click("Export MP4",".preview button");
  await click("Render MP4","dialog[open] button");
  step("export queued again");
  const exportRun = await exportSamples(900,"document.querySelector('.preview video.vertical')");
  step("export samples",JSON.stringify(exportRun.slice(0,14)));
  await waitFor("(() => { const v = document.querySelector('.preview video.vertical'); return v && v.readyState>=1 && v.duration>0; })()",60,"exported preview");
  const exported = await evaluate("(() => { const v = document.querySelector('.preview video.vertical'); return [v.videoWidth, v.videoHeight, v.duration, document.querySelector('.exportMeta').innerText]; })()");
  step("export preview",JSON.stringify(exported));
  await shot("export-done");
} catch (error) {
  step("FAILED",error.message);
  await shot("failure").catch(() => {});
  process.exitCode = 1;
} finally {
  step("page errors",JSON.stringify(errors));
  writeFileSync(join(out,"workflow.log"),log.join("\n")+"\n");
  socket.close(); browser.kill();
}
