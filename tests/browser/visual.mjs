// Silent visual moments marked in the full video (EVD-029): story with captions off, original audio, exported. No provider request.
import {join} from 'node:path';
import {readdirSync, readFileSync} from 'node:fs';
import {suite,api,seedProject,waitForExport,ffprobe,toneAt,sourceSecondOfTone,API} from './driver.mjs';
const SANDBOX=process.env.CLIPR_TEST_SANDBOX;

await suite('visual',async t=>{
  const title='Visual moment '+Date.now();
  const project=await seedProject(title,{clips:[{title:'Ordinary manual clip',startSeconds:30,endSeconds:45}]});
  let clip;
  await t.test('a visual moment is marked from the full-video playhead and listed as marked by the user',async()=>{
    await t.openProject(title);
    await t.click('Source assets','.projectTabs button');
    await t.waitFor("Boolean(document.querySelector('[data-visual-moment]'))",15,'visual moment form');
    const seek=async s=>{
      await t.evaluate(`(async()=>{const v=document.querySelector('.sourcePlayback video');
        await new Promise(r=>{ if (v.readyState>=1) r(); else v.addEventListener('loadedmetadata',r,{once:true}); });
        await new Promise(r=>{ v.addEventListener('seeked',r,{once:true}); v.currentTime=${s}; });})()`);
    };
    await seek(12); await t.clickSelector('[data-mark-start]');
    await seek(18); await t.clickSelector('[data-mark-end]');
    t.equal(await t.evaluate("[...document.querySelectorAll('[data-visual-moment] input[type=number]')].map(i=>Number(i.value))"),[12,18],'start and end from the playhead');
    await t.setValue('[data-visual-moment] input[placeholder="Milk boils over"]','Lid lifts off');
    await t.evaluate("document.querySelector('[data-visual-moment]').requestSubmit()");
    await t.waitFor("Boolean(document.querySelector('[data-visual-origin=manual]'))",15,'visual clip badge');
    const detail=await api.get('projects/'+project.id);
    clip=detail.clips.find(c=>c.candidate.generationOrigin==='manual-visual');
    t.assert(clip,'clip stored');
    t.equal([clip.candidate.selectionSource,clip.candidate.transcriptRows],['owner',null],'origin and no transcript rows');
    const [segment]=clip.timeline.segments;
    t.equal([segment.startSeconds,segment.endSeconds,segment.captionsEnabled,'captions' in segment],[12,18,false,false],'one cut, captions off, none invented');
  });
  await t.test('the visual moment opens in the story editor with captions off',async()=>{
    const index=await t.evaluate("[...document.querySelectorAll('.candidate')].findIndex(c=>c.querySelector('[data-visual-origin=manual]'))");
    await t.openEditor(index);
    await t.waitFor("Boolean(document.querySelector('.editMonitor video'))",20,'editor preview');
    t.assert(await t.evaluate("document.body.innerText.includes('Lid lifts off')"),'title shown in the editor');
  });
  await t.test('it is approved and exported with the original sound and no recognition',async()=>{
    const fresh=(await api.get('projects/'+project.id)).clips.find(c=>c.id===clip.id);
    const saved=await fetch(`${API}/api/clips/${clip.id}`,{method:'PATCH',headers:{'content-type':'application/json'},
      body:JSON.stringify({decision:'approved',revision:fresh.revision,timeline:fresh.timeline})});
    t.assert(saved.ok,'approve failed: '+saved.status);
    await api.post(`clips/${clip.id}/render`,{consent:true});
    const detail=await waitForExport(project.id,clip.id);
    const version=detail.clips.find(c=>c.id===clip.id).mediaVersion;
    const folder=join(SANDBOX,'studio','jobs',version);
    const run=readdirSync(folder).find(name=>name.startsWith('run-'));
    const file=join(folder,run,'clip-01.mp4');
    const info=ffprobe(file);
    t.near(Number(info.format.duration),6,0.2,'exported length');
    t.equal(info.streams.map(s=>s.codec_type).sort(),['audio','video'],'audio kept');
    t.equal(info.streams.find(s=>s.codec_type==='video').height,1920,'portrait export');
    t.near(sourceSecondOfTone(toneAt(file,3.4)),15.4,0.6,'sound is the source sound at that moment');
    const report=JSON.parse(readFileSync(join(folder,run,'report.json'),'utf8'));
    t.equal(report.localTranscribedSeconds,0,'no speech recognition for a captionless visual moment');
  });
});
