// A provider outage must leave the local editing workflow usable. No provider is called.
import {suite,api,seedProject,API,waitForExport} from './driver.mjs';
await suite('provider',async t=>{
  const title='Provider-independent work '+Date.now();
  const project=await seedProject(title,{clips:[{title:'Saved candidate',startSeconds:1,endSeconds:5}]});
  let manual;
  await t.test('outage status pauses analysis while local controls stay available',async()=>{
    await t.openProject(title);
    await t.evaluate(`window.__providerFetch=window.fetch;window.fetch=async (...args)=>{
      const response=await window.__providerFetch(...args);
      if(String(args[0]).endsWith('/api/status')){
        const state=await response.json();state.gemini={ready:false,state:'cooldown',retryAt:Date.now()/1000+120,
          detail:'Gemini requests are paused by the local provider cooldown. Local transcription, manual clips, editing and export remain available.'};
        return new Response(JSON.stringify(state),{status:200,headers:{'content-type':'application/json'}});
      }return response;
    }`);
    await t.waitFor("document.body.innerText.includes('local provider cooldown')",15,'outage notice');
    t.assert(await t.evaluate("document.querySelector('[data-gemini-analysis]').disabled && document.querySelector('[data-gemini-analysis]').textContent.includes('Analyse')"),'analysis paused');
    // The offline modes stay available during a Gemini outage (UIX-044).
    t.assert(await t.evaluate("!document.querySelector('[data-rule-highlights]').disabled"),'fast offline stays available');
    await t.click('Source assets','.projectTabs button');
    t.assert(await t.evaluate("![...document.querySelectorAll('button')].find(b=>b.textContent==='Build local transcript').disabled"),'local transcript enabled');
  });
  await t.test('the full local source plays, pauses and seeks near its end during an outage',async()=>{
    await t.waitFor("document.querySelector('video[aria-label=\"Full source video\"]')?.readyState>=1",15,'full source metadata');
    const state=await t.evaluate(`(async()=>{
      const video=document.querySelector('video[aria-label="Full source video"]');
      window.__fullSourcePlayer=video;
      const initial={paused:video.paused,controls:video.controls,preload:video.preload,duration:video.duration};
      video.volume=.4;video.currentTime=55;await video.play();return initial;
    })()`);
    t.assert(state.paused && state.controls && state.preload==='metadata','user-controlled playback without autoplay');
    t.near(state.duration,60,.2,'whole fixture duration');
    await t.waitFor("window.__fullSourcePlayer.currentTime>55 && !window.__fullSourcePlayer.seeking",10,'late playback');
    await t.evaluate('window.__fullSourcePlayer.pause()');
    t.assert(await t.evaluate('window.__fullSourcePlayer.paused'),'pause works');
    t.near(await t.evaluate('window.__fullSourcePlayer.volume'),.4,.01,'volume control');
    t.assert(await t.evaluate('window.__fullSourcePlayer.videoWidth>0'),'decoded video');
    t.equal((await api.get('projects/'+project.id)).jobs.length,0,'playback queued no analysis');
  });
  await t.test('leaving Source assets stops playback and releases the source',async()=>{
    await t.evaluate('window.__fullSourcePlayer.play()');
    await t.clickSelector('.projectTabs button:first-child');
    await t.waitFor("window.__fullSourcePlayer.paused && !window.__fullSourcePlayer.getAttribute('src')",10,'player cleanup');
    t.assert(await t.evaluate('!document.querySelector(\'video[aria-label="Full source video"]\')'),'player removed');
    await t.click('Source assets','.projectTabs button');
  });
  await t.test('a user creates a manual range with no generated score or analysis job',async()=>{
    // One marking form beside the player (UIX-028): "Clip with captions" makes the manual range.
    const form='[data-visual-moment]';
    t.assert(await t.evaluate('!document.querySelector(\'form[aria-label="Create manual clip"]\')'),'no second marking form when the video is attached');
    await t.clickSelector(form+' input[value=captioned]');
    const [start,end]=await t.evaluate(`[...document.querySelectorAll('${form} input[data-time]')].map(i=>i.closest('label').textContent)`);
    t.assert(/Start/.test(start) && /End/.test(end),'start and end fields');
    await t.setValue(form+' .markPoint:first-child input',10);
    await t.setValue(form+' .markPoint:nth-child(2) input',15);
    await t.setValue(form+' input[placeholder="Milk boils over"]','My offline range');
    await t.click('Create clip');
    await t.waitFor("document.body.innerText.includes('My offline range')",15,'manual candidate');
    const detail=await api.get('projects/'+project.id);
    manual=detail.clips.find(c=>c.timeline.title==='My offline range');
    t.assert(manual,'manual candidate persisted');
    t.equal(manual.candidate.generationOrigin,'manual','human origin');
    t.assert(!('editorialScore' in manual.candidate),'no AI score');
    t.equal(detail.jobs.length,0,'manual work queued no analysis');
  });
  await t.test('manual edits preview and export locally during the outage',async()=>{
    const index=await t.evaluate("[...document.querySelectorAll('.candidate')].findIndex(c=>c.textContent.includes('My offline range'))");
    await t.openEditor(index);
    await t.waitFor("Boolean(document.querySelector('.inspector'))",10,'editor');
    const edit={...manual.timeline,title:'Edited offline range',endSeconds:16};
    const response=await fetch(`${API}/api/clips/${manual.id}`,{method:'PATCH',headers:{'content-type':'application/json'},
      body:JSON.stringify({revision:manual.revision,timeline:edit,decision:'approved'})});
    t.assert(response.ok,'local edit approved');
    await api.post('clips/'+manual.id+'/render',{consent:true});
    const detail=await waitForExport(project.id,manual.id);
    const rendered=detail.clips.find(c=>c.id===manual.id);
    t.assert(rendered.hasMedia,'local MP4 published');
    t.assert(!detail.jobs.some(j=>j.kind==='analysis'),'no analysis job');
    const source=await fetch(`${API}/api/projects/${project.id}/source`);
    t.assert(source.ok,'source preview remains available');
  });
  await t.test('local transcript completes without the highlight provider',async()=>{
    const form=new FormData();form.set('kind','subtitles');form.set('rights','true');
    form.set('file',new Blob(['1\n00:00:10,000 --> 00:00:15,000\nOffline transcript words.\n']),'local.srt');
    t.assert((await fetch(`${API}/api/projects/${project.id}/assets`,{method:'POST',body:form})).ok,'subtitle attached');
    await api.post(`projects/${project.id}/transcript-highlights`,{consent:true,localOnly:true});
    await t.waitFor(`fetch('${API}/api/projects/${project.id}').then(r=>r.json()).then(p=>p.jobs.some(j=>j.localOnly&&j.state==='completed'))`,30,'local transcript');
    t.assert((await fetch(`${API}/api/projects/${project.id}/transcript`)).ok,'transcript download');
  });
});
