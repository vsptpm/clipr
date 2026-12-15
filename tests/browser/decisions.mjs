// Sprint 20: CC on the preview monitor and clip origin labels. Sprint 19 owner review: clip counts, decided sections, rejection reasons, Undecide, the old-caption wall with its
// project rebuild, and editor caption screens drawn at the export's size. Generated footage only; no provider request.
import {execFileSync} from 'node:child_process';
import {suite,api,seedProject,API,delay} from './driver.mjs';

async function patchClip(id, body) {
  const response = await fetch(`${API}/api/clips/${id}`,{method:'PATCH',headers:{'content-type':'application/json'},body:JSON.stringify(body)});
  if (!response.ok) throw Error(`PATCH clip ${id} -> ${response.status} ${await response.text()}`);
  return response.json();
}
async function decide(project, title, decision) {
  const clip=(await api.get('projects/'+project)).clips.find(c=>c.timeline.title===title);
  await patchClip(clip.id,{revision:clip.revision,timeline:clip.timeline,decision});
}
const clipNamed=async (project,title)=>(await api.get('projects/'+project)).clips.find(c=>c.timeline.title===title);

await suite('decisions',async t=>{
  const stamp=Date.now();
  const titles={rec:'Recommended pick '+stamp,review:'Unsure pick '+stamp,approved:'Approved unsure '+stamp,
    rejectedA:'Rejected first '+stamp,rejectedB:'Rejected second '+stamp};
  const decisions=await seedProject('Decisions '+stamp,{clips:[
    {title:titles.rec,startSeconds:2,endSeconds:12},
    {title:titles.review,startSeconds:14,endSeconds:24,editorialStatus:'review',editorialConcerns:['open ending (partial)']},
    {title:titles.approved,startSeconds:26,endSeconds:36,editorialStatus:'review',editorialConcerns:['weak payoff (partial)']},
    {title:titles.rejectedA,startSeconds:38,endSeconds:46},
    {title:titles.rejectedB,startSeconds:48,endSeconds:56},
  ]});
  await decide(decisions.id,titles.approved,'approved');
  await decide(decisions.id,titles.rejectedA,'rejected');
  await decide(decisions.id,titles.rejectedB,'rejected');

  const counts=()=>t.evaluate(`Object.fromEntries([...document.querySelectorAll('[data-clip-counts] [data-count]')].map(s=>[s.dataset.count,s.textContent.trim()]))`);
  const card=title=>`[...document.querySelectorAll('.candidate')].find(c=>c.querySelector('h3')?.textContent.trim().startsWith(${JSON.stringify(title)}))`;

  await t.test('counts follow the decision first, then the checker status, above the clip list',async()=>{
    await t.openProject('Decisions '+stamp);
    t.equal(await counts(),{recommended:'1 recommended',review:'1 need review',approved:'1 approved',rejected:'2 rejected'},'counts');
    const above=await t.evaluate(`(()=>{const c=document.querySelector('[data-clip-counts]'), first=document.querySelector('.candidate');
      return Boolean(c && first && (c.compareDocumentPosition(first) & Node.DOCUMENT_POSITION_FOLLOWING));})()`);
    t.assert(above,'counts sit above the first card');
  });

  await t.test('the main list keeps approved and recommended clips in clip order, then Needs review, then a collapsed Rejected section',async()=>{
    const layout=await t.evaluate(`(()=>{const name=c=>c.querySelector('h3').textContent.trim();
      const cards=[...document.querySelectorAll('.candidate')];
      const rejected=document.querySelector('details[data-rejected-clips]');
      return {order:cards.map(name),
        loose:cards.filter(c=>!c.closest('.reviewSection,.decidedSection')).map(name),
        review:[...document.querySelectorAll('.reviewSection .candidate')].map(name),
        headings:[...document.querySelectorAll('.clipsList h2')].map(h=>h.textContent.replace(/\\s+/g,' ').trim()),
        decided:[...document.querySelectorAll('.decidedSection')].map(s=>s.tagName),
        rejected:rejected ? [...rejected.querySelectorAll('.candidate')].map(name) : null,
        rejectedOpen:rejected?.open, rejectedSummary:rejected?.querySelector('summary h2')?.innerText.replace(/\\s+/g,' '),
        rejectedVisible:rejected ? [...rejected.querySelectorAll('.candidate')].some(c=>c.checkVisibility()) : null};})()`);
    const starts=(list,expected)=>list && list.length===expected.length && expected.every((title,i)=>list[i].startsWith(title));
    t.assert(starts(layout.loose,[titles.rec,titles.approved]),'main list: the recommended clip, then the approved review clip at its own position: '+JSON.stringify(layout.loose));
    t.assert(starts(layout.review,[titles.review]),'Needs review holds only the undecided review clip: '+JSON.stringify(layout.review));
    t.assert(!layout.headings.some(h=>/^Approved/.test(h)),'no Approved heading: '+JSON.stringify(layout.headings));
    t.equal(layout.decided,['DETAILS'],'only the rejected details is a decided section');
    t.assert(starts(layout.rejected,[titles.rejectedA,titles.rejectedB]),'Rejected holds both rejected clips: '+JSON.stringify(layout.rejected));
    t.assert(layout.rejectedOpen===false,'Rejected is collapsed by default');
    t.assert(!layout.rejectedVisible,'rejected cards are hidden while collapsed');
    t.assert(/Rejected\s*2/.test(layout.rejectedSummary),'Rejected count: '+layout.rejectedSummary);
    t.assert(starts(layout.order,[titles.rec,titles.approved,titles.review,titles.rejectedA,titles.rejectedB]),'section order: '+JSON.stringify(layout.order));
  });

  await t.test('an approved clip the checker doubted is not tagged Needs review; its concerns read as Checker\'s notes',async()=>{
    const info=await t.evaluate(`(()=>{const c=${card(titles.approved)}; return {tag:Boolean(c.querySelector('[data-editorial-status=review]')),
      text:c.innerText, summary:c.querySelector('details[data-editorial-concerns] summary')?.innerText.replace(/\\s+/g,' '),
      items:[...c.querySelectorAll('[data-editorial-concerns] li')].map(l=>l.textContent.trim())};})()`);
    t.assert(!info.tag,'no Needs review tag on the approved clip');
    t.assert(/^Checker's notes 1$/.test(info.summary||''),'concerns summary: '+info.summary);
    t.equal(info.items,['weak payoff (partial)'],'concern kept');
    const pending=await t.evaluate(`(()=>{const c=${card(titles.review)}; return {tag:Boolean(c.querySelector('[data-editorial-status=review]')),
      summary:c.querySelector('details[data-editorial-concerns] summary')?.innerText.replace(/\\s+/g,' ')};})()`);
    t.assert(pending.tag && /^Why it needs review 1$/.test(pending.summary||''),'the undecided review clip keeps its tag: '+JSON.stringify(pending));
  });

  await t.test('the payoff warning stays prominent on an undecided clip and becomes a collapsed Checker\'s note once decided',async()=>{
    const warning=(await clipNamed(decisions.id,titles.rec)).editorialCompleteness;
    t.assert(warning && warning.status!=='payoff-included','seeded clips carry the local payoff warning: '+JSON.stringify(warning));
    const read=title=>t.evaluate(`(()=>{const c=${card(title)}, d=c.querySelector('details[data-editorial-completeness]');
      return {warning:c.querySelector('.editorialWarning')?.textContent.trim()??null, open:d?d.open:null,
        summary:d?.querySelector('summary').textContent.replace(/\\s+/g,' ').trim()??null,
        items:d?[...d.querySelectorAll('li')].map(l=>l.textContent.trim()):null};})()`);
    t.equal(await read(titles.rec),{warning:warning.reason,open:null,summary:null,items:null},'undecided clip keeps the prominent warning');
    t.equal(await read(titles.rejectedA),{warning:null,open:false,summary:"Checker's notes 1",items:[warning.reason]},'rejected clip: collapsed note');
    await decide(decisions.id,titles.rec,'approved');
    await t.openProject('Decisions '+stamp);
    t.equal(await read(titles.rec),{warning:null,open:false,summary:"Checker's notes 1",items:[warning.reason]},'approved clip: collapsed note');
    await decide(decisions.id,titles.rec,'pending');
    await t.openProject('Decisions '+stamp);
  });

  await t.test('a rejection reason saves apart from the clip and stays checked after a reload',async()=>{
    await t.clickSelector('details[data-rejected-clips] > summary');
    await t.waitFor("document.querySelector('details[data-rejected-clips]').open",5,'rejected section opens');
    const labels=await t.evaluate(`[...${card(titles.rejectedA)}.querySelectorAll('fieldset[data-rejection-reasons] label.check')].map(l=>l.textContent.trim())`);
    t.equal(labels,['Poor opening','Poor ending','Missing context','Caption issue','Framing issue','Uninteresting moment','Other'],'reason choices');
    t.assert(await t.evaluate(`(()=>{const b=[...${card(titles.rejectedA)}.querySelectorAll('fieldset[data-rejection-reasons] button')].find(b=>b.textContent.trim()==='Save reason'); return Boolean(b);})()`),'Save reason button');
    const before=await clipNamed(decisions.id,titles.rejectedA);
    t.equal(before.feedback ?? null,null,'no reason saved yet');
    for (const label of ['Poor opening','Caption issue'])
      await t.evaluate(`[...${card(titles.rejectedA)}.querySelectorAll('fieldset[data-rejection-reasons] label.check')].find(l=>l.textContent.trim()===${JSON.stringify(label)}).querySelector('input').click()`);
    // Record the request the button makes.
    await t.evaluate(`(()=>{window.__feedback=[]; const real=window.fetch; window.fetch=(url,init)=>{
      if (String(url).includes('/feedback')) window.__feedback.push([String(url),init?.method,init?.body]); return real(url,init);};})()`);
    await t.evaluate(`[...${card(titles.rejectedA)}.querySelectorAll('fieldset[data-rejection-reasons] button')].find(b=>b.textContent.trim()==='Save reason').click()`);
    await t.waitFor('window.__feedback.length===1',5,'feedback request');
    const [url,method,body]=await t.evaluate('window.__feedback[0]');
    t.assert(url.endsWith(`/api/clips/${before.id}/feedback`) && method==='PUT','PUT feedback: '+url+' '+method);
    t.equal(JSON.parse(body).reasons,['poor-opening','caption-issue'],'reasons sent');
    await t.waitFor(`(()=>{const b=${card(titles.rejectedA)}.querySelector('fieldset[data-rejection-reasons] button'); return b.textContent.trim()==='Saved' && b.disabled;})()`,10,'button shows Saved');
    const after=await clipNamed(decisions.id,titles.rejectedA);
    t.equal(after.feedback?.reasons,['poor-opening','caption-issue'],'stored reasons');
    t.equal([after.revision,after.decision,after.mediaVersion],[before.revision,before.decision,before.mediaVersion],'revision, decision and export unchanged');
    t.equal(after.timeline,before.timeline,'timeline unchanged');
    await t.openProject('Decisions '+stamp);
    await t.clickSelector('details[data-rejected-clips] > summary');
    const checked=await t.evaluate(`[...${card(titles.rejectedA)}.querySelectorAll('fieldset[data-rejection-reasons] label.check')].filter(l=>l.querySelector('input').checked).map(l=>l.textContent.trim())`);
    t.equal(checked,['Poor opening','Caption issue'],'checked after reload');
    t.equal(await t.evaluate(`${card(titles.rejectedB)}.querySelectorAll('fieldset[data-rejection-reasons] input:checked').length`),0,'other rejected clip unaffected');
  });

  await t.test('Undecide returns a rejected clip to pending and to the recommended list',async()=>{
    const before=await clipNamed(decisions.id,titles.rejectedB);
    await t.evaluate(`[...${card(titles.rejectedB)}.querySelectorAll('button')].find(b=>b.textContent.trim()==='Undecide').click()`);
    await t.waitFor(`document.querySelector('[data-count=rejected]')?.textContent.trim()==='1 rejected'`,10,'rejected count drops');
    t.equal(await counts(),{recommended:'2 recommended',review:'1 need review',approved:'1 approved',rejected:'1 rejected'},'counts after Undecide');
    const after=await clipNamed(decisions.id,titles.rejectedB);
    t.equal(after.decision,'pending','decision cleared');
    t.equal(after.timeline,before.timeline,'timeline unchanged');
    t.assert(await t.evaluate(`!${card(titles.rejectedB)}.closest('.reviewSection,.decidedSection') && !${card(titles.rejectedB)}.querySelector('fieldset[data-rejection-reasons]')`),'card back in the recommended list without reasons');
    const main=await t.evaluate(`[...document.querySelectorAll('.candidate')].filter(c=>!c.closest('.reviewSection,.decidedSection')).map(c=>c.querySelector('h3').textContent.trim())`);
    t.assert(main.length===3 && [titles.rec,titles.approved,titles.rejectedB].every((x,i)=>main[i].startsWith(x)),'back at its own position in clip order: '+JSON.stringify(main));
    const approvedButtons=await t.evaluate(`[...${card(titles.approved)}.querySelectorAll('button')].map(b=>b.textContent.trim())`);
    t.assert(approvedButtons.includes('Undecide'),'approved clips offer Undecide too: '+approvedButtons);
    t.assert(!(await t.evaluate(`[...${card(titles.rec)}.querySelectorAll('button')].some(b=>b.textContent.trim()==='Undecide')`)),'undecided clips have no Undecide');
  });

  // One long recogniser row saved as a single cue, as clips saved before two-line screens hold.
  const wallText=('ഞങ്ങൾ ഇന്ന് രാവിലെ ചന്തയിൽ പോയി, നല്ല മീൻ വാങ്ങി, പിന്നെ വീട്ടിൽ വന്ന് കറി വെച്ചു. ').repeat(3).trim();
  const wallTitle='Old wall '+stamp, cleanTitle='Clean captions '+stamp;
  const walls=await seedProject('Caption wall '+stamp,{stories:[
    {title:wallTitle,segments:[{startSeconds:10,endSeconds:20,captions:[{start:10,end:20,text:wallText}]},{startSeconds:30,endSeconds:34}]},
    {title:cleanTitle,segments:[{startSeconds:40,endSeconds:46,captions:[{start:40,end:43,text:'A short line'}]}]},
  ]});
  // Rebuild needs a stored transcript: a local one from attached subtitles, as the provider suite builds it.
  const form=new FormData(); form.set('kind','subtitles'); form.set('rights','true');
  form.set('file',new Blob(['1\n00:00:10,000 --> 00:00:13,000\nWe went to the market.\n\n2\n00:00:13,000 --> 00:00:16,500\nWe bought some good fish.\n\n'+
    '3\n00:00:16,500 --> 00:00:20,000\nThen we cooked a curry at home.\n']),'local.srt');
  const attached=await fetch(`${API}/api/projects/${walls.id}/assets`,{method:'POST',body:form});
  if (!attached.ok) throw Error('subtitles not attached: '+attached.status);
  await api.post(`projects/${walls.id}/transcript-highlights`,{consent:true,localOnly:true});
  for (let i=0;i<120;i++) {
    const job=(await api.get('projects/'+walls.id)).jobs.find(j=>j.kind==='transcript-highlights');
    if (job && ['completed','failed','cancelled'].includes(job.state)) break;
    await delay(500);
  }

  await t.test('a clip saved with one long cue shows the caption wall on its card, a project rebuild banner and in the editor',async()=>{
    const clip=await clipNamed(walls.id,wallTitle);
    t.assert(wallText.length>200,'cue is over 200 characters');
    t.assert(clip.captionLayout?.overTwoLines>=1 && !clip.captionLayout.edited,'API layout: '+JSON.stringify(clip.captionLayout));
    await t.openProject('Caption wall '+stamp);
    const state=await t.evaluate(`({wall:${card(wallTitle)}.querySelector('[data-caption-wall]')?.dataset.captionWall ?? null,
      clean:Boolean(${card(cleanTitle)}.querySelector('[data-caption-wall]')),
      banner:document.querySelector('[data-rebuild-old]')?.innerText.replace(/\\s+/g,' ') ?? null,
      button:[...document.querySelectorAll('[data-rebuild-old] button')].map(b=>b.textContent.trim())})`);
    t.assert(Number(state.wall)>=1,'wall on the card: '+JSON.stringify(state));
    t.assert(!state.clean,'no wall on a clip with short captions');
    t.assert(state.banner && /1 clip has old captions/.test(state.banner),'rebuild banner: '+state.banner);
    t.equal(state.button,['Rebuild old captions'],'rebuild button');
    const index=await t.evaluate(`[...document.querySelectorAll('.candidate')].indexOf(${card(wallTitle)})`);
    await t.openEditor(index);
    await t.click('Captions','.inspector [role=tab]');
    await t.waitFor("Boolean([...document.querySelectorAll('.inspectorPanel:not([hidden]) [data-caption-wall]')].find(e=>e.offsetParent!==null))",10,'wall in the Captions tab');
    t.assert(Number(await t.evaluate("document.querySelector('.inspectorPanel:not([hidden]) [data-caption-wall]').dataset.captionWall"))>=1,'wall count in the editor');
    // CAP-018: the preview draws the over-long cue as the export does, one two-line screen at a time.
    const drawn=await t.waitFor(`(()=>{const p=document.querySelector('.editMonitor p.sourceCaption:not(.sourceOverlay)');
      return p && {lines:Number(p.dataset.captionLines),shown:p.innerText.split('\\n').length,chars:p.innerText.length};})()`,10,'preview caption of the wall');
    t.assert(drawn.lines<=2 && drawn.shown<=2 && drawn.chars<wallText.length,'wall previewed as a two-line screen: '+JSON.stringify(drawn));
    await t.click('Back to clips');
    await t.waitFor("Boolean(document.querySelector('[data-rebuild-old]'))",15,'clip list again');
  });

  await t.test('Rebuild old captions replaces the wall with two-line screens and keeps the decision',async()=>{
    const job=(await api.get('projects/'+walls.id)).jobs.find(j=>j.kind==='transcript-highlights');
    t.equal(job?.state,'completed','local transcript ready for the rebuild: '+job?.detail);
    const before=await clipNamed(walls.id,wallTitle);
    const clean=await clipNamed(walls.id,cleanTitle);
    await t.click('Rebuild old captions');
    await t.waitFor(`!document.querySelector('[data-rebuild-old]') && !${card(wallTitle)}.querySelector('[data-caption-wall]')`,20,'wall and banner gone',
      `({banner:document.querySelector('[data-rebuild-old]')?.innerText, notice:document.querySelector('[role=alert],.notice')?.innerText})`);
    const after=await clipNamed(walls.id,wallTitle);
    t.equal(after.captionLayout.overTwoLines,0,'no screen over two lines');
    t.equal(after.decision,before.decision,'decision kept');
    const cues=after.timeline.segments[0].captions;
    t.assert(cues.length>1 && cues.every(c=>c.text.length<wallText.length),'the cue became several screens: '+JSON.stringify(cues.map(c=>c.text)));
    const cleanAfter=await clipNamed(walls.id,cleanTitle);
    t.equal([cleanAfter.revision,cleanAfter.timeline],[clean.revision,clean.timeline],'clip without a wall untouched');
  });

  await seedProject('Caption screens '+stamp,{stories:[
    {title:'Karaoke screen '+stamp,segments:[{startSeconds:10,endSeconds:16,captions:[{start:10,end:16,text:'We walked to the market early today'}]}]},
    {title:'Minimal screen '+stamp,segments:[{startSeconds:20,endSeconds:26,captionAppearance:{template:'minimal'},
      captions:[{start:20,end:26,text:'We walked to the market early today'}]}]},
  ]});
  const measure=`(()=>{const p=document.querySelector('.editMonitor p.sourceCaption:not(.sourceOverlay)'); if(!p) return null;
    const m=p.closest('.sourceMonitor'), s=getComputedStyle(m);
    return {lines:p.dataset.captionLines, text:p.innerText, font:parseFloat(getComputedStyle(p).fontSize),
      width:m.clientWidth-parseFloat(s.paddingLeft)-parseFloat(s.paddingRight)};})()`;

  for (const [template,size] of [['Karaoke',66],['Minimal',60]]) {
    await t.test(`the ${template.toLowerCase()} preview caption is the export's screen: ${size}/1080 of the monitor width, at most two lines`,async()=>{
      await t.openProject('Caption screens '+stamp);
      const index=await t.evaluate(`[...document.querySelectorAll('.candidate')].indexOf(${card(template+' screen '+stamp)})`);
      t.assert(index>=0,'card found');
      await t.openEditor(index);
      const first=await t.waitFor(measure,15,'preview caption');
      t.assert(['1','2'].includes(first.lines),'data-caption-lines: '+JSON.stringify(first));
      t.equal(first.text.split('\n').length,Number(first.lines),'drawn lines match data-caption-lines');
      t.near(first.font,first.width*size/1080,1,`font size at monitor width ${first.width}`);
      await t.viewport(1024,700);
      await t.waitFor(`(()=>{const m=${measure}; return m && Math.abs(m.width-${first.width})>1;})()`,10,'monitor resized');
      const second=await t.evaluate(measure);
      t.near(second.font,second.width*size/1080,1,`font size at monitor width ${second.width}`);
      t.assert(Math.abs(second.font-first.font)>0.1,'font size follows the monitor: '+first.font+' -> '+second.font);
      await t.viewport(1366,768);
    });
  }

  // Sprint 20 (UIX-032): clips are labelled by where they came from, and decisions on earlier clips are not presented as
  // the current engine's performance.
  const originTitles={fresh:'Fresh pick '+stamp,old:'Earlier pick '+stamp};
  const origins=await seedProject('Origins '+stamp,{clips:[
    {title:originTitles.fresh,startSeconds:2,endSeconds:12},{title:originTitles.old,startSeconds:14,endSeconds:24}],automaticLayout:true});
  const earlier=await clipNamed(origins.id,originTitles.old);
  // Stand in for a clip saved before clips were stamped: remove the stamp in the sandbox database.
  execFileSync(process.env.CLIPR_TEST_PYTHON,['-c',`import json,sqlite3,sys
db=sqlite3.connect(sys.argv[1]); row=db.execute("SELECT candidate FROM clips WHERE id=?",(sys.argv[2],)).fetchone()
c=json.loads(row[0]); c.pop("recordedAt"); c.pop("engineRevision",None)
db.execute("UPDATE clips SET candidate=? WHERE id=?",(json.dumps(c),sys.argv[2])); db.commit()`,
    process.env.CLIPR_TEST_SANDBOX+'/studio/studio.sqlite3',earlier.id],{timeout:20000});
  const development=await seedProject('[Sprint 99 check] Development '+stamp,{clips:[{title:'Check pick '+stamp,startSeconds:2,endSeconds:12}]});

  await t.test('new clips are marked New, earlier ones Earlier version, with a note that their decisions are history',async()=>{
    const fresh=await clipNamed(origins.id,originTitles.fresh);
    t.assert(/^\d{4}-\d\d-\d\dT/.test(fresh.candidate.recordedAt||''),'new clip stamped: '+fresh.candidate.recordedAt);
    t.equal(fresh.timeline.framing,{mode:'auto'},'new clip starts on Automatic layout');
    await t.openProject('Origins '+stamp);
    const state=await t.evaluate(`({fresh:${card(originTitles.fresh)}.querySelector('[data-clip-origin]')?.dataset.clipOrigin,
      freshText:${card(originTitles.fresh)}.querySelector('[data-clip-origin]')?.textContent.trim(),
      old:${card(originTitles.old)}.querySelector('[data-clip-origin]')?.dataset.clipOrigin,
      oldText:${card(originTitles.old)}.querySelector('[data-clip-origin]')?.textContent.trim(),
      note:document.querySelector('[data-earlier-clips]')?.innerText.replace(/\\s+/g,' ') ?? null})`);
    t.equal([state.fresh,state.freshText],['current','New'],'fresh clip label');
    t.equal([state.old,state.oldText],['earlier','Earlier version'],'earlier clip label');
    t.assert(/1 of 2 clips were made by an earlier version/.test(state.note||'') && /not how the current engine performs/.test(state.note),'history note: '+state.note);
    await t.openProject('[Sprint 99 check] Development '+stamp);
    const check=await t.evaluate(`({origin:document.querySelector('.candidate [data-clip-origin]')?.dataset.clipOrigin,
      note:document.querySelector('[data-earlier-clips]')?.innerText.replace(/\\s+/g,' ') ?? null})`);
    t.equal(check.origin,'development','development check label');
    t.assert(/^This clip was made/.test(check.note||''),'note covers development checks: '+check.note);
  });

  await t.test('the dashboard searches, filters and sorts projects and marks development checks apart from the owner\'s (UIX-051)',async()=>{
    await t.open('/');
    await t.waitFor("Boolean(document.querySelector('[data-project-tools]'))",30,'project tools');
    const devTitle='[Sprint 99 check] Development '+stamp;
    const cards=()=>t.evaluate("[...document.querySelectorAll('.projectCard')].map(c=>({title:c.title.replace(/^Open /,''),dev:c.dataset.development==='true',tag:c.querySelector('.posterTag')?.textContent ?? null,name:c.querySelector('strong').textContent}))");
    const all=await cards();
    const dev=all.find(c=>c.title===devTitle);
    t.assert(dev && dev.dev && dev.tag==='Sprint 99 check' && dev.name==='Development '+stamp,'development check is marked and labelled: '+JSON.stringify(dev));
    t.assert(all.some(c=>!c.dev),'owner projects are not marked');
    const chip=async value=>{ await t.evaluate(`document.querySelector('[data-project-filter="${value}"]').click()`); await delay(100); return cards(); };
    t.assert((await chip('development')).every(c=>c.dev),'Development checks shows only bracketed titles');
    t.assert((await chip('owner')).every(c=>!c.dev),'Your projects hides development checks');
    await chip('all');
    await t.setValue('input[aria-label="Search projects"]',stamp);
    await delay(100);
    const found=await cards();
    t.assert(found.length>0 && found.every(c=>c.title.includes(String(stamp))),'search matches titles: '+found.length);
    await t.setValue('input[aria-label="Search projects"]','no project is called this '+stamp);
    await t.waitFor("Boolean(document.querySelector('[data-project-none]'))",5,'empty search says so');
    await t.click('Clear search and filters');
    await t.waitFor("document.querySelectorAll('.projectCard').length>1",5,'cleared');
    await t.setValue('select[aria-label="Sort projects"]','name');
    await delay(100);
    const names=(await cards()).map(c=>c.name.toLowerCase());
    t.equal(names,[...names].sort((a,b)=>a.localeCompare(b,undefined,{sensitivity:'base'})),'Name sorts by visible title');
    await t.setValue('select[aria-label="Sort projects"]','recent');
  });

  await t.test('CC on the preview hides and shows captions without saving anything',async()=>{
    await t.openProject('Caption screens '+stamp);
    const before=(await api.get('projects/'+(await api.get('projects')).find(p=>p.title==='Caption screens '+stamp).id)).clips;
    const index=await t.evaluate(`[...document.querySelectorAll('.candidate')].indexOf(${card('Karaoke screen '+stamp)})`);
    await t.openEditor(index);
    await t.waitFor(measure,15,'preview caption');
    await t.evaluate(`(()=>{window.__writes=[]; const real=window.fetch; window.fetch=(url,init)=>{
      if (init?.method && init.method!=='GET') window.__writes.push([String(url),init.method]); return real(url,init);};})()`);
    const toggle=".editMonitor [data-cc-toggle]";
    t.equal(await t.evaluate(`document.querySelector('${toggle}')?.getAttribute('aria-pressed')`),'true','CC starts on');
    await t.clickSelector(toggle);
    await t.waitFor(`!document.querySelector('.editMonitor p.sourceCaption:not(.sourceOverlay)')`,5,'caption hidden');
    t.equal(await t.evaluate(`document.querySelector('${toggle}').getAttribute('aria-pressed')`),'false','CC off');
    await t.clickSelector(toggle);
    await t.waitFor(measure,5,'caption shown again');
    t.equal(await t.evaluate('window.__writes'),[],'no request writes anything');
    const after=(await api.get('projects/'+(await api.get('projects')).find(p=>p.title==='Caption screens '+stamp).id)).clips;
    t.equal(after.map(c=>[c.revision,c.timeline]),before.map(c=>[c.revision,c.timeline]),'clips unchanged');
  });

  // Sprint 21: a failed optional Gemini run after rule-based clips is a note, not the project's status.
  const jobs=async (project, rows)=>execFileSync(process.env.CLIPR_TEST_PYTHON,['-c',`import json,sqlite3,sys,time
db=sqlite3.connect(sys.argv[1])
for i,(kind,state,payload) in enumerate(json.loads(sys.argv[3])):
    db.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,1,?)",(sys.argv[2]+str(i),sys.argv[2],kind,json.dumps(payload),state,state,
               "Gemini returned 503" if state=="failed" else "done",time.time()+i))
db.commit()`,process.env.CLIPR_TEST_SANDBOX+'/studio/studio.sqlite3',project,JSON.stringify(rows)],{timeout:20000});
  const fine=await seedProject('Provider note '+stamp,{clips:[{title:'Rule pick '+stamp,startSeconds:2,endSeconds:12}]});
  await jobs(fine.id,[['transcript-highlights','completed',{selector:'deterministic'}],['analysis','failed',{}]]);
  const failed=await seedProject('Provider failed '+stamp);
  await jobs(failed.id,[['analysis','failed',{}]]);

  await t.test('a failed Gemini run after clips shows as a quiet note; a project with nothing else still reads Failed',async()=>{
    await t.open('/');
    const cardOf=title=>`[...document.querySelectorAll('.projectCard')].find(c=>c.textContent.includes(${JSON.stringify(title)}))`;
    await t.waitFor(`Boolean(${cardOf('Provider failed '+stamp)})`,30,'project cards');
    const read=title=>t.evaluate(`(()=>{const c=${cardOf(title)}; return {pill:c.querySelector('.statusPill').textContent.trim(),
      note:c.querySelector('[data-provider-issue]')?.textContent.trim()??null};})()`);
    const ok=await read('Provider note '+stamp);
    t.equal(ok.pill,'Completed','project with clips is not Failed');
    t.assert(/Gemini analysis unavailable/.test(ok.note||''),'provider note on the card: '+ok.note);
    t.equal(await read('Provider failed '+stamp),{pill:'Failed',note:null},'only a failed job: Failed');
    await t.openProject('Provider note '+stamp);
    const page=await t.evaluate(`({pill:document.querySelector('.projectMeta .statusPill').textContent.trim(),
      note:document.querySelector('.workHead ~ [data-provider-issue]')?.textContent.trim()??null,
      loud:Boolean(document.querySelector('.notice[data-provider-issue],.error[data-provider-issue]'))})`);
    t.equal(page.pill,'Completed','project page status');
    t.assert(/Gemini analysis unavailable/.test(page.note||'') && !page.loud,'quiet note on the project page: '+JSON.stringify(page));
  });
});
