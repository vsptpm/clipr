// Sprint 16 frontend polish: cards without AI scores, a separate Needs review section, the full-source player facts,
// the reveal action and measured job progress. Generated footage only; no provider request.
import {suite,api,seedProject,delay} from './driver.mjs';

await suite('polish',async t=>{
  const stamp=Date.now();
  const title='Polish '+stamp;
  const project=await seedProject(title,{clips:[
    {title:'Scored pick '+stamp,startSeconds:10,endSeconds:25,editorialScore:91,selectionSource:'local-ai'},
    {title:'Uncertain pick '+stamp,startSeconds:30,endSeconds:45,editorialStatus:'review',editorialConcerns:['questionable payoff (partial)'],selectionSource:'deterministic'},
  ]});

  await t.test('clip cards show who chose a clip and its source interval, never an AI score',async()=>{
    await t.openProject(title);
    const cards=await t.evaluate(`[...document.querySelectorAll('.candidate')].map(c=>({text:c.innerText,review:c.closest('.reviewSection')!==null}))`);
    t.equal(cards.length,2,'two cards');
    t.assert(!cards.some(c=>/AI score|\/100/.test(c.text)),'no score shown: '+cards.map(c=>c.text).join(' | '));
    const scored=cards.find(c=>c.text.includes('Scored pick'));
    t.assert(scored && !scored.review && scored.text.includes('Local AI') && scored.text.includes('Source 0:10–0:25'),'method and interval: '+scored?.text);
    t.assert(scored.text.includes('Undecided') && !scored.text.includes('Needs review'),'an undecided clip is not labelled Needs review');
  });

  await t.test('Needs review clips sit in their own counted section with expandable concerns and stay actionable',async()=>{
    const section=await t.evaluate(`(() => { const s=document.querySelector('.reviewSection'); return s && {
      heading:s.querySelector('h2').innerText, cards:s.querySelectorAll('.candidate').length,
      chips:[...s.querySelectorAll('[data-editorial-concerns] li')].map(l=>l.textContent.trim()),
      closed:[...s.querySelectorAll('details[data-editorial-concerns]')].every(d=>!d.open),
      summary:s.querySelector('[data-editorial-concerns] summary')?.innerText.replace(/\\s+/g,' '),
      buttons:[...s.querySelectorAll('.candidate button')].filter(b=>!b.disabled).map(b=>b.textContent.trim())}; })()`);
    t.assert(section,'review section present');
    t.assert(/Needs review\s*1/.test(section.heading),'count in heading: '+section.heading);
    t.equal(section.cards,1,'one review card');
    t.equal(section.chips,['questionable payoff (partial)'],'concern chip');
    t.assert(section.closed && /Why it needs review 1/.test(section.summary),'concerns collapsed behind one counted line: '+section.summary);
    t.assert(['Preview','Edit','Approve','Reject'].every(b=>section.buttons.includes(b)),'actions available: '+section.buttons);
    const order=await t.evaluate(`[...document.querySelectorAll('.candidate h3')].map(h=>h.innerText)`);
    t.assert(order[0].startsWith('Scored pick') && order[1].startsWith('Uncertain pick'),'review clips after the others');
  });

  await t.test('the full video shows position, resolution and file size, and Show file asks the API to reveal it',async()=>{
    await t.click('Source assets','.projectTabs button');
    await t.waitFor("(() => { const v=document.querySelector('.sourcePlayback video'); return v && v.readyState>=1; })()",30,'full video');
    await t.evaluate(`(async()=>{const v=document.querySelector('.sourcePlayback video');
      await new Promise(r=>{ v.addEventListener('seeked',r,{once:true}); v.currentTime=42; });})()`);
    await t.waitFor("document.querySelector('[data-source-position]').innerText.startsWith('0:42')",10,'position follows the playhead');
    const facts=await t.evaluate("document.querySelector('[data-source-facts]').innerText.replace(/\\s+/g,' ')");
    t.assert(/Resolution 320 × 180/.test(facts),'resolution: '+facts);
    t.assert(/File size [\d.]+ MB/.test(facts),'file size: '+facts);
    // Decimal megabytes, as the file manager shows them (UIX-030).
    const bytes=(await api.get('projects/'+project.id)).sourceFile.bytes;
    t.assert(facts.includes(`File size ${(bytes/1e6).toFixed(1)} MB`),`decimal size for ${bytes} bytes: `+facts);
    t.assert(/0:42 \/ 1:00/.test(facts),'current and total: '+facts);
    // Never open a file manager from the test: record the request instead.
    await t.evaluate(`(() => { window.__reveal=[]; const real=window.fetch; window.fetch=(url,init)=>{
      if (String(url).includes('/source/reveal')) { window.__reveal.push([String(url),init?.method]);
        return Promise.resolve(new Response(JSON.stringify({revealed:true}),{status:200,headers:{'content-type':'application/json'}})); }
      return real(url,init); }; })()`);
    await t.clickSelector('[data-reveal-source]');
    await t.waitFor('window.__reveal.length===1',5,'reveal request');
    t.equal(await t.evaluate('window.__reveal[0]'),[`/api/projects/${project.id}/source/reveal`,'POST'],'reveal request');
  });

  await t.test('a running job shows measured progress only: a percentage needs counted parts, and stages are kept',async()=>{
    const samples=[];
    await t.click('Build local transcript');
    for (let i=0;i<240;i++) {
      const state=await t.evaluate(`(() => [...document.querySelectorAll('[data-job-progress]')].map(e=>({mode:e.dataset.jobProgress,
        now:e.querySelector('[role=progressbar]')?.getAttribute('aria-valuenow') ?? null,text:e.innerText.replace(/\\s+/g,' ')})))()`);
      samples.push(...state);
      const job=(await api.get('projects/'+project.id)).jobs.find(j=>j.kind==='transcript-highlights');
      if (job && ['completed','failed','cancelled'].includes(job.state)) break;
      await delay(250);
    }
    const job=(await api.get('projects/'+project.id)).jobs.find(j=>j.kind==='transcript-highlights');
    // The regression sandbox may have no local recogniser: the job then fails, which still ends the run with real events.
    t.assert(['completed','failed'].includes(job.state),'job ended: '+job.state+' '+job.detail);
    for (const s of samples.filter(s=>s.mode==='determinate'))
      t.assert(s.now!==null && /\d+ of \d+ parts/.test(s.text) && s.text.includes(s.now+'%'),'determinate bar backed by parts: '+JSON.stringify(s));
    for (const s of samples.filter(s=>s.mode==='indeterminate'))
      t.assert(s.now===null && !/\d+%/.test(s.text),'indeterminate bar has no percentage: '+JSON.stringify(s));
    t.assert(job.progress && job.progress.stages.some(x=>x.stage==='building-transcript') && job.progress.elapsedSeconds>=0,'API progress: '+JSON.stringify(job.progress));
    await t.click('Processing','.projectTabs button');
    await t.waitFor("/elapsed/.test(document.querySelector('.jobs .job')?.innerText || '')",10,'finished job with its elapsed time');
    const row=await t.evaluate("({text:document.querySelector('.jobs .job').innerText.replace(/\\s+/g,' '),chips:[...document.querySelectorAll('.jobs .job:first-of-type .stageList li[data-done]')].length})");
    t.assert(!/\d+ of \d+ parts/.test(row.text),'no stale part count on a finished job: '+row.text);
    t.equal(row.chips,job.progress.stages.length>1 ? job.progress.stages.length : 0,'stage chips only for multi-stage jobs');
  });
  await t.test('Automatic layout says when it is not calculated, then previews the plan the export would use (UIX-029)',async()=>{
    await t.clickSelector('.projectTabs button:first-child');
    await t.waitFor("document.querySelectorAll('.candidate').length>0",10,'clips');
    await t.evaluate("[...document.querySelector('.candidate').querySelectorAll('button')].find(b=>b.textContent.trim()==='Edit').click()");
    await t.waitFor("Boolean(document.querySelector('.editorPanels'))",15,'editor');
    await t.click('Layout','.inspector [role=tab]');
    await t.evaluate(`(()=>{const s=document.querySelector('.inspectorPanel:not([hidden]) select');
      Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(s,'auto'); s.dispatchEvent(new Event('change',{bubbles:true}));})()`);
    await t.waitFor("Boolean(document.querySelector('[data-layout-unplanned]')) && document.querySelector('[data-auto-plan]')?.dataset.autoPlan==='not-planned'",10,'not calculated is stated on the preview and under the choice');
    await t.clickSelector('[data-plan-layout]');
    await t.waitFor("document.querySelector('[data-auto-plan]')?.dataset.autoPlan==='planned'",90,'plan calculated');
    const text=await t.evaluate("({badge:document.querySelector('[data-layout-planned]')?.innerText, hint:document.querySelector('[data-auto-plan]').innerText, unplanned:Boolean(document.querySelector('[data-layout-unplanned]'))})");
    t.assert(/^Automatic · /.test(text.badge||'') && !text.unplanned,'preview labelled with the plan: '+JSON.stringify(text));
    t.assert(/Planned for export: /.test(text.hint),'plan described: '+text.hint);
  });
  await t.test('the quick preview shows the saved Automatic layout without calculating it again (RFM-010)',async()=>{
    // Requests from here on: saving and opening the preview must read the saved plan only, never calculate one.
    await t.evaluate("performance.setResourceTimingBufferSize(10000); performance.clearResourceTimings()");
    await t.click('Save changes','button');
    await t.waitFor("!document.querySelector('.editorPanels') && document.querySelectorAll('.candidate').length>0",15,'saved and back to clips');
    await t.evaluate("[...document.querySelector('.candidate').querySelectorAll('button')].find(b=>b.textContent.trim()==='Preview').click()");
    await t.waitFor("Boolean(document.querySelector('.preview [data-layout-planned]'))",15,'saved plan on the quick preview');
    const state=await t.evaluate("({badge:document.querySelector('.preview [data-layout-planned]').innerText,unplanned:Boolean(document.querySelector('.preview [data-layout-unplanned]')),requests:performance.getEntriesByType('resource').map(e=>e.name).filter(n=>n.includes('/layout-plan'))})");
    t.assert(/^Automatic · /.test(state.badge) && !state.unplanned,'planned badge: '+JSON.stringify(state));
    t.assert(state.requests.length>0 && state.requests.every(url=>url.endsWith('/layout-plan/saved')),'only the saved plan is read, nothing is tracked: '+JSON.stringify(state.requests));
  });
});
