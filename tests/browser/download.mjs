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
    t.assert(await t.evaluate("[...document.querySelectorAll('button')].find(x=>x.textContent==='Download source video').disabled"),'rights gate');
    t.assert(await t.evaluate("document.body.innerText.includes('This does not start AI analysis')"),'local action described');
  });
  await t.test('rights and selected resolution are submitted without requesting analysis',async()=>{
    await t.evaluate(`window.__downloadRequests=[];window.__originalFetch=window.fetch;window.fetch=async (url,options)=>{
      if(String(url).endsWith('/projects/${project.id}/download')){
        window.__downloadRequests.push(JSON.parse(options.body));
        return new Response(JSON.stringify({job:'mock-download'}),{status:202,headers:{'content-type':'application/json'}});
      }
      return window.__originalFetch(url,options);
    }`);
    const select=await t.labelled('Maximum download resolution');
    await t.setValue(select,'480');
    await t.click('I have permission to download and edit this video','label');
    await t.click('Download source video');
    await t.waitFor('window.__downloadRequests.length===1',10,'download submitted');
    t.equal(await t.evaluate('window.__downloadRequests[0]'),{height:480,rights:true},'explicit download payload');
    t.equal((await api.get('projects/'+project.id)).jobs.length,0,'mock submission started no worker or analysis');
    await t.evaluate('window.fetch=window.__originalFetch');
  });
  await t.test('attached sources and local projects do not offer a YouTube download',async()=>{
    const attached=await seedProject('Attached source '+Date.now(),{clips:[{title:'Attached manual candidate',startSeconds:1,endSeconds:20}]});
    await t.openProject(attached.title);await t.click('Source assets','.projectTabs button');
    t.assert(!(await t.evaluate("document.body.innerText.includes('Download from YouTube')")),'attached source preserved');
    const local=await api.post('projects',{title:'Local source '+Date.now(),duration:60});
    await api.post(`projects/${local.id}/candidates`,{videoId:local.video,
      clips:[{title:'Local manual candidate',startSeconds:1,endSeconds:20}]});
    await t.openProject(local.title);await t.click('Source assets','.projectTabs button');
    t.assert(!(await t.evaluate("document.body.innerText.includes('Download from YouTube')")),'local project not downloadable');
  });
});
