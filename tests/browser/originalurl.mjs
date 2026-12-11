// UIX-057: the original YouTube address in the project header, with a copy button; a local-file project can be given one.
// Generated footage only; nothing is fetched from YouTube.
import {suite,api,seedProject} from './driver.mjs';

await suite('originalurl',async t=>{
  const stamp=Date.now();
  const youtube=await seedProject('Linked '+stamp,{clips:[{title:'Linked clip '+stamp,startSeconds:5,endSeconds:20}]});
  const local=await api.post('projects',{url:'',title:'Local only '+stamp,duration:60,config:{audio:'original'}});
  // Every copy is recorded instead of reaching the system clipboard.
  const spy="window.__copied=[]; navigator.clipboard.writeText=async text=>{ window.__copied.push(text); };";

  await t.test('a YouTube project shows its address in the header; the copy button copies the full address',async()=>{
    await t.openProject('Linked '+stamp);
    await t.waitFor("Boolean(document.querySelector('.projectMeta [data-original-url]'))",10,'header link');
    const link=await t.evaluate("(() => { const a=document.querySelector('.projectMeta [data-original-url] a'); return {href:a.href,text:a.innerText.trim(),target:a.target,rel:a.rel}; })()");
    t.equal(link,{href:'https://www.youtube.com/watch?v=iZtwPJCZzws',text:'youtube.com/watch?v=iZtwPJCZzws',target:'_blank',rel:'noopener noreferrer'},'link');
    await t.evaluate(spy);
    await t.clickSelector('[data-copy-original-url]');
    await t.waitFor("window.__copied.length===1",5,'copied');
    t.equal(await t.evaluate("window.__copied"),['https://www.youtube.com/watch?v=iZtwPJCZzws'],'full address copied');
    await t.waitFor("document.body.innerText.includes('YouTube link copied')",5,'confirmation');
    t.equal(await t.evaluate("Boolean(document.querySelector('[data-add-original-url]'))"),false,'no add button for a YouTube project');
    await t.click('Source assets','.projectTabs button');
    t.equal(await t.evaluate("Boolean(document.querySelector('[data-original-url-form]'))"),false,'its link comes from the source: no field');
  });

  await t.test('a local-file project can be given an address, which is validated, shown, copied and removed; it stays local',async()=>{
    // A project without clips: open it from the dashboard (openProject waits for a clip list).
    await t.open('/');
    await t.waitFor(`Boolean([...document.querySelectorAll('.projectCard')].find(c=>c.textContent.includes('Local only ${stamp}')))`,20,'project card');
    await t.evaluate(`[...document.querySelectorAll('.projectCard')].find(c=>c.textContent.includes('Local only ${stamp}')).click()`);
    await t.waitFor("Boolean(document.querySelector('[data-add-original-url]'))",10,'add button');
    t.equal(await t.evaluate("Boolean(document.querySelector('.projectMeta [data-original-url]'))"),false,'no link yet');
    await t.clickSelector('[data-add-original-url]');
    await t.waitFor("document.activeElement?.id==='original-url'",5,'field focused under Source assets');
    await t.setValue('#original-url','https://vimeo.com/123');
    await t.click('Save link');
    await t.waitFor("/public YouTube address/.test(document.body.innerText)",5,'refused with a reason');
    await t.setValue('#original-url','https://youtu.be/4Xm_oTR58Jo?t=60');
    await t.click('Save link');
    await t.waitFor("document.querySelector('.projectMeta [data-original-url]')?.dataset.originalUrl==='https://www.youtube.com/watch?v=4Xm_oTR58Jo'",10,'saved and shown in the header');
    await t.evaluate(spy);
    await t.clickSelector('[data-copy-original-url]');
    await t.waitFor("window.__copied.length===1",5,'copied');
    t.equal(await t.evaluate("window.__copied[0]"),'https://www.youtube.com/watch?v=4Xm_oTR58Jo','canonical address copied');
    const after=await api.get('projects/'+local.id);
    t.equal([after.video,after.originalUrlFrom],[local.video,'owner'],'still a local project; the link is the owner\'s');
    await t.click('Remove');
    await t.waitFor("Boolean(document.querySelector('[data-add-original-url]')) && !document.querySelector('.projectMeta [data-original-url]')",10,'removed');
    t.equal((await api.get('projects/'+local.id)).originalUrl,null,'removed in the API');
  });
});
