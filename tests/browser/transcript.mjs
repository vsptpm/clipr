// Transcript highlights from Studio: the opt-in job is started from the project menu, runs through the worker's
// transcript and highlight stages, and its recommendations arrive as ordinary candidates that can be edited and
// exported. Saved answers stand in for the model (CLIPR_STUDIO_HIGHLIGHT_ANSWERS), so no provider is contacted
// and nothing here says which moments are good.
import {suite, seedProject, api, waitForExport, ffprobe, API, delay} from "./driver.mjs";
import {join} from "node:path";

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
  const openMenu = () => t.evaluate(`(() => { const d = document.querySelector('.workHead details.menu'); if (!d.open) d.querySelector('summary').click(); return true; })()`);

  await t.test("the action is offered once a source is attached, and asks before sending text", async () => {
    await t.openProject(title);
    await openMenu();
    await t.click("Highlights from transcript");
    await t.waitFor("Boolean(document.querySelector('dialog[open]'))",10,"confirmation");
    const text = await t.evaluate("document.querySelector('dialog[open]').innerText");
    t.assert(/No video or audio is sent/.test(text),"The confirmation names what is sent: "+text);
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
    t.assert(await t.evaluate(`[...document.querySelectorAll('.workHead button')].some(b => /Analyse/.test(b.textContent))`),"Analyse button missing");
  });
});
