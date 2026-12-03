import {spawn} from "node:child_process";
import {resolve} from "node:path";
const profile = resolve(process.argv[2]);
const port = Number(process.env.CLIPR_TEST_BROWSER_PORT || 9372);
const browser = spawn(process.env.CLIPR_TEST_CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe",[
  "--headless","--disable-gpu","--disable-background-networking","--no-proxy-server","--no-first-run",
  ...(process.env.CLIPR_TEST_BROWSER_NO_SANDBOX==="1" ? ["--no-sandbox"] : []),
  "--remote-debugging-port="+port,"--user-data-dir="+profile,"about:blank",
],{windowsHide:true,stdio:["ignore","ignore","inherit"]});
const delay = ms => new Promise(resolve => setTimeout(resolve,ms));
let socket;
try {
  let page;
  for (let i=0; i<35 && !page; i++) {
    try {
      page = (await (await fetch("http://127.0.0.1:"+port+"/json/list")).json()).find(row=>row.type==="page");
    } catch {}
    if (!page) await delay(250);
  }
  if (!page) throw Error("Chrome debugging endpoint unavailable");
  socket = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve,reject) => { socket.onopen=resolve; socket.onerror=reject; });
  let seq = 0;
  socket.onclose = () => { for (const handler of pending.values()) handler.reject(Error("Chrome disconnected")); };
  const pending = new Map();
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    if (pending.has(message.id)) {
      const handler = pending.get(message.id);
      pending.delete(message.id);
      if (message.error) handler.reject(Error(message.error.message)); else handler.resolve(message.result);
    }
  };
  const send = (method,params={}) => new Promise((resolve,reject) => {
    const id=++seq;
    pending.set(id,{resolve,reject});
    socket.send(JSON.stringify({id,method,params}));
  });
  async function evaluate(expression) {
    const result=await send("Runtime.evaluate",{expression,returnByValue:true});
    if (result.exceptionDetails) throw Error(JSON.stringify(result.exceptionDetails));
    return result.result.value;
  }
  async function waitFor(expression) {
    for (let i=0;i<45;i++) {
      try { if (await evaluate(expression)) return; } catch (error) { console.error(String(error)); }
      await delay(250);
    }
    console.error(await evaluate("location.href + ' | ' + document.body?.innerText.slice(0,1500)")); throw Error("Missing element: "+expression);
  }


  await send("Network.enable");
  await send("Network.setBlockedURLs",{urls:["*://*.youtube.com/*","*://*.ytimg.com/*",...(process.env.CLIPR_TEST_BLOCK_URLS || "").split(",").filter(Boolean)]});
  await send("Page.navigate",{url:"http://127.0.0.1:3011"});
  await waitFor("Boolean(document.querySelector('.projectCard'))");
  await evaluate("document.querySelector('.projectCard').click()");
  const click = async (text, selector="button") => evaluate(`[...document.querySelectorAll(${JSON.stringify(selector)})].find(b=>b.textContent.trim()===${JSON.stringify(text)}).click()`);
  const input = async (label,value) => evaluate(`(() => {const el=[...document.querySelectorAll('.storyEditor label')].find(e=>e.textContent===${JSON.stringify(label)}).querySelector('input'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,${JSON.stringify(value)}); el.dispatchEvent(new Event('input',{bubbles:true}));})()`);
  await waitFor("Boolean(document.querySelector('.candidate'))");
  const liveCuts = JSON.parse(process.argv[3] || "[]");
  if (liveCuts.length) {
    await click("Edit",".candidate button");
    await waitFor(`document.querySelectorAll('.storySegments li').length===${liveCuts.length}`);
    await evaluate("document.querySelector('.storyEditor .storyPlayback video').muted=true");
    await click("Play source sequence",".storyEditor button");
    await waitFor("document.querySelector('.storyEditor [aria-live=polite]').textContent.includes('Playing segment 2')");
    await click("Back to clips");
    await click("Approve",".candidate button");
    await waitFor("document.querySelector('.candidate')?.textContent.includes('approved')");
    const exportAndPlay = async () => {
      await click("Export MP4",".preview button");
      await waitFor("Boolean(document.querySelector('.preview video.vertical'))");
      await evaluate("(()=>{const v=document.querySelector('.preview video.vertical'); v.muted=true; void v.play()})()");
      await waitFor("document.querySelector('.preview video.vertical')?.currentTime>.35");
      const output = await evaluate("(()=>{const v=document.querySelector('.preview video.vertical'); return [v.videoWidth,v.videoHeight,v.duration]})()");
      if (output[0]!==1080 || output[1]!==1920 || !(output[2]>0)) throw Error("Unexpected export: "+output);
      return output;
    };
    const first = await exportAndPlay();
    await click("Edit",".candidate button");
    await waitFor("Boolean(document.querySelector('.storyEditor'))");
    await click("Move later",".storyEditor button");
    const expectedStart = liveCuts[1].startSeconds.toFixed(2)+" s";
    await waitFor(`document.querySelector('.storySegments li').textContent.includes(${JSON.stringify(expectedStart)})`);
    await waitFor("Boolean([...document.querySelectorAll('.storyEditor button')].find(b=>b.textContent==='Save changes' && !b.disabled))");
    await click("Save changes",".storyEditor button");
    await waitFor("Boolean(document.querySelector('.candidate')) && !document.querySelector('.preview video.vertical')");
    const edited = await exportAndPlay();
    if (Math.abs(first[2]-edited[2])>.034) throw Error("Reordered output duration changed");
    console.log("Imported live Gemini story played across cuts and exported twice through Studio",first,edited);
  } else {
  await click("Edit");
  await click("Convert to story");
  await waitFor("Boolean(document.querySelector('.storyEditor'))");
  await click("Add cue",".storyEditor button");
  await evaluate("(()=>{ const el=document.querySelector('.storyEditor .cue input'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,'Verified caption'); el.dispatchEvent(new Event('input',{bubbles:true})); })()");
  await click("Add segment", ".storyEditor button");
  await input("Source end (s)","4.25");
  await input("Source start (s)","3.25");
  await input("Playback speed","2");
  await waitFor("document.querySelector('.storyDuration')?.textContent.includes('1.50')");
  await evaluate("document.querySelector('.storyPlayback video').muted=true");
  await click("Play source sequence",".storyEditor button");
  await waitFor("document.querySelector('.sourceCaption')?.textContent==='Verified caption'");
  await waitFor("document.querySelector('.storyEditor [aria-live=polite]').textContent.includes('Playing segment 2')");
  await evaluate("if(document.querySelector('.storyPlayback video').playbackRate!==2) throw Error('Speed not applied')");
  await click("Move earlier",".storyEditor button");
  await waitFor("document.querySelector('.storySegments li').textContent.includes('3.25 s')");
  await waitFor("Boolean(document.querySelector('.storyEditor .storyPlayback video'))");
  await evaluate("document.querySelector('.storyPlayback video').muted=true");
  await click("Play source sequence",".storyEditor button");
  await waitFor("document.querySelector('.storyPlayback video').currentTime>=3.25");
  await waitFor("document.querySelector('.sourceCaption')?.textContent==='Verified caption'");
  await click("Save changes",".storyEditor button");
  await waitFor("document.querySelector('.candidate')?.textContent.includes('2 segments')");
  await click("Approve",".candidate button");
  await waitFor("document.querySelector('.candidate')?.textContent.includes('approved')");
  await click("Export MP4",".preview button");
  await waitFor("Boolean(document.querySelector('.preview video.vertical'))");
  await evaluate("const v=document.querySelector('.preview video.vertical'); v.muted=true; void v.play()");
  await waitFor("document.querySelector('.preview video.vertical').currentTime > 0.35");
  const dimensions = await evaluate("(()=>{const v=document.querySelector('.preview video.vertical'); return [v.videoWidth,v.videoHeight,v.duration]})()");
  if (dimensions[0]!==1080 || dimensions[1]!==1920 || Math.abs(dimensions[2]-1.5)>.034) throw Error(JSON.stringify(dimensions));
  await evaluate("document.querySelector('.preview video.vertical').pause()");
  for (const [at, expectsRed] of [[.25,false],[.9,true]]) {
    await evaluate(`document.querySelector('.preview video.vertical').currentTime=${at}`);
    await waitFor(`(()=>{const v=document.querySelector('.preview video.vertical'); return !v.seeking && Math.abs(v.currentTime-${at})<.01})()`);
    const topPixel = await evaluate("(()=>{const v=document.querySelector('.preview video.vertical'); const canvas=document.createElement('canvas'); canvas.width=108; canvas.height=192; const ctx=canvas.getContext('2d'); ctx.drawImage(v,0,0,108,192); return [...ctx.getImageData(54,10,1,1).data];})()");
    if (expectsRed ? topPixel[0]<180 : Math.max(...topPixel.slice(0,3))>25) throw Error("Unexpected layout pixels: "+topPixel);
  }
  console.log("Browser passed dashboard, conversion, caption timing, cross-cut playback, speed, reorder, both layouts and MP4 playback",dimensions);
  }
  void send("Browser.close").catch(()=>{});
} finally { socket?.close(); browser.kill(); }
