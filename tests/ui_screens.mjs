// Read-only screenshots of every major Studio screen at the release viewports (UIX audit, sprint 16).
//   node tests/ui_screens.mjs WEB_URL OUT_DIR [project-title-fragment ...]
// It only navigates, opens tabs and opens the editor; it never saves, approves, exports or analyses. Safe on the
// live Studio. It also reports horizontal overflow and elements that spill out of the viewport.
import {spawn} from "node:child_process";
import {existsSync, mkdirSync, writeFileSync} from "node:fs";
import {join} from "node:path";

const [web, out, ...titles] = process.argv.slice(2);
if (!web || !out) { console.error("usage: node tests/ui_screens.mjs WEB_URL OUT_DIR [title ...]"); process.exit(2); }
mkdirSync(out,{recursive:true});
// CLIPR_SCREENS_SIZES="1024x768,768x1024" and CLIPR_SCREENS_THEME=light|dark override the defaults (sprint 17).
const SIZES = process.env.CLIPR_SCREENS_SIZES ? process.env.CLIPR_SCREENS_SIZES.split(",").map(v => v.split("x").map(Number)) :
  [[1280,800],[1440,900],[1920,1080]];
const THEME = process.env.CLIPR_SCREENS_THEME;
const delay = ms => new Promise(r => setTimeout(r,ms));
const chrome = [process.env.CLIPR_TEST_CHROME,"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "C:/Program Files/Google/Chrome/Application/chrome.exe","/usr/bin/google-chrome"].filter(Boolean).find(p => existsSync(p));
const port = 9381;
const profile = join(out,".chrome");
const browser = spawn(chrome,["--headless=new","--disable-gpu","--no-first-run","--mute-audio","--hide-scrollbars",
  "--remote-debugging-port="+port,"--user-data-dir="+profile,"about:blank"],{stdio:"ignore"});
let page;
for (let i=0; i<60 && !page; i++) {
  try { page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(r => r.type==="page"); } catch {}
  if (!page) await delay(250);
}
const socket = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((res,rej) => { socket.onopen=res; socket.onerror=rej; });
let seq = 0; const pending = new Map();
socket.onmessage = ({data}) => { const m = JSON.parse(data); if (m.id && pending.has(m.id)) { const h = pending.get(m.id); pending.delete(m.id); m.error ? h.reject(Error(m.error.message)) : h.resolve(m.result); } };
const send = (method,params={}) => new Promise((resolve,reject) => { const id=++seq; pending.set(id,{resolve,reject}); socket.send(JSON.stringify({id,method,params})); });
await send("Page.enable"); await send("Runtime.enable");
await send("Network.enable");
await send("Network.setBlockedURLs",{urls:["*://*.youtube.com/*","*://*.ytimg.com/*","*://*.googleapis.com/*"]});
async function evaluate(expression) {
  const r = await send("Runtime.evaluate",{expression,returnByValue:true,awaitPromise:true});
  if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result.value;
}
async function waitFor(expression, seconds = 20) {
  for (let i=0; i<seconds*10; i++) { try { if (await evaluate(expression)) return true; } catch {} await delay(100); }
  return false;
}
const report = [];
async function shot(name, full = false) {
  await delay(400);
  const issues = await evaluate(`(() => {
    const w = document.documentElement.clientWidth, out = [];
    if (document.documentElement.scrollWidth > w+1) out.push("page scrolls horizontally: "+document.documentElement.scrollWidth+" > "+w);
    for (const e of document.querySelectorAll("button,input,select,a,[role=tab]")) {
      const r = e.getBoundingClientRect(); if (!r.width || e.closest("[hidden]")) continue;
      if (r.right > w+1) out.push("spills right: "+(e.getAttribute("aria-label")||e.textContent.trim()).slice(0,40));
    }
    const heights = {}; for (const b of document.querySelectorAll("button")) { const r=b.getBoundingClientRect(); if (r.height) heights[Math.round(r.height)] = (heights[Math.round(r.height)]||0)+1; }
    return {issues: out.slice(0,12), buttonHeights: heights, pageHeight: document.documentElement.scrollHeight};
  })()`);
  const params = {format:"png"};
  if (full) {
    const {contentSize} = await send("Page.getLayoutMetrics");
    params.clip = {x:0,y:0,width:contentSize.width,height:Math.min(contentSize.height,4000),scale:1};
    params.captureBeyondViewport = true;
  }
  const {data} = await send("Page.captureScreenshot",params);
  writeFileSync(join(out,name+".png"),Buffer.from(data,"base64"));
  report.push({name,...issues});
}
const clickText = (text, selector = "button,[role=tab]") => evaluate(`(() => { const e = [...document.querySelectorAll(${JSON.stringify(selector)})].find(e => e.offsetParent!==null && e.textContent.trim().startsWith(${JSON.stringify(text)})); if (e) e.click(); return Boolean(e); })()`);

if (THEME) {
  await send("Page.navigate",{url:web});
  await waitFor("document.readyState==='complete'",30);
  await evaluate(`localStorage.setItem("clipr-appearance",${JSON.stringify(THEME)})`);
}
for (const [w,h] of SIZES) {
  await send("Emulation.setDeviceMetricsOverride",{width:w,height:h,deviceScaleFactor:1,mobile:false});
  await send("Page.navigate",{url:web});
  await waitFor("document.readyState==='complete' && Boolean(document.querySelector('.projectCard,.empty,.sidebar'))",60);
  await delay(800);
  await shot(`${w}-dashboard`);
  for (const [i,title] of titles.entries()) {
    await send("Page.navigate",{url:web});
    await waitFor(`Boolean([...document.querySelectorAll('.projectCard')].find(c => c.textContent.includes(${JSON.stringify(title)})))`,30);
    await evaluate(`[...document.querySelectorAll('.projectCard')].find(c => c.textContent.includes(${JSON.stringify(title)})).click()`);
    await waitFor("Boolean(document.querySelector('.candidate,.empty'))",30);
    await delay(800);
    await shot(`${w}-project${i}-clips`);
    for (const tab of ["Source assets","Processing"]) {
      if (await clickText(tab)) { await delay(700); await shot(`${w}-project${i}-${tab.split(" ")[0].toLowerCase()}`); }
    }
    await clickText("Clips");
    await delay(500);
    const opened = await evaluate(`(() => { const b = [...document.querySelectorAll('.candidate button')].find(b => b.textContent.trim()==='Edit'); if (b) b.click(); return Boolean(b); })()`);
    if (opened && await waitFor("Boolean(document.querySelector('.editorPanels'))",20)) {
      await delay(1500);
      await shot(`${w}-project${i}-editor`);
      for (const tab of ["Layout","Captions","Export"]) {
        if (await clickText(tab,".editorPanels [role=tab], .editorPanels button")) { await delay(500); await shot(`${w}-project${i}-editor-${tab.split(" ")[0].toLowerCase()}`); }
      }
    }
  }
}
writeFileSync(join(out,"report.json"),JSON.stringify(report,null,1));
for (const r of report) console.log(r.name.padEnd(36),JSON.stringify(r.buttonHeights),r.issues.join(" | "));
socket.close(); browser.kill();
