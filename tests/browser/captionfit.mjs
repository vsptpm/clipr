// CAP-023: the Malayalam caption font setting and font-aware fitting in the preview. Generated footage only.
import {suite,api,seedProject} from './driver.mjs';

await suite('captionfit',async t=>{
  const stamp=Date.now();
  const title='Caption fit '+stamp;
  const LONG='മന്നാൻ ഒൻപത് കാണിമാ പിതാ അദ്ദേഹത്തോടൊപ്പം ഉണ്ടേ';
  const JOINED='സമൂഹമാണ്ത്തശ്മാണ്ടായിരുന്നില്ലോ';
  const MIXED='Kerala യിലെ tribal സമൂഹം ഇവിടെ താമസിക്കുന്നു';
  const project=await seedProject(title,{stories:[{title:'Fit story '+stamp,segments:[
    {startSeconds:5,endSeconds:9,captionAppearance:{template:'minimal'},captions:[{start:5,end:9,text:LONG}]},
    {startSeconds:20,endSeconds:24,captionAppearance:{template:'minimal'},captions:[{start:20,end:24,text:JOINED}]},
    {startSeconds:40,endSeconds:44,captionAppearance:{template:'minimal'},captions:[{start:40,end:44,text:MIXED}]}]}]});
  const story=async()=>(await api.get('projects/'+project.id)).clips[0];
  const fonts=await api.get('settings/caption-fonts');
  const rail=i=>t.evaluate(`document.querySelectorAll(".storySegments li button")[${i}].click()`);
  // The caption as drawn: its font, drawn size, line count and where its text sits on the 1080 px canvas.
  const drawn=`(() => { const s=document.querySelector('.sourceMonitor .sourceCaption:not(.sourceOverlay)'); if (!s) return null;
    const m=document.querySelector('.sourceMonitor').getBoundingClientRect(), r=document.createRange(); r.selectNodeContents(s);
    const rects=[...r.getClientRects()].filter(x=>x.width>0), k=1080/m.width;
    return {font:s.dataset.captionFont, size:Number(s.dataset.captionDrawnSize), lines:Number(s.dataset.captionLines), text:s.innerText,
      left:Math.round((Math.min(...rects.map(x=>x.left))-m.left)*k), right:Math.round((Math.max(...rects.map(x=>x.right))-m.left)*k)}; })()`;
  const shown=async label=>{ await t.waitFor(`Boolean(${drawn})`,10,'caption drawn: '+label); return t.evaluate(drawn); };

  await t.test('a clip without the setting is drawn with the earlier fitting, and the setting offers both fonts',async()=>{
    await t.openProject(title);
    await t.openEditor(0);
    await t.click('Captions','.inspector [role=tab]');
    await t.waitFor("Boolean(document.querySelector('[data-malayalam-font]'))",10,'font setting');
    t.equal((await shown('earlier')).font,'earlier','no font named: laid out as before');
    const options=await t.evaluate("[...document.querySelectorAll('[data-malayalam-font] option')].map(o=>[o.value,o.textContent.trim(),o.disabled])");
    t.equal(options.map(o=>o[0]),['','noto','sangam'],'the earlier fitting and both fonts');
    t.assert(/Noto Sans Malayalam SemiBold/.test(options[1][1]) && /Malayalam Sangam MN Bold/.test(options[2][1]),'named: '+JSON.stringify(options));
    t.equal(options.slice(1).map(o=>!o[2]),[fonts.installed.noto,fonts.installed.sangam],'a font that is not installed cannot be chosen');
  });

  for (const font of ['noto','sangam']) {
    if (!fonts.installed[font]) { console.log(`  skip  captionfit > ${font} is not installed on this computer`); continue; }
    await t.test(`${font}: lines are fitted inside the caption margins, two at most, and only an unbreakable word is drawn smaller`,async()=>{
      await t.setValue('[data-malayalam-font]',font);
      await rail(0);
      await t.waitFor(`${drawn}?.font==='${font}'`,10,'preview in the chosen font');
      const long=await shown('long');
      t.assert(long.lines===2 && long.size===60,'two lines at the template size: '+JSON.stringify(long));
      t.assert(long.left>=113 && long.right<=912,'inside the 115–910 px safe area: '+JSON.stringify(long));
      t.equal(long.text.replace(/\s+/g,' '),LONG,'every word, in order');
      await rail(1);
      await t.waitFor(`${drawn}?.text===${JSON.stringify(JOINED)}`,10,'joined word shown');
      const joined=await shown('joined');
      t.assert(joined.lines===1 && joined.left>=113 && joined.right<=912,'the unbreakable word fits the safe area: '+JSON.stringify(joined));
      if (font==='noto') t.assert(joined.size<60 && joined.size>=36,'drawn smaller, never below 60%: '+joined.size);
      else t.equal(joined.size,60,'fits at full size in the narrower font');
      await rail(2);
      await t.waitFor(`(${drawn}?.text ?? '').startsWith('Kerala')`,10,'mixed caption shown');
      const mixed=await shown('mixed');
      t.assert(mixed.lines<=2 && mixed.size===60 && mixed.left>=113 && mixed.right<=912,'mixed English and Malayalam fitted: '+JSON.stringify(mixed));
      await rail(0);
    });
  }

  await t.test('saving the font changes only the appearance: cues, times and text are kept',async()=>{
    const before=await story();
    const chosen=await t.evaluate("document.querySelector('[data-malayalam-font]').value");
    await t.click('Save changes');
    await t.waitFor("!document.querySelector('.editorPanels') && document.querySelectorAll('.candidate').length>0",15,'saved');
    const after=await story();
    t.equal(after.timeline.segments.map(s=>s.captionAppearance.malayalamFont),chosen ? [chosen,chosen,chosen] : [null,null,null].map(()=>undefined),'one font for the whole clip');
    t.equal(after.timeline.segments.map(s=>s.captions),before.timeline.segments.map(s=>s.captions),'captions unchanged');
    t.equal(after.timeline.segments.map(s=>[s.startSeconds,s.endSeconds]),[[5,9],[20,24],[40,44]],'cut times unchanged');
  });
});
