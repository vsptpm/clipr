// RFM-011 to RFM-013: the layout at the playhead, recalculating Automatic framing, the blurred background keeping the
// picture in front, and batch layout controls (one clip, every clip, default for new clips). Generated footage only.
import {suite,api,API,seedProject} from './driver.mjs';

await suite('layout',async t=>{
  const stamp=Date.now();
  const title='Layout '+stamp;
  const cue={start:5.5,end:7,text:'മന്നാൻ സമുദായത്തിന്റെ'};
  const project=await seedProject(title,{stories:[{title:'Layout story '+stamp,segments:[
    {startSeconds:5,endSeconds:9,framing:{mode:'auto'},captions:[cue]},
    {startSeconds:20,endSeconds:26,framing:{mode:'center',centre:.3}},
    {startSeconds:40,endSeconds:45,framing:{mode:'auto'}}]}]});
  const story=async()=>(await api.get('projects/'+project.id)).clips[0];
  const badge="(document.querySelector('[data-playhead-layout]')?.innerText ?? '')";
  const rail=i=>t.evaluate(`document.querySelectorAll(".storySegments li button")[${i}].click()`);

  await t.test('the preview names the segment at the playhead and its layout (RFM-011)',async()=>{
    await t.openProject(title);
    await t.openEditor(0);
    await t.click('Layout','.inspector [role=tab]');
    await t.waitFor(`${badge}==='Segment 1 of 3 · Automatic · not calculated'`,10,'segment 1 badge',badge);
    await rail(1);
    await t.waitFor(`${badge}==='Segment 2 of 3 · Manual crop (chosen)'`,10,'segment 2 badge',badge);
    await rail(0);
    await t.waitFor(`${badge}.startsWith('Segment 1 of 3')`,10,'back on segment 1',badge);
  });

  await t.test('Recalculate plans every Automatic segment; a blurred background keeps the picture in front (RFM-011, RFM-012)',async()=>{
    await t.evaluate("performance.setResourceTimingBufferSize(10000); performance.clearResourceTimings()");
    await t.clickSelector('[data-plan-layout-all]');
    await t.waitFor("document.querySelector('[data-auto-plan]')?.dataset.autoPlan==='planned'",90,'plan calculated');
    await t.waitFor(`${badge}.startsWith('Segment 1 of 3 · Automatic · ') && !${badge}.includes('not calculated')`,10,'planned badge',badge);
    const state=await t.evaluate(`(() => { const m=document.querySelector('.sourceMonitor'), v=m.querySelector('video'), r=v.getBoundingClientRect();
      const top=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
      return {fit:Boolean(m.querySelector('.fitBackdrop')),position:getComputedStyle(v).position,top:top?.tagName,
        button:document.querySelector('[data-plan-layout]').innerText,subject:document.querySelector('[data-auto-plan-subject]')?.innerText,
        requests:performance.getEntriesByType('resource').map(e=>e.name).filter(n=>n.includes('/layout-plan'))}; })()`);
    t.assert(state.requests.some(url=>url.endsWith('/layout-plan?refresh=true')),'recalculated, not read from memory: '+JSON.stringify(state.requests));
    t.equal(state.button,'Recalculate segment 1','the button names the selected segment');
    t.equal(state.subject,'Segment 1: ','the panel names what it describes');
    // Generated footage has no faces, so Automatic falls back to the blurred background: the defect case of RFM-011.
    if (state.fit) t.assert(state.position==='relative' && state.top==='VIDEO','picture in front of the blurred copy: '+JSON.stringify(state));
    await rail(1);
    await t.waitFor(`${badge}==='Segment 2 of 3 · Manual crop (chosen)'`,10,'manual segment keeps its own badge',badge);
    // RFM-015: seeking while paused into a blurred-background segment paints the blurred copy once the frame arrives.
    for (const index of [2,0]) {
      await rail(index);
      if (state.fit) await t.waitFor(`(() => { const c=document.querySelector('.sourceMonitor .fitBackdrop'); if (!c) return false;
        const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data; let sum=0; for (let i=0;i<d.length;i+=4) sum+=d[i]; return sum>0; })()`,10,
        'blurred copy painted after a paused seek to segment '+(index+1));
    }
  });

  await t.test('one layout for every segment of a clip keeps hand-chosen layouts unless asked (RFM-013)',async()=>{
    await t.setValue('.inspectorPanel:not([hidden]) select','fit');
    await t.waitFor("document.querySelector('[data-layout-apply-all]')?.innerText==='Use this layout for 1 other segment'",10,'one segment changes',
      "document.querySelector('[data-layout-apply-clip]')?.innerText");
    t.equal(await t.evaluate("document.querySelector('[data-layout-kept]')?.dataset.layoutKept"),'1','the centre crop is kept');
    await t.clickSelector('[data-layout-replace-manual]');
    await t.waitFor("document.querySelector('[data-layout-apply-all]')?.innerText==='Use this layout for 2 other segments'",10,'with replace, two change');
    await t.clickSelector('[data-layout-apply-all]');
    await t.waitFor("document.querySelector('[data-layout-apply-all]')?.innerText==='All segments use this layout'",10,'applied');
    await t.click('Save changes');
    await t.waitFor("!document.querySelector('.editorPanels') && document.querySelectorAll('.candidate').length>0",15,'saved');
    const saved=await story();
    t.equal(saved.timeline.segments.map(s=>s.framing),[{mode:'fit'},{mode:'fit'},{mode:'fit'}],'every segment on Blurred background');
    t.equal(saved.timeline.segments.map(s=>[s.startSeconds,s.endSeconds]),[[5,9],[20,26],[40,45]],'cut times kept');
    t.equal(saved.timeline.segments[0].captions.map(c=>c.text),[cue.text],'captions kept');
  });

  await t.test('layout for all clips shows the count first, then applies Automatic per clip; recalculation asks first (RFM-013)',async()=>{
    const before=await story();
    await t.evaluate("document.querySelector('[data-layout-batch-project]').open=true");
    await t.setValue('[data-layout-batch-choice]','auto');
    // Every segment is now on a layout chosen by hand (Blurred background), so it is kept unless replacing is asked for.
    await t.waitFor("document.querySelector('[data-layout-batch-count]')?.dataset.layoutBatchCount==='0'",10,'hand-chosen layouts kept',
      "document.querySelector('[data-layout-batch-project]').innerText");
    t.assert(/3 hand-chosen layouts are kept/.test(await t.evaluate("document.querySelector('[data-layout-batch-count]').innerText")),'kept count stated');
    t.assert(await t.evaluate("document.querySelector('[data-layout-batch-apply]').disabled"),'nothing to apply');
    await t.clickSelector('[data-layout-batch-replace]');
    await t.waitFor("document.querySelector('[data-layout-batch-count]')?.dataset.layoutBatchCount==='1'",10,'count shown',
      "document.querySelector('[data-layout-batch-project]').innerText");
    t.assert(/1 of 1 clips will change \(3 segments\)/.test(await t.evaluate("document.querySelector('[data-layout-batch-count]').innerText")),'count wording');
    t.equal(await t.evaluate("document.querySelector('[data-layout-batch-apply]').innerText"),'Apply to 1 clip','button states the count');
    await t.clickSelector('[data-layout-batch-apply]');
    await t.waitFor("document.querySelector('[data-layout-batch-count]')?.dataset.layoutBatchCount==='0'",15,'applied, nothing left to change');
    const after=await story();
    t.equal(after.timeline.segments.map(s=>s.framing),[{mode:'auto'},{mode:'auto'},{mode:'auto'}],'Automatic, no copied coordinates');
    t.equal(after.decision,before.decision,'decision kept');
    t.equal(after.timeline.segments[0].captions,before.timeline.segments[0].captions,'captions kept');
    await t.clickSelector('[data-layout-recalculate-project]');
    await t.waitFor("Boolean(document.querySelector('[data-layout-recalculate-confirm]'))",5,'asks before reading faces again');
    t.assert(/1 clip on this computer/.test(await t.evaluate("document.querySelector('[data-layout-recalculate-confirm]').innerText")),'count in the question');
    await t.clickSelector('[data-layout-recalculate-yes]');
    await t.waitFor("document.body.innerText.includes('Automatic framing recalculated')",120,'recalculated');
    t.equal((await story()).timeline,after.timeline,'recalculating changes no timeline');
  });

  await t.test('Settings chooses the layout new clips start on; existing clips keep theirs (RFM-013)',async()=>{
    await t.click('Settings');
    await t.waitFor("Boolean(document.querySelector('[data-default-layout]'))",15,'default layout setting');
    t.equal(await t.evaluate("document.querySelector('[data-default-layout]').value"),'auto','Automatic by default');
    try {
      await t.setValue('[data-default-layout]','fit');
      await t.waitFor("document.querySelector('[data-default-layout-settings]').innerText.includes('Saved.')",10,'saved');
      t.equal(await api.get('settings/layout'),{defaultLayout:'fit'},'stored');
      const fresh=await seedProject('Layout default '+stamp,{automaticLayout:true,stories:[{title:'New story '+stamp,segments:[
        {startSeconds:1,endSeconds:5},{startSeconds:10,endSeconds:14}]}]});
      t.equal(fresh.clips[0].timeline.segments.map(s=>s.framing),[{mode:'fit'},{mode:'fit'}],'new clips start on the default');
      t.equal((await story()).timeline.segments.map(s=>s.framing.mode),['auto','auto','auto'],'existing clips unchanged');
    } finally {
      // The sandbox is shared by later suites: always restore Automatic.
      await fetch(API+'/api/settings/layout',{method:'PUT',headers:{'content-type':'application/json'},body:JSON.stringify({layout:'auto'})});
    }
  });
});
