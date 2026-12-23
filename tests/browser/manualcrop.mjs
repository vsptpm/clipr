// UIX-062, suite `manualcrop`: does the quick preview follow the Manual crop position slider?
// Part A reads the preview <video>'s computed object-position / object-fit in the highlight editor and in the story
// editor on the generated 16:9 fixture. Part B uses a second generated source whose luma is a left-to-right ramp
// (40+180*x/width), so the horizontal position of what is shown can be measured: in a screenshot of the highlight
// preview and in the exported MP4. Run with `python tests/run_browser_regression.py manualcrop`, or against a sandbox
// started with `--serve`, with the "Suite environment" variables it prints. No provider request; generated footage only.
import {execFileSync} from "node:child_process";
import {readdirSync, readFileSync, writeFileSync} from "node:fs";
import {join} from "node:path";
import {suite, seedProject, api, API, ARTIFACTS, delay} from "./driver.mjs";

const SANDBOX = process.env.CLIPR_TEST_SANDBOX;
const q = JSON.stringify;
const VALUES = [.5,.1,.9];
const WINDOW = (9/16)/(16/9);                     // share of a 16:9 picture that a 9:16 crop shows: 0.3164
/** What editor-tools.tsx cropPosition() returns for a centre, as a percentage. */
const expectedPercent = centre => 100*Math.max(0,Math.min(1,(centre-WINDOW/2)/(1-WINDOW)));
/** Source x (0..1) at the middle of the picture the export shows: crop x = clip(iw*centre-ow/2,0,iw-ow). */
const exportedMiddle = centre => Math.max(0,Math.min(1-WINDOW,centre-WINDOW/2))+WINDOW/2;
/** Source x (0..1) at the middle of a cover-fitted preview with this object-position percentage. */
const previewMiddle = percent => percent/100*(1-WINDOW)+WINDOW/2;
const grey = (input, filters) => {
  const raw = execFileSync("ffmpeg",["-nostdin","-v","error",...input,"-frames:v","1","-vf",filters+",format=gray","-f","rawvideo","-"],{maxBuffer:1<<24});
  return raw.reduce((sum,value) => sum+value,0)/raw.length;
};
/** Ramp position (0..1) from a full-range grey value: video luma = grey*219/255+16 = 40+180*x. */
const rampX = value => (value*219/255+16-40)/180;

await suite("manualcrop", async t => {
  const stamp = Date.now();
  const observed = {highlight:[],story:[],ramp:[]};
  const card = name => `[...document.querySelectorAll('.candidate')].find(c => c.querySelector('h3')?.textContent===${q(name)})`;
  async function openEditorFor(name) {
    const button = `[...(${card(name)}?.querySelectorAll('button') ?? [])].find(b => b.textContent.trim()==='Edit')`;
    await t.waitFor(`(() => { const b = ${button}; return Boolean(b) && !b.disabled; })()`,30,"Edit on "+name);
    await t.evaluate(`${button}.click()`);
    await t.waitFor("Boolean(document.querySelector('.editorPanels'))",20,"editor");
    await t.waitFor("(() => { const v = document.querySelector('.editMonitor video'); return Boolean(v) && v.readyState>=2 && !v.seeking; })()",30,"preview frame");
    await t.click("Layout",".inspector [role=tab]");
  }
  const preview = () => t.evaluate(`(() => { const m = document.querySelector('.editMonitor .sourceMonitor'), v = m.querySelector('video');
    const s = getComputedStyle(v), a = v.getBoundingClientRect(), b = m.getBoundingClientRect(), r = n => Math.round(n*10)/10;
    return {monitorClass:m.className,objectFit:s.objectFit,objectPosition:s.objectPosition,inlineStyle:v.getAttribute('style'),
      video:[r(a.left),r(a.top),r(a.width),r(a.height)],monitor:[r(b.left),r(b.top),r(b.width),r(b.height)],
      intrinsic:[v.videoWidth,v.videoHeight],badge:document.querySelector('[data-playhead-layout]')?.innerText ?? null}; })()`);
  async function slide(selector, value) {
    await t.setValue(selector,value);
    await t.waitFor(`Number(document.querySelector(${q(selector)}).value)===${value}`,5,"slider at "+value);
    await delay(250);
  }
  async function save(project, id) {
    const revision = (await api.get("projects/"+project)).clips.find(clip => clip.id===id).revision;
    await t.click("Save changes",".editorBar button");
    await t.waitFor("!document.querySelector('.editorPanels')",20,"editor to close after saving");
    for (let i=0; i<60; i++) {
      const clip = (await api.get("projects/"+project)).clips.find(entry => entry.id===id);
      if (clip.revision>revision) return clip;
      await delay(250);
    }
    throw Error("The edit was not saved");
  }
  /** Mean ramp position in the middle tenth of the preview, read from a screenshot of the page. */
  async function shownMiddle(file) {
    const r = await t.rect(".editMonitor .sourceMonitor video");
    // The upper part of the picture: the play button covers the middle.
    const clip = {x:r.x+r.w*.45,y:r.y+r.h*.1,width:r.w*.1,height:r.h*.15,scale:1};
    const {data} = await t.send("Page.captureScreenshot",{format:"png",clip});
    const target = join(ARTIFACTS,"manualcrop",file);
    writeFileSync(target,Buffer.from(data,"base64"));
    return rampX(grey(["-i",target],"null"));
  }

  // ------------------------------------------------------------------ Part A: generated 16:9 fixture
  const title = "Manual crop "+stamp;
  const names = {highlight:"Crop highlight "+stamp,story:"Crop story "+stamp};
  const seeded = await seedProject(title,{
    clips:[{title:names.highlight,startSeconds:10,endSeconds:20}],
    stories:[{title:names.story,segments:[{startSeconds:30,endSeconds:36,framing:{mode:"center"}}]}]});
  const idOf = name => seeded.clips.find(clip => clip.timeline.title===name).id;

  await t.test("A1 highlight editor: read the preview at each Manual crop position, then save", async () => {
    await t.openProject(title);
    await openEditorFor(names.highlight);
    const layout = await t.labelled("Layout");
    t.equal(await t.evaluate(`document.querySelector(${q(layout)}).value`),"center","the clip is on Manual crop");
    const slider = await t.labelled("Horizontal crop centre");
    t.assert(slider,"no Manual crop slider in the highlight editor");
    for (const value of VALUES) {
      await slide(slider,value);
      observed.highlight.push({slider:value,expectedObjectPosition:expectedPercent(value).toFixed(2)+"% 50%",...await preview()});
      await t.shot(`highlight-${value}.jpg`);
    }
    const saved = await save(seeded.id,idOf(names.highlight));
    observed.highlightSaved = saved.timeline.framing;
    t.equal(saved.timeline.framing,{mode:"center",centre:.9},"saved framing");
  });

  await t.test("A2 story editor: read the preview at each Manual crop position, then save", async () => {
    await openEditorFor(names.story);
    const slider = "[data-crop-centre]";
    await t.waitFor(`Boolean(document.querySelector(${q(slider)}))`,10,"story Manual crop slider");
    for (const value of VALUES) {
      await slide(slider,value);
      observed.story.push({slider:value,expectedObjectPosition:expectedPercent(value).toFixed(2)+"% 50%",...await preview()});
      await t.shot(`story-${value}.jpg`);
    }
    const saved = await save(seeded.id,idOf(names.story));
    observed.storySaved = saved.timeline.segments.map(segment => segment.framing);
    t.equal(observed.storySaved,[{mode:"center",centre:.9}],"saved framing");
  });

  // ------------------------------------------------------------------ Part B: ramp source, preview against export
  await t.test("B highlight on a left-to-right ramp: what the preview shows against what the export shows", async () => {
    const ramp = join(SANDBOX,"manualcrop-ramp.mp4");
    execFileSync("ffmpeg",["-nostdin","-v","error","-y",
      "-f","lavfi","-i","nullsrc=s=320x180:r=30:d=20,geq=lum='40+180*X/W':cb=128:cr=128,format=yuv420p",
      "-f","lavfi","-i","sine=frequency=440:sample_rate=48000:duration=20",
      "-c:v","libx264","-preset","veryfast","-crf","12","-g","15","-c:a","aac","-b:a","160k","-movflags","+faststart",ramp]);
    const video = "iZtwPJCZzws", rampTitle = "Manual crop ramp "+stamp, clipName = "Ramp highlight "+stamp;
    const project = await api.post("projects",{url:"https://youtu.be/"+video,duration:20,title:rampTitle,config:{audio:"original"}});
    const form = new FormData();
    form.set("kind","source"); form.set("rights","true");
    form.set("file",new Blob([readFileSync(ramp)],{type:"video/mp4"}),"source.mp4");
    const upload = await fetch(`${API}/api/projects/${project.id}/assets`,{method:"POST",body:form});
    t.assert(upload.ok,"ramp upload -> "+upload.status);
    await api.post(`projects/${project.id}/candidates`,{videoId:video,clips:[{title:clipName,startSeconds:4,endSeconds:8,framing:{mode:"center"}}],stories:[]});
    const id = (await api.get("projects/"+project.id)).clips[0].id;
    for (const value of [.1,.9]) {
      // Reopened each time: the approval below goes through the API, so the open page would hold a stale revision.
      await t.openProject(rampTitle);
      await openEditorFor(clipName);
      const slider = await t.labelled("Horizontal crop centre");
      await slide(slider,value);
      const state = await preview();
      const previewShows = await shownMiddle(`ramp-preview-${value}.png`);
      await t.shot(`ramp-${value}.jpg`);
      const saved = await save(project.id,id);
      t.equal(saved.timeline.framing,{mode:"center",centre:value},"saved framing");
      const patched = await fetch(`${API}/api/clips/${id}`,{method:"PATCH",headers:{"content-type":"application/json"},
        body:JSON.stringify({decision:"approved",revision:saved.revision,timeline:saved.timeline})});
      t.assert(patched.ok,"approve -> "+patched.status+" "+(await patched.text()).slice(0,200));
      const before = (await api.get("projects/"+project.id)).clips[0];
      await api.post(`clips/${id}/render`,{consent:true});
      let clip;
      for (let i=0; i<600 && !(clip?.hasMedia && clip.mediaVersion!==before.mediaVersion); i++) {
        await delay(500);
        const detail = await api.get("projects/"+project.id);
        const failed = detail.jobs.find(job => job.kind==="render" && ["failed","cancelled"].includes(job.state));
        if (failed) throw Error(`Render ${failed.state}: ${failed.detail}`);
        clip = detail.clips[0];
      }
      t.assert(clip?.hasMedia,"export did not finish");
      const job = join(SANDBOX,"studio","jobs",clip.mediaVersion);
      const file = join(job,readdirSync(job).find(name => name.startsWith("run-")),"clip-01.mp4");
      const exportShows = rampX(grey(["-ss","2","-i",file],"crop=iw/10:ih/5:iw*9/20:ih*2/5"));
      observed.ramp.push({slider:value,savedFraming:clip.timeline.framing,objectFit:state.objectFit,objectPosition:state.objectPosition,
        sourceXAtMiddle:{previewMeasured:+previewShows.toFixed(3),previewFromObjectPosition:+previewMiddle(parseFloat(state.objectPosition)).toFixed(3),
          exportMeasured:+exportShows.toFixed(3),exportExpected:+exportedMiddle(value).toFixed(3)},exportFile:file});
    }
  });

  console.log("MANUALCROP OBSERVED "+JSON.stringify(observed,null,1));

  await t.test("VERDICT story preview moves with the slider", async () => {
    for (const row of observed.story) t.near(parseFloat(row.objectPosition),expectedPercent(row.slider),.5,`story object-position at ${row.slider}`);
  });
  await t.test("VERDICT highlight preview moves with the slider (fails while the suspected defect exists)", async () => {
    t.assert(observed.highlight.length===VALUES.length,"no highlight readings");
    for (const row of observed.highlight) t.near(parseFloat(row.objectPosition),expectedPercent(row.slider),.5,`highlight object-position at ${row.slider}`);
  });
  await t.test("VERDICT highlight preview shows the picture the export shows (fails while the suspected defect exists)", async () => {
    t.assert(observed.ramp.length===2,"no ramp readings");
    for (const row of observed.ramp) t.near(row.sourceXAtMiddle.previewMeasured,row.sourceXAtMiddle.exportMeasured,.05,`source x at the middle, slider ${row.slider}`);
  });
});
