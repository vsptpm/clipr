// Spoken-language choice, correction and the sprint 9 notices (LNG-001, EDT-006, BUG-002). No provider request.
import {suite,api} from './driver.mjs';
await suite('language',async t=>{
  const title='Language panel '+Date.now();
  const project=await api.post('projects',{url:'https://youtu.be/OHOpb2fS-cM',duration:60,title,config:{language:'en',language_choice:'auto'}});
  await api.post(`projects/${project.id}/candidates`,{videoId:project.video,
    clips:[{title:'Unobserved tour',summary:'A tour of every bedroom',startSeconds:1,endSeconds:20}]});
  await t.test('Auto without evidence shows an undetermined language and asks for a choice',async()=>{
    await t.openProject(title);
    await t.click('Source assets','.projectTabs button');
    await t.waitFor("Boolean(document.querySelector('[data-language-panel]'))",10,'language panel');
    t.equal(await t.evaluate("document.querySelector('[data-language-applied]').textContent"),'Undetermined','applied language');
    t.assert(await t.evaluate("Boolean(document.querySelector('[data-language-undetermined]'))"),'undetermined warning');
    t.assert(await t.evaluate("document.querySelector('[data-language-panel]').innerText.includes('The title is never used')"),'title not used');
    t.equal(await t.evaluate("document.querySelector('[data-language-backend]').textContent"),'None available','no recogniser claimed');
  });
  await t.test('the language is corrected in place without a download or any job',async()=>{
    await t.setValue('[data-language-change]','mixed');
    await t.waitFor("document.querySelector('[data-language-applied]')?.textContent==='Malayalam'",10,'mixed applies Malayalam');
    const saved=await api.get('projects/'+project.id);
    t.equal([saved.config.language_choice,saved.config.language,saved.jobs.length],['mixed','ml',0],'saved choice, no job');
    t.assert(await t.evaluate("document.querySelector('[data-language-recognition]').textContent.length>20"),'recogniser explained');
  });
  await t.test('an AI description with no timestamped observation is labelled as unchecked',async()=>{
    await t.evaluate("document.querySelector('.projectTabs button').click()");
    await t.waitFor("Boolean(document.querySelector('[data-description-grounding]'))",10,'grounding label');
    t.equal(await t.evaluate("document.querySelector('[data-description-grounding]').dataset.descriptionGrounding"),'unverified','status');
  });
  await t.test('the creation form offers Auto and Mixed outside the advanced settings',async()=>{
    await t.evaluate("location.href='/'");
    await t.click('New project');
    await t.waitFor("Boolean(document.querySelector('[data-language-choice]'))",10,'language select');
    t.equal(await t.evaluate("[...document.querySelector('[data-language-choice]').options].map(o=>o.value)"),['en','ml','hi','mixed','auto'],'choices');
    t.equal(await t.evaluate("document.querySelector('[data-language-choice]').value"),'en','English stays the default');
    t.assert(!(await t.evaluate("Boolean(document.querySelector('[data-language-choice]').closest('details'))")),'not hidden in a disclosure');
  });
});
