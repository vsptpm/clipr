// Spoken-language choice, correction and the sprint 9 notices (LNG-001, EDT-006, BUG-002). No provider request.
import {execFileSync} from 'node:child_process';
import {suite,api,API,seedProject} from './driver.mjs';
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
  await t.test('smart offline is opt-in, offered for Malayalam and English, refused for Hindi, and asks before it runs',async()=>{
    const english=await api.post('projects',{url:'https://youtu.be/OHOpb2fS-cM',duration:60,title:'Smart offline English '+Date.now(),config:{language_choice:'en'}});
    const hindi=await api.post('projects',{url:'https://youtu.be/OHOpb2fS-cM',duration:60,title:'Smart offline Hindi '+Date.now(),config:{language_choice:'hi'}});
    await api.post(`projects/${hindi.id}/candidates`,{videoId:hindi.video,
      clips:[{title:'Hindi talk',summary:'A short talk',startSeconds:1,endSeconds:20}]});
    await api.post(`projects/${english.id}/candidates`,{videoId:english.video,
      clips:[{title:'English talk',summary:'A short talk',startSeconds:1,endSeconds:20}]});
    const subtitles=id=>{const form=new FormData(); form.set('kind','subtitles'); form.set('rights','true');
      form.set('file',new Blob(['1\n00:00:01,000 --> 00:00:04,000\nഇന്ന് ജിമ്മിൽ പോയി ഭാരം എടുത്തു\n']),'talk.srt');
      return fetch(`${API}/api/projects/${id}/assets`,{method:'POST',body:form});};
    t.assert((await subtitles(project.id)).ok && (await subtitles(english.id)).ok && (await subtitles(hindi.id)).ok,'subtitles attached');
    const menu=async name=>{await t.openProject(name);
      await t.waitFor("Boolean(document.querySelector('[data-smart-highlights]'))",10,'smart offline button');
      return t.evaluate("(() => { const b=document.querySelector('[data-smart-highlights]'); return [b.disabled,b.title,b.textContent.trim()]; })()");};
    const [blocked,why]=await menu(hindi.title);
    // UIX-040: the tooltip is the API's own refusal, naming the applied language and where to change it.
    t.assert(blocked && why.includes('Malayalam and English sentence endings only'),'refused plainly for Hindi: '+why);
    t.assert(why.includes('set to Hindi') && why.includes('Source assets › Change language'),'names the language and the control: '+why);
    // Sprint 26 (UIX-044): the refusal is also written under the button, not only in its tooltip.
    t.equal(await t.evaluate("document.querySelector('[data-smart-reason]')?.textContent.trim()"),why,'refusal shown as text');
    // EDT-034: English has its own ending and context rules, so it is offered.
    const [englishDisabled,,englishLabel]=await menu(english.title);
    t.equal([englishDisabled,englishLabel],[false,'Start smart offline'],'offered for English');
    const [disabled,,label]=await menu(title);
    t.equal([disabled,label],[false,'Start smart offline'],'offered for Malayalam');
    await t.evaluate("document.querySelector('[data-find-clips]').open = true");
    await t.evaluate("document.querySelector('[data-smart-highlights]').click()");
    await t.waitFor("document.querySelector('dialog[open] h2')?.textContent==='Find highlights with smart offline?'",10,'confirmation');
    t.assert(await t.evaluate("document.querySelector('dialog[open]').innerText.includes('replays never score or approve a clip')"),'replay is never a score');
    await t.evaluate("[...document.querySelectorAll('dialog[open] button')].find(b => b.textContent.trim()==='Cancel').click()");
    t.equal((await api.get('projects/'+project.id)).jobs.length,0,'nothing queued without confirmation');
  });
  await t.test('an AI description with no timestamped observation is labelled as unchecked',async()=>{
    await t.evaluate("document.querySelector('.projectTabs button').click()");
    await t.waitFor("Boolean(document.querySelector('[data-description-grounding]'))",10,'grounding label');
    t.equal(await t.evaluate("document.querySelector('[data-description-grounding]').dataset.descriptionGrounding"),'unverified','status');
  });
  await t.test('a language conflict is shown outside Source assets with a link to the control, and nothing changes',async()=>{
    // UIX-039: an English project whose download metadata says Malayalam (the Kochi vlog case).
    const conflict=await seedProject('Language conflict '+Date.now(),{config:{language_choice:'en'},
      clips:[{title:'Market walk',summary:'A walk through the market',startSeconds:1,endSeconds:20}]});
    execFileSync(process.env.CLIPR_TEST_PYTHON,['-c',`import json,sqlite3,sys
db=sqlite3.connect(sys.argv[1]); name,meta=db.execute("SELECT name,metadata FROM asset_metadata WHERE project=?",(sys.argv[2],)).fetchone()
meta=json.loads(meta); meta["languageEvidence"]=dict(source="youtube-metadata",declared="ml",manualSubtitles=[],automaticOriginal=["ml"])
db.execute("UPDATE asset_metadata SET metadata=? WHERE name=?",(json.dumps(meta),name)); db.commit()`,
      process.env.CLIPR_TEST_SANDBOX+'/studio/studio.sqlite3',conflict.id],{timeout:20000});
    await t.openProject(conflict.title);
    await t.waitFor("Boolean(document.querySelector('[data-language-conflict-banner]'))",10,'conflict banner');
    t.equal(await t.evaluate("document.querySelector('.projectTabs button[aria-pressed=true]').textContent.trim().startsWith('Clips')"),true,'shown on the Clips tab');
    const text=await t.evaluate("document.querySelector('[data-language-conflict-banner]').innerText");
    t.assert(text.includes('set to English') && text.includes('Malayalam') && text.includes('uploader declared ml'),'names both languages and the evidence: '+text);
    t.assert(await t.evaluate("document.querySelector('[data-language-conflict-banner]').compareDocumentPosition(document.querySelector('.projectTabs')) & Node.DOCUMENT_POSITION_FOLLOWING"),'above the project tabs');
    await t.clickSelector('[data-language-conflict-fix]');
    await t.waitFor("document.activeElement?.matches('[data-language-change]')",10,'language control focused');
    t.equal(await t.evaluate("document.querySelector('[data-language-change]').value"),'en','control still shows the owner choice');
    const saved=await api.get('projects/'+conflict.id);
    t.equal([saved.config.language_choice,saved.config.language,saved.jobs.length],['en','en',0],'no setting changed without the owner');
    await t.setValue('[data-language-change]','ml');
    await t.waitFor("!document.querySelector('[data-language-conflict-banner]')",10,'banner gone once the owner corrects it');
  });
  await t.test('the creation form starts on English first, then on the last chosen language',async()=>{
    // UIX-041. The correction above was an explicit choice, so first-use is checked on cleared storage.
    await t.open('/');
    await t.evaluate("localStorage.removeItem('clipr.spokenLanguage')");
    await t.open('/');
    await t.click('New project');
    await t.waitFor("Boolean(document.querySelector('[data-language-choice]'))",10,'language select');
    t.equal(await t.evaluate("[...document.querySelector('[data-language-choice]').options].map(o=>o.value)"),['en','ml','hi','mixed','auto'],'choices');
    t.equal(await t.evaluate("document.querySelector('[data-language-choice]').value"),'en','English on first use');
    t.assert(!(await t.evaluate("Boolean(document.querySelector('[data-language-choice]').closest('details'))")),'not hidden in a disclosure');
    t.assert(!(await t.evaluate("Boolean(document.querySelector('[data-language-suggestion]'))")),'no suggestion without metadata');
    await t.setValue('[data-language-choice]','ml');
    await t.open('/');
    await t.click('New project');
    await t.waitFor("document.querySelector('[data-language-choice]')?.value==='ml'",10,'remembered Malayalam');
    t.assert(await t.evaluate("document.querySelector('[data-language-choice]').closest('label').innerText.includes('Starts on your last chosen language')"),'says why');
  });
  await t.test('the creation form suggests the language from saved metadata, one click applies it, an explicit choice stays',async()=>{
    // UIX-038. The page's own preflight is answered here so no request leaves the sandbox; the API side is a unit test.
    await t.setValue('[data-language-choice]','en');
    t.equal(await t.evaluate("localStorage.getItem('clipr.spokenLanguage')"),'en','explicit English remembered');
    await t.evaluate(`(() => { window.__calls=[]; const real=window.fetch.bind(window);
      window.fetch=(input,init)=>{ const url=String(input); window.__calls.push(url);
        return url.includes('youtube/metadata') ? Promise.resolve(new Response(JSON.stringify({videoId:'',title:'A day in Kochi',author:'A channel',
          languageSuggestion:{language:'ml',name:'Malayalam',reasons:['uploader declared ml','YouTube original-language captions in ml'],
          source:'YouTube metadata saved by an earlier download of this video'}}),{status:200,headers:{'content-type':'application/json'}})) : real(input,init); }; })()`);
    await t.setValue('input[name=url]','https://youtu.be/4Xm_oTR58Jo');
    await t.waitFor("Boolean(document.querySelector('[data-language-suggestion]'))",10,'suggestion');
    const hint=await t.evaluate("document.querySelector('[data-language-suggestion]').innerText");
    t.assert(hint.includes('Malayalam') && hint.includes('uploader declared ml') && hint.includes('title is not used'),'reasons shown: '+hint);
    t.equal([await t.evaluate("document.querySelector('[data-language-choice]').value"),await t.evaluate("localStorage.getItem('clipr.spokenLanguage')")],
      ['en','en'],'the suggestion changes neither the choice nor the remembered default');
    t.equal(await t.evaluate("window.__calls.filter(u => !/\\/api\\/(projects|status)(\\?|$)/.test(u)).map(u => u.replace(/\\?.*/,''))"),['/api/youtube/metadata'],'one preflight, no extra request');
    await t.clickSelector('[data-language-suggestion-apply]');
    await t.waitFor("document.querySelector('[data-language-choice]').value==='ml'",10,'applied');
    t.equal(await t.evaluate("localStorage.getItem('clipr.spokenLanguage')"),'ml','an applied suggestion is remembered');
    t.assert(!(await t.evaluate("Boolean(document.querySelector('[data-language-suggestion]'))")),'suggestion hidden once it matches');
  });
});
