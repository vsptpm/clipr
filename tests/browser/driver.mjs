// Shared driver for the browser regression suites: one headless Chrome per suite, driven over the
// DevTools protocol, against the sandbox Studio started by tests/run_browser_regression.py.
import {spawn, execFileSync} from "node:child_process";
import {existsSync, mkdirSync, readFileSync, writeFileSync} from "node:fs";
import {join} from "node:path";

export const API = process.env.CLIPR_TEST_API || "http://127.0.0.1:8011";
export const WEB = process.env.CLIPR_TEST_WEB || "http://127.0.0.1:3012";
export const FIXTURE = process.env.CLIPR_TEST_FIXTURE;
export const FIXTURE_SECONDS = Number(process.env.CLIPR_TEST_FIXTURE_SECONDS || 60);
export const ARTIFACTS = process.env.CLIPR_TEST_ARTIFACTS || ".";
export const delay = ms => new Promise(resolve => setTimeout(resolve,ms));
// Modifier bits for Input.dispatchKeyEvent.
export const ALT = 1, CTRL = 2, META = 4, SHIFT = 8;

if (!FIXTURE) { console.error("Run suites through tests/run_browser_regression.py"); process.exit(2); }
if (/:(8010|3011)\b/.test(API+WEB)) { console.error("Refusing to test against the live Studio ports"); process.exit(2); }

async function json(response) {
  if (!response.ok) throw Error(`${response.url} -> ${response.status} ${(await response.text()).slice(0,300)}`);
  return response.json();
}
export const api = {
  get: path => fetch(API+"/api/"+path).then(json),
  post: (path,body) => fetch(API+"/api/"+path,{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(body)}).then(json),
};

/** Create a project on the generated footage with the given candidate highlights and stories. No analysis runs. */
export async function seedProject(title, {clips = [], stories = [], config = {audio:"original"}, automaticLayout = false} = {}) {
  const video = "iZtwPJCZzws";
  // The suites were written for clips that start at the source level. A project made without `config` gets the
  // default, normalised audio, which the export suite checks on its own project.
  const project = await api.post("projects",{url:"https://youtu.be/"+video,duration:FIXTURE_SECONDS,title,config});
  const form = new FormData();
  form.set("kind","source"); form.set("rights","true");
  form.set("file",new Blob([readFileSync(FIXTURE)],{type:"video/mp4"}),"source.mp4");
  await json(await fetch(`${API}/api/projects/${project.id}/assets`,{method:"POST",body:form}));
  // New clips start on Automatic layout (sprint 20). The suites were written for the earlier editor default, a centre
  // crop for highlights and the whole picture for story cuts, so they seed that unless a suite asks for Automatic.
  const layout = (item, mode) => automaticLayout || item.framing ? item : {...item,framing:{mode}};
  const filled = stories.map(story => ({...story,segments:story.segments.map((segment,index) =>
    layout({id:"segment-"+(index+1),sourceVideoId:video,...segment},"full-frame"))}));
  await api.post(`projects/${project.id}/candidates`,{videoId:video,clips:clips.map(clip => layout(clip,"center")),stories:filled});
  return api.get("projects/"+project.id);
}

/** Wait for a clip's export to finish and return the project detail. */
export async function waitForExport(project, clip, previous = null, seconds = 180) {
  for (let i=0; i<seconds*2; i++) {
    const detail = await api.get("projects/"+project);
    const entry = detail.clips.find(item => item.id===clip);
    if (entry?.hasMedia && entry.mediaVersion!==previous) return detail;
    await delay(500);
  }
  throw Error("Export did not finish");
}

export function ffprobe(target, entries = "format=duration:stream=codec_type,width,height") {
  return JSON.parse(execFileSync("ffprobe",["-v","error","-show_entries",entries,"-of","json",target],{encoding:"utf8"}));
}

/** Mean luma of the centre of one decoded frame. The fixture encodes the source second as 40+3*second. */
export function frameLuma(target, at) {
  const raw = execFileSync("ffmpeg",["-nostdin","-v","error","-ss",String(at),"-i",target,"-frames:v","1",
    "-vf","crop=iw/4:ih/8:iw*3/8:ih*7/16,scale=8:8,format=gray","-f","rawvideo","-"],{maxBuffer:1<<20});
  return raw.reduce((sum,value) => sum+value,0)/raw.length;
}
// The grey frame decodes to full range, the fixture formula is in video range.
export const sourceSecondOfLuma = luma => (luma*219/255+16-40)/3;

/** Dominant tone in Hz for a short stretch of audio, by zero crossings. The fixture plays 300+20*second Hz. */
export function toneAt(target, at, length = .2) {
  const raw = execFileSync("ffmpeg",["-nostdin","-v","error","-ss",String(at),"-t",String(length),"-i",target,
    "-vn","-ac","1","-ar","48000","-f","s16le","-"],{maxBuffer:1<<24});
  const samples = new Int16Array(raw.buffer,raw.byteOffset,Math.floor(raw.length/2));
  let crossings = 0;
  for (let i=1; i<samples.length; i++) if ((samples[i-1]<0)!==(samples[i]<0)) crossings++;
  return crossings/2/(samples.length/48000);
}
export const sourceSecondOfTone = hertz => (hertz-300)/20;

export function decodedHash(target, stream) {
  const args = stream==="video" ? ["-map","0:v:0","-f","md5","-"] : ["-map","0:a:0","-f","md5","-"];
  return execFileSync("ffmpeg",["-nostdin","-v","error","-i",target,...args],{encoding:"utf8"}).trim();
}

const chromePaths = [process.env.CLIPR_TEST_CHROME,"C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe","/usr/bin/google-chrome","/usr/bin/chromium",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"].filter(Boolean);

/**
 * Run one suite. `body` receives the tools below and registers checks with `t.test(name, fn)`.
 * A failing test is recorded with a screenshot and the suite carries on; the process exits non-zero.
 */
export async function suite(name, body, {width = 1366, height = 768} = {}) {
  const port = Number(process.env.CLIPR_TEST_BROWSER_PORT || 9372);
  const profile = join(process.env.CLIPR_TEST_SANDBOX || ARTIFACTS,"chrome-"+name);
  const shots = join(ARTIFACTS,name);
  mkdirSync(shots,{recursive:true});
  const executable = chromePaths.find(path => existsSync(path));
  if (!executable) { console.error("Chrome not found. Set CLIPR_TEST_CHROME."); process.exit(2); }
  const browser = spawn(executable,["--headless=new","--disable-gpu","--no-first-run","--no-proxy-server",
    "--disable-background-networking","--mute-audio","--autoplay-policy=no-user-gesture-required",
    ...(process.env.CLIPR_TEST_BROWSER_NO_SANDBOX==="1" ? ["--no-sandbox"] : []),
    `--window-size=${width},${height}`,"--remote-debugging-port="+port,"--user-data-dir="+profile,"about:blank"],
    {windowsHide:true,stdio:"ignore"});
  const failures = [], passes = [], logs = [];
  let socket, code = 1;
  try {
    let page;
    for (let i=0; i<60 && !page; i++) {
      try { page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(row => row.type==="page"); } catch {}
      if (!page) await delay(250);
    }
    if (!page) throw Error("Chrome debugging endpoint unavailable");
    socket = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((resolve,reject) => { socket.onopen=resolve; socket.onerror=reject; });
    let seq = 0;
    const pending = new Map();
    socket.onmessage = ({data}) => {
      const message = JSON.parse(data);
      if (message.id && pending.has(message.id)) {
        const handler = pending.get(message.id);
        pending.delete(message.id);
        if (message.error) handler.reject(Error(message.error.message)); else handler.resolve(message.result);
      } else if (message.method==="Runtime.consoleAPICalled" && message.params.type==="error") {
        logs.push("console.error: "+message.params.args.map(arg => arg.value ?? arg.description).join(" ").slice(0,300));
      } else if (message.method==="Runtime.exceptionThrown") {
        const details = message.params.exceptionDetails;
        logs.push("exception: "+(details.exception?.description || details.text).slice(0,300));
      } else if (message.method==="Page.javascriptDialogOpening") {
        void send("Page.handleJavaScriptDialog",{accept:true});
      }
    };
    socket.onclose = () => { for (const handler of pending.values()) handler.reject(Error("Chrome disconnected")); };
    const send = (method,params={}) => new Promise((resolve,reject) => {
      const id = ++seq;
      pending.set(id,{resolve,reject});
      socket.send(JSON.stringify({id,method,params}));
    });
    for (const domain of ["Runtime","Network","Page","DOM"]) await send(domain+".enable");
    await send("Network.setBlockedURLs",{urls:["*://*.youtube.com/*","*://*.ytimg.com/*","*://*.googleapis.com/*",
      ...(process.env.CLIPR_TEST_BLOCK_URLS || "").split(",").filter(Boolean)]});

    async function evaluate(expression) {
      const result = await send("Runtime.evaluate",{expression,returnByValue:true,awaitPromise:true});
      if (result.exceptionDetails) throw Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
      return result.result.value;
    }
    /** Poll until the expression is truthy and return its value. This is the readiness check to use instead of sleeping. */
    async function waitFor(expression, seconds = 15, label = expression, diagnose = null) {
      let last;
      for (let i=0; i<seconds*10; i++) {
        try { const value = await evaluate(expression); if (value) return value; last = undefined; }
        catch (error) { last = error; }
        await delay(100);
      }
      // TST-009: a failed wait reports the state it was waiting on, so an intermittent failure can be told apart.
      let state = "";
      if (diagnose) {
        try { state = " state="+JSON.stringify(await evaluate(diagnose)); } catch (error) { state = " state unavailable: "+error.message.split("\n")[0]; }
      }
      throw Error(`Timed out waiting for: ${label}${last ? " ("+last.message.split("\n")[0]+")" : ""}${state}`);
    }
    const q = JSON.stringify;
    const find = (text, selector = "button") =>
      `[...document.querySelectorAll(${q(selector)})].find(e => e.textContent.trim()===${q(text)})`;
    async function click(text, selector = "button") {
      await waitFor(`(() => { const e = ${find(text,selector)}; return Boolean(e) && !e.disabled; })()`,15,`button "${text}"`);
      await evaluate(`${find(text,selector)}.click()`);
    }
    async function clickSelector(selector) {
      await waitFor(`Boolean(document.querySelector(${q(selector)}))`,15,selector);
      await evaluate(`document.querySelector(${q(selector)}).click()`);
    }
    /** Set a field through React's value setter, as one input event. */
    async function setValue(selector, value) {
      await waitFor(`Boolean(document.querySelector(${q(selector)}))`,15,selector);
      await evaluate(`(() => { const el = document.querySelector(${q(selector)});
        const proto = el.tagName==="TEXTAREA" ? HTMLTextAreaElement.prototype : el.tagName==="SELECT" ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
        Object.getOwnPropertyDescriptor(proto,"value").set.call(el,${q(String(value))});
        el.dispatchEvent(new Event(el.tagName==="SELECT" ? "change" : "input",{bubbles:true})); })()`);
    }
    /** Selector for the control inside the visible label whose text starts with `label`. */
    const labelled = label => evaluate(`(() => { const all = [...document.querySelectorAll("label")].filter(e => e.offsetParent!==null);
      const hit = all.find(e => e.textContent.trim().startsWith(${q(label)})); if (!hit) return null;
      const control = hit.querySelector("input,select,textarea"); if (!control) return null;
      control.dataset.testTarget = ${q(label)}; return '[data-test-target=' + JSON.stringify(${q(label)}) + ']'; })()`);
    async function focus(selector) { await evaluate(`document.querySelector(${q(selector)}).focus()`); }
    const blur = () => evaluate("document.activeElement && document.activeElement.blur()");
    /** Real keystrokes. `text` makes a printable key insert a character into the focused field. */
    async function key(name, {code = name, vk = 0, modifiers = 0, text} = {}) {
      await send("Input.dispatchKeyEvent",{type:text ? "keyDown" : "rawKeyDown",key:name,code,windowsVirtualKeyCode:vk,modifiers,...(text ? {text} : {})});
      await send("Input.dispatchKeyEvent",{type:"keyUp",key:name,code,windowsVirtualKeyCode:vk,modifiers});
    }
    async function typeText(text) { for (const char of text) await send("Input.insertText",{text:char}); }
    const rect = selector => evaluate(`(() => { const r = document.querySelector(${q(selector)}).getBoundingClientRect();
      return {x:r.left,y:r.top,w:r.width,h:r.height,cx:r.left+r.width/2,cy:r.top+r.height/2}; })()`);
    /** Real mouse drag between two points, as one pointer gesture. */
    async function drag(from, to, steps = 12) {
      await send("Input.dispatchMouseEvent",{type:"mouseMoved",x:from.x,y:from.y});
      await send("Input.dispatchMouseEvent",{type:"mousePressed",x:from.x,y:from.y,button:"left",clickCount:1});
      for (let i=1; i<=steps; i++) {
        await send("Input.dispatchMouseEvent",{type:"mouseMoved",x:from.x+(to.x-from.x)*i/steps,y:from.y+(to.y-from.y)*i/steps,button:"left",buttons:1});
        await delay(16);
      }
      await send("Input.dispatchMouseEvent",{type:"mouseReleased",x:to.x,y:to.y,button:"left",clickCount:1});
    }
    async function mouseClick(x, y) {
      await send("Input.dispatchMouseEvent",{type:"mouseMoved",x,y});
      await send("Input.dispatchMouseEvent",{type:"mousePressed",x,y,button:"left",clickCount:1});
      await send("Input.dispatchMouseEvent",{type:"mouseReleased",x,y,button:"left",clickCount:1});
    }
    async function shot(file) {
      const {data} = await send("Page.captureScreenshot",{format:"jpeg",quality:70});
      writeFileSync(join(shots,file),Buffer.from(data,"base64"));
    }
    async function viewport(w, h) {
      await send("Emulation.setDeviceMetricsOverride",{width:w,height:h,deviceScaleFactor:1,mobile:false});
    }
    async function open(path = "/") {
      await send("Page.navigate",{url:WEB+path});
      await waitFor("document.readyState==='complete' && Boolean(document.querySelector('.projectCard,.empty,.sidebar'))",60,"Studio page");
    }
    /** Open a project by title from the dashboard and wait for its clip list. */
    async function openProject(title) {
      await open("/");
      await waitFor(`Boolean([...document.querySelectorAll('.projectCard')].find(c => c.title.includes(${q(title)}) || c.textContent.includes(${q(title)})))`,30,"project card "+title);
      await evaluate(`[...document.querySelectorAll('.projectCard')].find(c => c.title.includes(${q(title)}) || c.textContent.includes(${q(title)})).click()`);
      await waitFor("Boolean(document.querySelector('.candidate'))",30,"clip list");
    }
    /** Open the editor for the nth clip of the open project and wait until its preview can seek. */
    async function openEditor(index = 0) {
      await evaluate(`[...document.querySelectorAll('.candidate')][${index}].querySelector('button:not(.candidateMedia)') && [...[...document.querySelectorAll('.candidate')][${index}].querySelectorAll('button')].find(b => b.textContent.trim()==='Edit').click()`);
      await waitFor("Boolean(document.querySelector('.editorPanels'))",20,"editor");
      await waitFor("(() => { const v = document.querySelector('.editMonitor video'); return Boolean(v) && v.readyState>=1 && !v.seeking; })()",30,"preview metadata");
    }
    const assert = (condition, message) => { if (!condition) throw Error(message); };
    const near = (actual, expected, tolerance, label) => {
      if (!(Math.abs(actual-expected)<=tolerance)) throw Error(`${label}: expected ${expected} ±${tolerance}, got ${actual}`);
    };
    const equal = (actual, expected, label) => {
      if (JSON.stringify(actual)!==JSON.stringify(expected)) throw Error(`${label}: expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`);
    };
    let count = 0;
    async function test(title, run) {
      const mark = logs.length;
      try {
        await run();
        const noise = logs.slice(mark);
        if (noise.length) throw Error("Browser errors during test: "+[...new Set(noise)].join(" | "));
        passes.push(title);
        console.log(`  ok    ${name} > ${title}`);
      } catch (error) {
        const file = `fail-${String(++count).padStart(2,"0")}.jpg`;
        try { await shot(file); } catch {}
        let where = "";
        try { where = await evaluate("location.pathname+location.search+' | '+document.body.innerText.replace(/\\s+/g,' ').slice(0,400)"); } catch {}
        failures.push(title);
        console.log(`  FAIL  ${name} > ${title}\n        ${String(error.message).split("\n").join("\n        ")}\n        screenshot: ${join(shots,file)}\n        page: ${where}`);
      }
    }
    await viewport(width,height);
    await body({send,evaluate,waitFor,click,clickSelector,setValue,labelled,focus,blur,key,typeText,rect,drag,mouseClick,
      shot,viewport,open,openProject,openEditor,test,assert,near,equal,find,logs});
    console.log(`${name}: ${passes.length} passed, ${failures.length} failed`);
    code = failures.length || !passes.length ? 1 : 0;
    void send("Browser.close").catch(() => {});
    await delay(300);
  } catch (error) {
    console.log(`  FAIL  ${name} (suite aborted)\n        ${error.stack || error}`);
    code = 1;
  } finally {
    socket?.close();
    browser.kill();
    if (process.platform==="win32") { try { execFileSync("taskkill",["/PID",String(browser.pid),"/T","/F"],{stdio:"ignore"}); } catch {} }
  }
  process.exit(code);
}
