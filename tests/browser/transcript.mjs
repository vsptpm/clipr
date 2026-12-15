// Transcript highlights from Studio: the opt-in job is started from the project menu, runs through the worker's
// transcript and highlight stages, and its recommendations arrive as ordinary candidates that can be edited and
// exported. Saved answers stand in for the model (CLIPR_STUDIO_HIGHLIGHT_ANSWERS), so no provider is contacted
// and nothing here says which moments are good.
import {suite, seedProject, api, waitForExport, ffprobe, API, delay} from "./driver.mjs";
import {join} from "node:path";
import {readFileSync, rmdirSync, unlinkSync, writeFileSync} from "node:fs";
import {execFile, execFileSync} from "node:child_process";
import {promisify} from "node:util";

const SANDBOX = process.env.CLIPR_TEST_SANDBOX;
const stamp = t => `00:00:${String(Math.floor(t)).padStart(2,"0")},${String(Math.round(t%1*1000)).padStart(3,"0")}`;
// Twelve sentences of 4.5 s each. Rows r00000 to r00011.
const SRT = Array.from({length:12},(_,n) => `${n+1}\n${stamp(n*5)} --> ${stamp(n*5+4.5)}\nSentence number ${n} ends here.\n`).join("\n");

async function waitForJob(project, kind, states, seconds = 90) {
  for (let i=0; i<seconds*4; i++) {
    const job = (await api.get("projects/"+project)).jobs.find(item => item.kind===kind);
    if (job && states.includes(job.state)) return job;
    await delay(250);
  }
  throw Error("Job did not reach "+states.join("/"));
}

await suite("transcript", async t => {
  const title = "Transcript route "+Date.now();
  const project = await seedProject(title,{clips:[{title:"Seeded clip",startSeconds:56,endSeconds:59}]});
  const route = "projects/"+project.id;
  // Sprint 26 (UIX-044): the analysis routes moved from the project menu into the Find clips panel.
  const openMenu = () => t.evaluate(`(() => { const d = document.querySelector('[data-find-clips]'); if (!d.open) d.querySelector('summary').click(); return true; })()`);

  await t.test("the action is offered once a source is attached, and asks before sending text", async () => {
    await t.openProject(title);
    await openMenu();
    await t.click("Highlights from transcript");
    await t.waitFor("Boolean(document.querySelector('dialog[open]'))",10,"confirmation");
    const text = await t.evaluate("document.querySelector('dialog[open]').innerText");
    t.assert(/No video or audio is sent/.test(text),"The confirmation names what is sent: "+text);
    t.assert(await t.evaluate("document.querySelector('dialog[open] button.primary').disabled"),"External processing needs explicit confirmation");
    await t.click("Cancel");
    t.assert(!(await api.get(route)).jobs.some(job => job.kind==="transcript-highlights"),"Cancelling the dialog queued a job");
  });

  await t.test("the job runs through transcript and highlight stages and reports them", async () => {
    const form = new FormData();
    form.set("kind","subtitles"); form.set("rights","true");
    form.set("file",new Blob([SRT],{type:"text/plain"}),"talk.srt");
    const upload = await fetch(`${API}/api/${route}/assets`,{method:"POST",body:form});
    t.assert(upload.ok,"Subtitle upload failed");
    await t.openProject(title);
    await openMenu();
    await t.click("Highlights from transcript");
    await t.evaluate("document.querySelector('dialog[open] input[type=checkbox]').click()");
    await t.click("Find highlights");
    const job = await waitForJob(project.id,"transcript-highlights",["completed","failed","cancelled"]);
    t.equal(job.state,"completed","job state ("+job.detail+")");
    t.assert(/2 of 5 recommended/.test(job.detail),"Completion detail: "+job.detail);
    const events = await (await fetch(`${API}/api/jobs/${job.id}/events`)).text();
    for (const stage of ["building-transcript","finding-highlights","completed"])
      t.assert(events.includes(stage),"Missing stage event "+stage);
    await t.waitFor(`document.body.innerText.includes("Highlights from transcript") && document.body.innerText.includes("2 of 5 recommended")`,20,"job shown in Processing");
  });

  let grounded;
  await t.test("recommendations are editable candidates with times taken from transcript rows", async () => {
    const detail = await api.get(route);
    grounded = detail.clips.filter(clip => clip.candidate.transcriptGrounding);
    t.equal(grounded.map(clip => clip.candidate.title),["Rows one to four","Rows seven to ten"],"candidate titles");
    const first = grounded[0];
    t.equal(first.candidate.transcriptGrounding.startRow,"r00001","start row");
    t.near(first.timeline.startSeconds,5,0.16,"start comes from row r00001");
    t.near(first.timeline.endSeconds,24.5,0.26,"end comes from row r00004");
    t.equal(detail.clips.length,3,"the seeded clip is kept");
    await t.openProject(title);
    await t.waitFor(`document.body.innerText.includes("Rows one to four")`,20,"candidate listed");
    await t.openEditor(1);
    await t.waitFor("Boolean(document.querySelector('.editMonitor video'))",20,"editor preview");
  });

  await t.test("a recommendation can be trimmed, approved and exported", async () => {
    const first = grounded[0];
    const edit = {...first.timeline,endSeconds:first.timeline.endSeconds-2};
    const saved = await fetch(`${API}/api/clips/${first.id}`,{method:"PATCH",headers:{"content-type":"application/json"},
      body:JSON.stringify({decision:"approved",revision:first.revision,timeline:edit})});
    t.assert(saved.ok,"Saving the edit failed: "+saved.status);
    await api.post(`clips/${first.id}/render`,{consent:true});
    const detail = await waitForExport(project.id,first.id);
    const version = detail.clips.find(clip => clip.id===first.id).mediaVersion;
    const {readdirSync} = await import("node:fs");
    const folder = join(SANDBOX,"studio","jobs",version);
    const run = readdirSync(folder).find(name => name.startsWith("run-"));
    const info = ffprobe(join(folder,run,"clip-01.mp4"));
    t.near(Number(info.format.duration),edit.endSeconds-edit.startSeconds,0.2,"exported length");
  });

  await t.test("a second run reuses the stored transcript and answers and adds no duplicate", async () => {
    await api.post(route+"/transcript-highlights",{consent:true});
    let job;
    for (let i=0; i<240; i++) {
      const jobs = (await api.get(route)).jobs.filter(item => item.kind==="transcript-highlights");
      if (jobs.length===2 && ["completed","failed"].includes(jobs[0].state)) { job = jobs[0]; break; }
      await delay(250);
    }
    t.assert(job,"Second job did not finish");
    t.equal(job.state,"completed","second job ("+job.detail+")");
    t.assert(/1 reused/.test(job.detail),"Reuse reported: "+job.detail);
    t.equal((await api.get(route)).clips.length,3,"no duplicate candidates");
  });

  await t.test("the usual analysis action is still offered beside the new one", async () => {
    await t.openProject(title);
    t.assert(await t.evaluate(`[...document.querySelectorAll('[data-find-clips] button')].some(b => /Analyse/.test(b.textContent))`),"Analyse button missing");
    // Both Gemini routes say what leaves the Mac; the offline modes say they stay on it (UIX-044).
    const badges = await t.evaluate(`[...document.querySelectorAll('[data-find-clips] .modeCard')].map(c => [c.dataset.mode,[...c.querySelectorAll('[data-where]')].map(b => b.dataset.where+':'+b.textContent.trim())])`);
    t.equal(badges,[["fast",["local:On this computer"]],["smart",["local:On this computer"]],
      ["gemini",["video:Sends video to Google Gemini","transcript:Sends transcript text to Google Gemini"]],["local-ai",["local:On this computer"]]],"where each mode runs");
  });

  await t.test("processing retries only the failed window and retains finished long-source stages", async () => {
    const longTitle = "Long transcript recovery "+Date.now();
    const long = await api.post("projects",{url:"https://youtu.be/OHOpb2fS-cM",duration:3600,title:longTitle,config:{count:3}});
    const target = "projects/"+long.id;
    const times = seconds => new Date(seconds*1000).toISOString().slice(11,23).replace(".",",");
    const text = Array.from({length:700},(_,n)=>`${n+1}\n${times(n*5)} --> ${times(n*5+4)}\nSentence number ${n} of the talk ends here.\n\n`).join("");
    const form = new FormData();
    form.set("kind","subtitles"); form.set("rights","true");
    form.set("file",new Blob([text],{type:"text/plain"}),"long.srt");
    t.assert((await fetch(`${API}/api/${target}/assets`,{method:"POST",body:form})).ok,"upload long transcript fixture");
    const savedPath = join(SANDBOX,"highlight-answers.json");
    const original = readFileSync(savedPath);
    const highlight = (row,title,score) => ({highlights:[{startRow:"r"+String(row).padStart(5,"0"),
      endRow:"r"+String(row+4).padStart(5,"0"),title,topic:title,reason:"Saved answer",score}]});
    const good = {"0":highlight(10,"Opening idea",80),"1":highlight(400,"Middle idea",90),"2":highlight(690,"Closing idea",70)};
    const jobStates = ["completed","failed","cancelled"];
    const read = key => JSON.parse(readFileSync(join(SANDBOX,"studio","jobs",key,"highlights.json"),"utf8"));
    try {
      writeFileSync(savedPath,JSON.stringify({...good,"1":{error:"Provider request failed (503)"}}));
      const started = await api.post(target+"/transcript-highlights",{consent:true});
      const first = await waitForJob(long.id,"transcript-highlights",jobStates);
      t.equal(first.id,started.job,"first processing job");
      t.equal(first.state,"completed","partial completion");
      t.equal(read(first.id).windows.map(item=>item.state),["read","failed","read"],"two completed windows");
      const earlier = (await api.get(target)).clips.map(clip=>clip.id);
      writeFileSync(savedPath,JSON.stringify(good));
      await t.openProject(longTitle);
      await t.click("Processing",".projectTabs button");
      await t.click("Retry unread parts",".jobs button");
      await t.waitFor("!document.querySelector('.jobs .job:first-of-type button') || !document.querySelector('.jobs .job:first-of-type').textContent.includes('could not be read')",20,"retry submitted");
      let latest;
      for (let attempt=0; attempt<240; attempt++) {
        const found = (await api.get(target)).jobs.find(job=>job.id!==first.id && jobStates.includes(job.state));
        if (found) { latest=found; break; }
        await delay(250);
      }
      t.assert(latest,"retried job completed");
      t.equal(latest.state,"completed",latest.detail);
      const result = read(latest.id);
      t.equal(result.windows.map(item=>item.state),["reused","read","reused"],"only the failed window was read");
      t.equal(result.requests.made,1,"one saved answer read");
      const detail = await api.get(target);
      t.assert(earlier.every(id=>detail.clips.some(clip=>clip.id===id)),"previous clips preserved");
      const lateIndex = detail.clips.findIndex(clip=>clip.timeline.startSeconds>3400);
      t.assert(lateIndex>=0,"late-source candidate retained");
      // A scheduled sandbox job provides a deterministic Cancel target while the real worker stays on.
      const deferred = execFileSync(process.env.CLIPR_TEST_PYTHON,["-c",`
import json, sys, time
from studio.store import database, enqueue, defer
with database() as db:
    row = db.execute("SELECT project,kind,payload FROM jobs WHERE id=?", (sys.argv[1],)).fetchone()
    key = enqueue(db,row["project"],row["kind"],json.loads(row["payload"]))
    defer(db,key,time.time()+300,"Sandbox scheduling fixture")
print(key)
`,latest.id],{encoding:"utf8"}).trim();
      await t.openProject(longTitle);
      await t.click("Processing",".projectTabs button");
      await t.waitFor("document.querySelector('.jobs .job')?.textContent.includes('Sandbox scheduling fixture')",15,"scheduled job");
      await t.click("Cancel",".jobs .job:first-of-type button");
      const cancelled = await waitForJob(long.id,"transcript-highlights",["cancelled"],20);
      t.equal(cancelled.id,deferred,"scheduled job cancelled in Processing");
      await t.click("Retry",".jobs .job:first-of-type button");
      let resumed;
      for (let attempt=0; attempt<240; attempt++) {
        const found = (await api.get(target)).jobs[0];
        if (found.id!==deferred && jobStates.includes(found.state)) { resumed=found; break; }
        await delay(250);
      }
      t.assert(resumed,"cancelled job resumed from Processing");
      t.equal(resumed.state,"completed",resumed.detail);
      t.equal(read(resumed.id).windows.map(item=>item.state),["reused","reused","reused"],"resume reused every window");
      const fixture = join(SANDBOX,"long-source.mp4");
      await promisify(execFile)("ffmpeg",["-nostdin","-v","error","-n","-f","lavfi","-i",
        "nullsrc=s=64x36:r=2:d=3600,geq=lum='if(gte(T,3400),190,35)':cb=128:cr=128",
        "-c:v","libx264","-preset","ultrafast","-g","4","-movflags","+faststart",fixture],{timeout:60000});
      const source = new FormData();
      source.set("kind","source"); source.set("rights","true");
      source.set("file",new Blob([readFileSync(fixture)],{type:"video/mp4"}),"long-source.mp4");
      t.assert((await fetch(`${API}/api/${target}/assets`,{method:"POST",headers:{Connection:"close"},body:source})).ok,
        "attach source at the supported hour boundary");
      await t.openProject(longTitle);
      await t.openEditor(lateIndex);
      await t.waitFor("document.querySelector('.editMonitor video')?.currentTime>3400",20,"late-source local preview plays from the cut","(() => { const v=document.querySelector('.editMonitor video'); return v ? {readyState:v.readyState,networkState:v.networkState,currentTime:v.currentTime,seeking:v.seeking,paused:v.paused,error:v.error&&v.error.code,src:(v.currentSrc||'').slice(-60),buffered:v.buffered.length?[v.buffered.start(0),v.buffered.end(v.buffered.length-1)]:[]} : 'no video element'; })()");
      const initial = detail.clips[lateIndex];
      const edit = {...initial.timeline,startSeconds:initial.timeline.startSeconds+1};
      await t.click("Video",".inspector [role=tab]");
      await t.setValue(".inspector .formGrid input[data-time]",String(edit.startSeconds));
      await t.click("Save changes");
      await t.waitFor("!document.querySelector('.editorPanels')",20,"long-source timeline saved");
      const trimmed = (await api.get(target)).clips.find(clip=>clip.id===initial.id);
      t.near(trimmed.timeline.startSeconds,edit.startSeconds,.001,"late-source trim saved from the browser");
      const approved = await fetch(`${API}/api/clips/${initial.id}`,{method:"PATCH",headers:{"content-type":"application/json"},
        body:JSON.stringify({decision:"approved",revision:trimmed.revision,timeline:trimmed.timeline})});
      t.assert(approved.ok,"late-source clip approved");
      await api.post(`clips/${initial.id}/render`,{consent:true});
      const exported = await waitForExport(long.id,initial.id);
      const version = exported.clips.find(clip=>clip.id===initial.id).mediaVersion;
      const file = `${API}/api/clips/${initial.id}/media?v=${version}`;
      t.near(Number(ffprobe(file).format.duration),edit.endSeconds-edit.startSeconds,.2,"late-source export length");
      const {limits} = await api.get("status");
      const tooLong = await fetch(`${API}/api/projects`,{method:"POST",headers:{"content-type":"application/json"},
        body:JSON.stringify({url:"https://youtu.be/OHOpb2fS-cM",duration:limits.englishSeconds+1,title:"Duration guard"})});
      t.equal(tooLong.status,422,"Studio rejects a source above its shared policy");
    } finally {
      writeFileSync(savedPath,original);
    }
  });

  await t.test("the enabled four-hour local source previews and edits in its final minutes", async () => {
    const {limits} = await api.get("status");
    if (limits.englishSeconds===limits.nativeSeconds) return;
    const duration = limits.englishSeconds, title = "Local long source "+Date.now();
    const video = await api.post("projects",{title,duration});
    const target = "projects/"+video.id;
    const fixture = join(SANDBOX,"four-hours.mp4");
    await promisify(execFile)("ffmpeg",["-nostdin","-v","error","-n","-f","lavfi","-i","color=c=black:s=32x32:r=1",
      "-t",String(duration),"-c:v","libx264","-preset","ultrafast","-g","4","-movflags","+faststart",fixture],{timeout:90000});
    const source = new FormData();
    source.set("kind","source"); source.set("rights","true");
    source.set("file",new Blob([readFileSync(fixture)],{type:"video/mp4"}),"four-hours.mp4");
    t.assert((await fetch(`${API}/api/${target}/assets`,{method:"POST",body:source,headers:{Connection:"close"}})).ok,
             "four-hour local ingest");
    await api.post(target+"/candidates",{videoId:video.video,clips:[{title:"Final minutes",startSeconds:duration-43,endSeconds:duration-20}]});
    await t.openProject(title);
    await t.waitFor("document.body.innerText.includes('80–120 minutes')",10,"four-hour local recognition estimate");
    await t.openEditor(0);
    await t.waitFor(`document.querySelector('.editMonitor video')?.currentTime>${duration-44}`,20,"late-range local preview","(() => { const v=document.querySelector('.editMonitor video'); return v ? {readyState:v.readyState,networkState:v.networkState,currentTime:v.currentTime,seeking:v.seeking,paused:v.paused,error:v.error&&v.error.code,src:(v.currentSrc||'').slice(-60),buffered:v.buffered.length?[v.buffered.start(0),v.buffered.end(v.buffered.length-1)]:[]} : 'no video element'; })()");
    await t.click("Video",".inspector [role=tab]");
    await t.setValue(".inspector .formGrid input[data-time]",String(duration-40));
    await t.click("Save changes");
    await t.waitFor("!document.querySelector('.editorPanels')",20,"saved four-hour timeline");
    const detail = await api.get(target);
    t.equal(detail.clips[0].timeline.startSeconds,duration-40,"saved absolute source time");
  });

  await t.test("Continue without failed parts keeps completed recognition and shows the unread interval", async () => {
    const title = "Partial recognition "+Date.now();
    const project = await seedProject(title,{clips:[{title:"Seeded clip",startSeconds:49,endSeconds:54}]});
    const target = "projects/"+project.id;
    const model = join(SANDBOX,"recognition-fixture");
    try {
      execFileSync(process.env.CLIPR_TEST_PYTHON,["-m","tests.studio_failed_recognition",project.id],{timeout:20000});
      const started = await api.post(target+"/transcript-highlights",{consent:true});
      const failure = await waitForJob(project.id,"transcript-highlights",["failed"]);
      t.equal(failure.id,started.job,"initial recognition job");
      t.assert(failure.detail.includes("Recognition failed"),failure.detail);
      await t.openProject(title);
      await t.click("Processing",".projectTabs button");
      await t.click("Continue without failed parts",".jobs button");
      const complete = await waitForJob(project.id,"transcript-highlights",["completed"]);
      t.assert(complete.detail.includes("Unrecognised source intervals: 0:00:30 to 0:01:00"),complete.detail);
      const saved = JSON.parse(readFileSync(join(SANDBOX,"studio","jobs",complete.id,"transcript.json"),"utf8"));
      t.equal(saved.coverage.unread,[[30,60]],"unread source interval");
      t.equal(saved.stages.reused,1,"recognised chunk was reused");
    } finally {
      try { unlinkSync(join(model,"model.bin")); rmdirSync(model); }
      catch (error) { if (error.code!=="ENOENT") throw error; }
    }
  });

  await t.test("highlights chosen on this computer are labelled by who chose them, and the local AI action follows its status", async () => {
    const title = "Rule highlights "+Date.now();
    const project = await seedProject(title,{clips:[]});
    const target = "projects/"+project.id;
    const form = new FormData();
    form.set("kind","subtitles"); form.set("rights","true");
    form.set("file",new Blob([SRT],{type:"text/plain"}),"rule.srt");
    t.assert((await fetch(`${API}/api/${target}/assets`,{method:"POST",body:form})).ok,"attach SRT");
    const queued = await fetch(`${API}/api/${target}/transcript-highlights`,{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({consent:true,selector:"deterministic"})});
    t.equal(queued.status,202,"the no-model rule needs no Gemini permission");
    const job = await waitForJob(project.id,"transcript-highlights",["completed","failed"]);
    t.equal(job.state,"completed",job.detail);
    t.assert(/^Rule-based highlights \(no model\)/.test(job.detail),"detail names the rule: "+job.detail);
    await t.openProject(title);
    await t.waitFor(`[...document.querySelectorAll('.candidateMeta .score')].some(e => e.innerText==="Rule, no model")`,20,"source tag on the clip");
    const ready = Boolean((await api.get("status")).localSelector?.ready);
    await openMenu();
    // Sprint 26 (UIX-044): the local AI action sits in the Find clips panel's Advanced section as "Start local AI".
    const offered = await t.evaluate(`Boolean(document.querySelector('[data-find-clips] .advancedModes [data-mode="local-ai"] button[data-local-highlights]')?.textContent.includes("Start local AI"))`);
    t.equal(offered,ready,"the local AI action is shown exactly when the local model is ready");
    await t.click("Processing",".projectTabs button");
    await t.waitFor(`document.body.innerText.includes("Rule-based highlights")`,10,"job title in Processing");
  });

  await t.test("build and download a transcript without the highlights stage", async () => {
    const title = "Local captions "+Date.now();
    const project = await seedProject(title,{clips:[{title:"Existing clip",startSeconds:49,endSeconds:54}]});
    const target = "projects/"+project.id;
    const form = new FormData();
    form.set("kind","subtitles"); form.set("rights","true");
    form.set("file",new Blob([SRT],{type:"text/plain"}),"local.srt");
    t.assert((await fetch(`${API}/api/${target}/assets`,{method:"POST",body:form})).ok,"attach local SRT");
    await t.openProject(title);
    await t.click("Source assets",".projectTabs button");
    await t.click("Build local transcript");
    const job = await waitForJob(project.id,"transcript-highlights",["completed","failed"]);
    t.equal(job.state,"completed",job.detail);
    t.assert(job.localOnly,"the job was marked local-only");
    t.equal((await api.get(target)).clips.length,1,"the local job leaves existing clips alone");
    await t.click("Source assets",".projectTabs button");
    await t.waitFor("Boolean(document.querySelector('a[download=\"transcript.json\"]'))",10,"local transcript download");
    const response = await fetch(`${API}/api/${target}/transcript`);
    t.assert(response.ok && response.headers.get("content-disposition")?.includes("attachment"),"download is available");
  });
});
