// Download controls use a mocked browser POST; no media request reaches YouTube.
import {suite,api,seedProject,delay} from './driver.mjs';
await suite('download',async t=>{
  const title='Download controls '+Date.now();
  const project=await api.post('projects',{url:'https://youtu.be/OHOpb2fS-cM',duration:60,title});
  await api.post(`projects/${project.id}/candidates`,{videoId:project.video,
    clips:[{title:'Saved manual candidate',startSeconds:1,endSeconds:20}]});
  await t.test('public source download requires explicit download/edit rights',async()=>{
    await t.openProject(title);
    await t.click('Source assets','.projectTabs button');
    await t.waitFor("document.body.innerText.includes('Download from YouTube')",10,'download form');
    t.assert(await t.evaluate("document.querySelector('[data-download-start]').disabled"),'rights gate');
    t.equal(await t.evaluate("document.querySelector('[data-download-card]').dataset.downloadState"),'idle','nothing kept, nothing running');
    t.assert(await t.evaluate("document.body.innerText.includes('No AI analysis starts')"),'local action described');
    t.assert(await t.evaluate("document.body.innerText.includes('can be resumed')"),'resume described (SRC-006)');
  });
  await t.test('rights and selected resolution are submitted without requesting analysis',async()=>{
    await t.evaluate(`window.__downloadRequests=[];window.__originalFetch=window.fetch;window.fetch=async (url,options)=>{
      if(String(url).endsWith('/projects/${project.id}/download')){
        window.__downloadRequests.push(JSON.parse(options.body));
        return new Response(JSON.stringify({job:'mock-download'}),{status:202,headers:{'content-type':'application/json'}});
      }
      return window.__originalFetch(url,options);
    }`);
    t.equal(await t.evaluate("document.querySelector('[data-download-resolution] input:checked').value"),'480','480p stays the default for a first copy');
    await t.evaluate("document.querySelector('[data-download-resolution] input[value=\"1080\"]').click()");
    await t.click('I have permission to download and edit this video','label');
    await t.click('Download 1080p');
    await t.waitFor('window.__downloadRequests.length===1',10,'download submitted');
    t.equal(await t.evaluate('window.__downloadRequests[0]'),{height:1080,rights:true,replace:false},'explicit download payload');
    t.equal((await api.get('projects/'+project.id)).jobs.length,0,'mock submission started no worker or analysis');
    await t.evaluate('window.fetch=window.__originalFetch');
  });
  await t.test('an attached source offers only an explicit download again; a local project offers none',async()=>{
    const attached=await seedProject('Attached source '+Date.now(),{clips:[{title:'Attached manual candidate',startSeconds:1,endSeconds:20}]});
    await t.openProject(attached.title);await t.click('Source assets','.projectTabs button');
    t.assert(!(await t.evaluate("document.body.innerText.includes('Download from YouTube')")),'no first-download form on an attached source');
    // SRC-007: downloading again is closed by default, needs permission, and asks to replace.
    const offered=await t.evaluate("(()=>{const d=document.querySelector('[data-redownload]');return d?{open:d.open,state:d.closest('[data-download-card]').dataset.downloadState}:null})()");
    {
      t.equal(offered,{open:false,state:'attached'},'download again is closed until asked for');
      await t.evaluate("document.querySelector('[data-redownload] summary').click()");
      t.assert(await t.evaluate("document.querySelector('[data-download-start]').disabled"),'download again needs permission');
      t.assert(await t.evaluate("document.querySelector('[data-redownload]').innerText.includes('stays in place until the new one is complete')"),'replacement explained');
    }
    const local=await api.post('projects',{title:'Local source '+Date.now(),duration:60});
    await api.post(`projects/${local.id}/candidates`,{videoId:local.video,
      clips:[{title:'Local manual candidate',startSeconds:1,endSeconds:20}]});
    await t.openProject(local.title);await t.click('Source assets','.projectTabs button');
    t.assert(!(await t.evaluate("document.body.innerText.includes('Download from YouTube')")),'local project not downloadable');
  });
});
