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
    t.assert(await t.evaluate("[...document.querySelectorAll('.workHead button')].find(b=>b.textContent.includes('Analyse')).disabled"),'analysis paused');
    await t.click('Source assets','.projectTabs button');
    t.assert(await t.evaluate("![...document.querySelectorAll('button')].find(b=>b.textContent==='Build local transcript').disabled"),'local transcript enabled');
  });
  await t.test('a user creates a manual range with no generated score or analysis job',async()=>{
    const form='form[aria-label="Create manual clip"]';
    await t.setValue(form+' input[name=title]','My offline range');
    await t.setValue(form+' input[name=start]',10);
    await t.setValue(form+' input[name=end]',15);
    await t.click('Create manual clip');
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
