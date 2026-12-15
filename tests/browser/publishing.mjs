// Publishing package (PUB-003): the workspace opened from a clip's preview, its text (written from saved answers that
// stand in for the model, tests/run_browser_regression.py PUBLISHING_ANSWERS), the thumbnail, the file name and the
// package. No provider is called: CLIPR_STUDIO_PUBLISHING_ANSWERS answers every generation in the sandbox.
//
// The clips are one-cut stories whose captions hold both sentences the saved answers quote as support.
import {existsSync, mkdirSync, readdirSync} from "node:fs";
import {join, resolve} from "node:path";
import {suite, seedProject, api, waitForExport, API, delay} from "./driver.mjs";

const SANDBOX = process.env.CLIPR_TEST_SANDBOX;
const q = JSON.stringify;
const EN = "We walked to the old market before sunrise";
const ML = "രാവിലെ ചന്തയിൽ നല്ല തിരക്കായിരുന്നു";
const MALAYALAM = /[ഀ-ൿ]/;
// What the saved answers hold (tests/run_browser_regression.py).
const EN_TITLES = ["A walk to the old market before sunrise","Why the old market is worth an early walk","Before sunrise at the old market"];
const EN_DESCRIPTION = "A short walk to the old market before sunrise. The market is already busy in the morning.";
const EN_PINNED = "When did you last walk to a market before sunrise?";
const ML_HEADLINE = "ചന്തയിലെ തിരക്ക്";

/** File names in a ZIP, read from its central directory. */
function zipEntries(buffer) {
  let end = buffer.length-22;
  while (end>=0 && buffer.readUInt32LE(end)!==0x06054b50) end--;
  if (end<0) throw Error("Not a ZIP: no end of central directory");
  const total = buffer.readUInt16LE(end+10);
  let at = buffer.readUInt32LE(end+16);
  const entries = [];
  for (let i=0; i<total; i++) {
    if (buffer.readUInt32LE(at)!==0x02014b50) throw Error("Bad ZIP central directory entry "+i);
    const name = buffer.readUInt16LE(at+28), extra = buffer.readUInt16LE(at+30), comment = buffer.readUInt16LE(at+32);
    entries.push({name:buffer.toString("utf8",at+46,at+46+name),bytes:buffer.readUInt32LE(at+24)});
    at += 46+name+extra+comment;
  }
  return entries;
}

await suite("publishing", async t => {
  const stamp = Date.now();
  const title = "Publishing "+stamp;
  const names = {main:"Pub main "+stamp,ml:"Pub Malayalam "+stamp,fail:"Pub failure "+stamp,media:"Pub media "+stamp,brand:"Pub brand "+stamp};
  const story = (name, start) => ({title:name,segments:[{startSeconds:start,endSeconds:start+6,
    captions:[{start:start+.2,end:start+2.8,text:EN},{start:start+3,end:start+5.8,text:ML}]}]});
  const seeded = await seedProject(title,{stories:[story(names.main,4),story(names.ml,14),story(names.fail,24),story(names.media,34),story(names.brand,44)]});
  const project = seeded.id;
  const ids = Object.fromEntries(Object.entries(names).map(([key,name]) => [key,seeded.clips.find(clip => clip.timeline.title===name).id]));
  const clipState = async id => (await api.get("projects/"+project)).clips.find(clip => clip.id===id);
  const publishing = id => api.get(`clips/${id}/publishing`);

  async function until(check, seconds, label) {
    let last;
    for (let i=0; i<seconds*4; i++) {
      last = await check();
      if (last) return last;
      await delay(250);
    }
    throw Error("Timed out waiting for: "+label);
  }
  /** Save a changed timeline or decision straight through the API, as the editor would. */
  async function patchClip(id, change = () => {}, decision = null) {
    const clip = await clipState(id);
    const timeline = structuredClone(clip.timeline);
    change(timeline);
    const response = await fetch(`${API}/api/clips/${id}`,{method:"PATCH",headers:{"content-type":"application/json"},
      body:JSON.stringify({revision:clip.revision,timeline,decision:decision ?? clip.decision})});
    if (!response.ok) throw Error(`PATCH clip ${id} -> ${response.status} ${(await response.text()).slice(0,300)}`);
  }

  // The media clip is approved and exported before the browser tests: the thumbnail and the package need its MP4.
  await patchClip(ids.media,() => {},"approved");
  await api.post(`clips/${ids.media}/render`,{consent:true});
  await waitForExport(project,ids.media,null,300);
  const exported = await clipState(ids.media);

  const card = name => `[...document.querySelectorAll('.candidate')].find(c => c.querySelector('h3')?.textContent===${q(name)})`;
  const cardButton = (name,text) => `[...(${card(name)}?.querySelectorAll('button') ?? [])].find(b => b.textContent.trim()===${q(text)})`;
  const value = selector => t.evaluate(`document.querySelector(${q(selector)})?.value ?? null`);
  const exists = selector => t.evaluate(`Boolean(document.querySelector(${q(selector)}))`);
  const phase = () => t.evaluate("document.querySelector('[data-publishing]')?.dataset.publishingState ?? null");
  const titles = () => t.evaluate("[0,1,2].map(i => document.querySelector(`[data-publishing-title=\"${i}\"]`)?.value ?? null)");

  async function previewClip(name) {
    await t.openProject(title);
    await t.waitFor(`(() => { const b = ${cardButton(name,"Preview")}; return Boolean(b) && !b.disabled; })()`,30,"Preview on card "+name);
    await t.evaluate(`${cardButton(name,"Preview")}.click()`);
    await t.waitFor(`document.querySelector('.preview .sectionHead .hint')?.textContent===${q(name)}`,15,"preview of "+name);
  }
  /** Open the workspace the way the owner does: project, clip preview, "Publishing package". */
  async function openWorkspace(name) {
    await previewClip(name);
    await t.clickSelector("[data-open-publishing]");
    await t.waitFor("Boolean(document.querySelector('[data-publishing] [data-publishing-title=\"0\"]'))",30,"publishing workspace");
  }
  /** Change a text field and wait until the debounced save reached the API. */
  async function settleSave(saved, label) {
    await until(saved,15,label+" saved through the API");
    await t.waitFor("document.querySelector('[data-publishing-saved]')?.dataset.publishingSaved==='saved'",15,"Saved shown after "+label);
  }
  async function chooseLanguage(id, language) {
    await t.setValue("[data-publishing-language]",language);
    await until(async () => (await publishing(id)).package.language===language,15,"language "+language);
    await t.waitFor(`document.querySelector('[data-publishing-language]').value===${q(language)}`,10,"language select shows "+language);
  }
  /** Press the generate (or Try again) button, answer the confirmation, and wait for the new text. */
  async function generate(id, answer, {button = "[data-publishing-generate]"} = {}) {
    const before = (await publishing(id)).package.generated?.at ?? 0;
    await t.waitFor(`(() => { const b = document.querySelector(${q(button)}); return Boolean(b) && !b.disabled; })()`,20,button+" enabled");
    await t.evaluate(`document.querySelector(${q(button)}).click()`);
    await t.waitFor("Boolean(document.querySelector('dialog[open][data-publishing-generate-dialog]'))",10,"consent dialog");
    const dialog = await t.evaluate(`(() => { const d = document.querySelector('dialog[open][data-publishing-generate-dialog]');
      return {text:d.innerText,keep:Boolean(d.querySelector('[data-publishing-generate-keep]')),replace:Boolean(d.querySelector('[data-publishing-generate-replace]')),
        confirm:Boolean(d.querySelector('[data-publishing-generate-confirm]'))}; })()`);
    await t.clickSelector(`dialog[open] [data-publishing-generate-${answer}]`);
    const state = await until(async () => {
      const now = await publishing(id);
      if (now.job?.state==="failed") throw Error("Generation failed: "+now.job.detail);
      return now.job?.state==="completed" && (now.package.generated?.at ?? 0)>before && now;
    },60,"generated text for "+id);
    await t.waitFor(`document.querySelector('[data-publishing-generated]')?.dataset.generatedAt===${q(String(state.package.generated.at))} &&
      document.querySelector('[data-publishing]').dataset.publishingState==='idle'`,20,"workspace shows the new text",
      "({state:document.querySelector('[data-publishing]')?.dataset.publishingState,at:document.querySelector('[data-publishing-generated]')?.dataset.generatedAt})");
    return {dialog,state};
  }
  async function setTheme(name) {
    await t.clickSelector(`.sidebar .appearance button[aria-label="${name} appearance"]`);
    await t.waitFor(`document.documentElement.classList.contains('dark')===${name==="Dark"}`,10,name+" theme applied");
  }

  // ------------------------------------------------------------------------------------------------ open
  await t.test("the export preview opens the publishing workspace; Back returns to the clips", async () => {
    await previewClip(names.main);
    t.equal(await t.evaluate("document.querySelector('[data-open-publishing]').textContent.trim()"),"Publishing package","entry button in the preview");
    t.assert(await t.evaluate("[...document.querySelectorAll('.preview .actions button')].some(b => /xport MP4$/.test(b.textContent.trim()))"),"Export MP4 button still present");
    await t.clickSelector("[data-open-publishing]");
    await t.waitFor("Boolean(document.querySelector('[data-publishing] [data-publishing-title=\"0\"]'))",30,"publishing workspace");
    t.equal(await t.evaluate("document.querySelector('.breadcrumbs strong').textContent"),"Publishing","breadcrumb");
    t.equal(await t.evaluate("document.querySelector('[data-publishing]').dataset.publishing"),ids.main,"workspace is for the previewed clip");
    t.equal(await titles(),["","",""],"no text before anything is written");
    t.equal(await t.evaluate("[...document.querySelector('[data-publishing-platform]').options].map(o => o.textContent)"),["YouTube Shorts"],"platforms offered");
    t.equal(await t.evaluate("[...document.querySelector('[data-publishing-language]').options].map(o => o.value)"),["ml","en","mixed"],"languages offered");
    t.assert(await exists("[data-publishing-no-media]"),"a clip without an export says to export first");
    t.assert(await t.evaluate("document.querySelector('[data-publishing-zip]').disabled && document.querySelector('[data-publishing-folder]').disabled"),"package needs the export");
    t.assert(!(await t.evaluate("document.querySelector('[data-publishing-field=\"description\"]').disabled")),"text can be prepared without an export");
    t.equal(await t.evaluate("document.querySelector('[data-publishing-generate]').textContent.trim()"),"Write text with Gemini","generate label before any text");
    await t.clickSelector("[data-publishing-back]");
    await t.waitFor("!document.querySelector('[data-publishing]') && Boolean(document.querySelector('.candidate'))",10,"back on the clip list");
    t.assert(await exists(".preview [data-open-publishing]"),"the preview is still open after coming back");
  });

  // ------------------------------------------------------------------------------------------- generate
  await t.test("writing the text asks first, then fills titles, description, hashtags, tags and pinned comment", async () => {
    await openWorkspace(names.main);
    await chooseLanguage(ids.main,"en");
    const {dialog,state} = await generate(ids.main,"confirm");
    t.assert(/Google/.test(dialog.text) && /One request/.test(dialog.text) && /words/.test(dialog.text),"dialog says what is sent: "+dialog.text);
    t.equal([dialog.confirm,dialog.keep,dialog.replace],[true,false,false],"nothing edited: one way forward, no keep or replace");
    t.equal(await titles(),EN_TITLES,"three titles");
    const description = await value('[data-publishing-field="description"]');
    t.assert(description.startsWith(EN_DESCRIPTION),"description written: "+description);
    t.equal(await value('[data-publishing-field="hashtags"]'),"#market #morningwalk #sunrise #shorts","hashtags, the brand's own last");
    t.equal(await value('[data-publishing-field="tags"]'),"old market, morning walk, sunrise","tags");
    t.equal(await value('[data-publishing-field="keywords"]'),"old market morning\nwalk before sunrise\nbusy market","suggested search phrases");
    t.equal(await value('[data-publishing-field="pinnedComment"]'),EN_PINNED,"pinned comment");
    t.equal(await t.evaluate("[...document.querySelectorAll('[data-publishing-headline-suggestion]')].map(e => e.value)"),
      ["Market before sunrise","The old market walk","Busy before sunrise"],"thumbnail headline suggestions");
    t.assert(await t.evaluate("document.body.innerText.includes('Suggestions only. Clipr has no search-volume data.')"),"search phrases carry their caveat");
    t.assert(await t.evaluate("document.body.innerText.includes('Attribution credits the source. It is not permission to use the material.')"),"attribution carries its caveat");
    t.equal(state.package.edited,[],"generated text is not marked as edited");
    t.equal(await t.evaluate("document.querySelector('[data-publishing-generate]').textContent.trim()"),"Write again","generate label once text exists");
    t.equal(await t.evaluate("document.querySelector('[data-publishing-warnings]')?.innerText.includes('Check before publishing') ?? null"),
      state.package.generated.warnings.length ? true : null,"warnings listed exactly when the generation has some");
    t.equal((await clipState(ids.main)).revision,seeded.clips.find(clip => clip.id===ids.main).revision,"writing text leaves the clip's revision alone");
  });

  await t.test("Malayalam: the language choice gives Malayalam text in Malayalam-marked fields", async () => {
    await openWorkspace(names.ml);
    await chooseLanguage(ids.ml,"ml");
    await generate(ids.ml,"confirm");
    const written = await titles();
    t.assert(written.every(text => MALAYALAM.test(text)),"every title has Malayalam letters: "+q(written));
    t.equal(await t.evaluate("document.querySelector('[data-publishing-title=\"0\"]').lang"),"ml","title field is marked Malayalam");
    t.assert(MALAYALAM.test(await value('[data-publishing-field="description"]')),"description in Malayalam");
    t.assert(MALAYALAM.test(await value('[data-publishing-field="pinnedComment"]')),"pinned comment in Malayalam");
    t.assert((await value('[data-publishing-field="hashtags"]')).split(" ").every(tag => tag.startsWith("#")),"every hashtag starts with #");
  });

  // ---------------------------------------------------------------------------------------------- edits
  const mine = "My own title "+stamp;
  await t.test("an edited title is saved, marked as edited by you, and survives a full page reload", async () => {
    await openWorkspace(names.main);
    t.assert(!(await exists('[data-publishing-edited="titles"]')),"not marked before the edit");
    await t.setValue('[data-publishing-title="0"]',mine);
    await settleSave(async () => (await publishing(ids.main)).package.fields.titles[0]===mine,"title");
    t.equal((await publishing(ids.main)).package.edited,["titles"],"only the titles are marked as edited");
    await t.waitFor("Boolean(document.querySelector('[data-publishing-edited=\"titles\"]'))",10,"Edited by you tag");
    t.equal(await t.evaluate("document.querySelector('[data-publishing-edited=\"titles\"]').textContent"),"Edited by you","tag text");
    await openWorkspace(names.main);                       // a full reload: openProject navigates to the dashboard first
    t.equal((await titles())[0],mine,"title after reload");
    t.assert(await exists('[data-publishing-edited="titles"]'),"still marked after reload");
  });

  await t.test("writing again offers Keep my edits or Replace my edits; keeping preserves the title and updates the rest", async () => {
    await openWorkspace(names.main);
    await chooseLanguage(ids.main,"ml");
    const {dialog,state} = await generate(ids.main,"keep");
    t.equal([dialog.confirm,dialog.keep,dialog.replace],[false,true,true],"both explicit choices, no silent default");
    t.assert(/Titles/.test(dialog.text),"the edited field is named: "+dialog.text);
    t.equal(await titles(),[mine,EN_TITLES[1],EN_TITLES[2]],"titles kept as they were, the edit included");
    t.assert(MALAYALAM.test(await value('[data-publishing-field="description"]')),"description rewritten in Malayalam");
    t.assert(MALAYALAM.test(await value('[data-publishing-field="pinnedComment"]')),"pinned comment rewritten in Malayalam");
    t.equal([state.package.edited,state.package.generated.kept],[["titles"],["titles"]],"the API records what was kept");
    t.assert(await exists('[data-publishing-edited="titles"]'),"the title is still marked as edited");
  });

  await t.test("Copy puts one field on the clipboard and Copy all a paste-ready block", async () => {
    await openWorkspace(names.main);
    // Headless Chrome has no clipboard permission: the page's clipboard call is captured instead.
    await t.evaluate(`(() => { window.__copied = []; const write = async text => { window.__copied.push(text); };
      if (navigator.clipboard) Object.defineProperty(navigator.clipboard,'writeText',{configurable:true,value:write});
      else Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:write}}); })()`);
    await t.clickSelector('[data-publishing-copy="title-0"]');
    await t.waitFor("window.__copied.length===1",5,"title copied");
    t.equal(await t.evaluate("window.__copied[0]"),mine,"copied title");
    await t.waitFor("document.querySelector('[data-publishing-copy=\"title-0\"]').textContent.trim()==='Copied'",5,"Copied confirmation");
    await t.clickSelector('[data-publishing-copy="description"]');
    await t.waitFor("window.__copied.length===2",5,"description copied");
    const fields = (await publishing(ids.main)).package.fields;
    t.equal(await t.evaluate("window.__copied[1]"),fields.description.trim(),"copied description");
    await t.clickSelector("[data-publishing-copy-all]");
    await t.waitFor("window.__copied.length===3",5,"everything copied");
    t.equal(await t.evaluate("window.__copied[2]"),[["Title",mine],["Description",fields.description.trim()],["Hashtags",fields.hashtags.join(" ")],
      ["Tags",fields.tags.join(", ")],["Pinned comment",fields.pinnedComment.trim()]].map(([heading,text]) => heading+"\n"+text).join("\n\n"),"Copy all block");
    await t.waitFor("document.querySelector('[data-publishing-copy-all]').textContent.trim()==='Copied'",5,"Copy all confirmation");
  });

  // -------------------------------------------------------------------------------------------- failure
  await t.test("a refused generation shows the reason, and Try again writes the text once the clip has words", async () => {
    await openWorkspace(names.fail);
    await chooseLanguage(ids.fail,"en");
    // The clip loses its captions after the workspace loaded (the project has no transcript): the API refuses with 409.
    await patchClip(ids.fail,timeline => { timeline.segments[0].captions = []; });
    await t.clickSelector("[data-publishing-generate]");
    await t.clickSelector("dialog[open] [data-publishing-generate-confirm]");
    await t.waitFor("Boolean(document.querySelector('[data-publishing-error]'))",20,"error notice");
    t.assert(/no captions/.test(await t.evaluate("document.querySelector('[data-publishing-error]').innerText")),"the API's reason is shown");
    t.equal(await phase(),"failed","workspace state");
    t.equal(await titles(),["","",""],"nothing was written");
    t.equal((await publishing(ids.fail)).package.generated,null,"nothing stored");
    await patchClip(ids.fail,timeline => { timeline.segments[0].captions = [{start:24.2,end:26.8,text:EN},{start:27,end:29.8,text:ML}]; });
    t.equal(await t.evaluate("document.querySelector('[data-publishing-retry]').textContent.trim()"),"Try again","retry offered");
    await generate(ids.fail,"confirm",{button:"[data-publishing-retry]"});
    t.equal(await titles(),EN_TITLES,"titles after Try again");
    t.assert(!(await exists("[data-publishing-error]")),"error cleared");
  });

  // ---------------------------------------------------------------------------------------------- stale
  await t.test("after the clip's words change, the text is marked out of date and the owner's edit is still there", async () => {
    await patchClip(ids.main,timeline => { timeline.segments[0].captions[0].text = EN+" today"; });
    t.equal((await publishing(ids.main)).stale.metadata,true,"the API reports stale text");
    await openWorkspace(names.main);
    await t.waitFor("Boolean(document.querySelector('[data-publishing-stale]'))",10,"stale notice");
    t.assert(/changed after this text was written/.test(await t.evaluate("document.querySelector('[data-publishing-stale]').innerText")),"the reason is shown");
    t.assert(await exists("[data-publishing-stale] [data-publishing-generate-stale]"),"the notice offers to write again");
    t.equal((await titles())[0],mine,"edited title kept");
    t.assert(await exists('[data-publishing-edited="titles"]'),"still marked as edited");
  });

  // ------------------------------------------------------------------------------------------ thumbnail
  await t.test("thumbnail: frames load, a frame and a Malayalam headline make a 1080 × 1920 image that survives a reload", async () => {
    await openWorkspace(names.media);
    t.assert(await exists("[data-publishing-video]"),"the exported video is shown");
    t.assert(/1080 × 1920/.test(await t.evaluate("document.querySelector('[data-publishing-export]').innerText")),"export facts show the resolution");
    await t.waitFor("document.querySelector('[data-publishing-frames]')?.dataset.publishingFrames==='ready'",90,"candidate frames",
      "document.querySelector('[data-publishing-frames]')?.outerHTML.slice(0,300)");
    const offered = await t.evaluate(`[...document.querySelectorAll('[data-publishing-frame]')].map(b => ({index:Number(b.dataset.publishingFrame),
      checked:b.getAttribute('aria-checked')==='true',recommended:'recommended' in b.dataset,labelled:b.innerText.includes('Recommended')}))`);
    t.assert(offered.length>=1,"at least one candidate frame");
    t.equal(offered.filter(frame => frame.checked).map(frame => [frame.recommended,frame.labelled]),[[true,true]],"the recommended frame is preselected and labelled");
    await t.waitFor("[...document.querySelectorAll('[data-publishing-frame] img')].every(i => i.complete && i.naturalWidth>0)",30,"frame pictures");
    const pick = offered.find(frame => !frame.checked) ?? offered[0];
    await t.clickSelector(`[data-publishing-frame="${pick.index}"]`);
    await t.waitFor(`document.querySelector('[data-publishing-frame="${pick.index}"]').getAttribute('aria-checked')==='true'`,5,"chosen frame selected");
    const frames = await api.get(`clips/${ids.media}/publishing/frames`);
    const seconds = frames.frames.find(frame => frame.index===pick.index).seconds;
    await t.setValue("[data-publishing-headline]",ML_HEADLINE);
    await t.clickSelector("[data-publishing-make-thumbnail]");
    const natural = "(() => { const i = document.querySelector('[data-publishing-thumbnail]'); return i && i.complete && i.naturalWidth ? [i.naturalWidth,i.naturalHeight] : null; })()";
    t.equal(await t.waitFor(natural,90,"thumbnail image","document.querySelector('[data-publishing-thumbnail-error]')?.innerText ?? null"),[1080,1920],"thumbnail size");
    const state = await publishing(ids.media);
    t.equal([state.hasThumbnail,state.package.thumbnail.headline,state.package.thumbnail.frameSeconds,state.stale.thumbnail],[true,ML_HEADLINE,seconds,false],"saved thumbnail");
    t.assert(/download=1/.test(await t.evaluate("document.querySelector('[data-publishing-thumbnail-download]').getAttribute('href')")),"Download JPEG link");
    const download = await fetch(`${API}/api/clips/${ids.media}/publishing/thumbnail?download=1`);
    t.equal([download.status,download.headers.get("content-type")],[200,"image/jpeg"],"JPEG served");
    t.assert(/\.jpg/.test(download.headers.get("content-disposition") ?? ""),"JPEG download is named: "+download.headers.get("content-disposition"));
    await openWorkspace(names.media);                      // full reload
    t.equal(await t.waitFor(natural,60,"thumbnail after reload"),[1080,1920],"thumbnail still there after a reload");
    t.equal(await value("[data-publishing-headline]"),ML_HEADLINE,"headline prefilled from the saved thumbnail");
    t.equal(await t.evaluate("document.querySelector('[data-publishing-headline]').lang"),"ml","headline field is marked Malayalam (the brand's default language)");
  });

  // ------------------------------------------------------------------------------------------- filename
  const mediaHeader = id => t.evaluate(`fetch('/api/clips/${id}/media?v=${exported.mediaVersion}&download=1',{headers:{Range:'bytes=0-0'}}).then(r => [r.ok,r.headers.get('content-disposition')])`);
  async function rename(text) {
    await t.focus("[data-publishing-filename]");
    await t.setValue("[data-publishing-filename]",text);
    await t.blur();
  }
  const unicodeName = "ചന്തയിലെ തിരക്ക് final";
  await t.test("file name: a custom name is saved and the MP4 download carries it; a Malayalam name works; empty restores the default", async () => {
    await openWorkspace(names.media);
    const start = (await publishing(ids.media)).filename;
    t.equal([start.custom,start.stem],["",start.default],"the default name is used until one is typed");
    t.equal(await value("[data-publishing-filename]"),start.default,"field shows the default stem");
    t.assert(await t.evaluate("document.body.innerText.includes('Used for the MP4, thumbnail, captions and text files. Changing it does not re-export the video.')"),"hint");
    await rename("My upload name");
    await until(async () => (await publishing(ids.media)).filename.custom==="My upload name",15,"custom name saved");
    let [ok,header] = await mediaHeader(ids.media);
    t.assert(ok && header?.includes('filename="My upload name.mp4"'),"download named after the custom name: "+header);
    t.assert(await t.evaluate("[...document.querySelectorAll('[data-publishing-contents] code')].map(c => c.textContent).includes('My upload name.mp4')"),"package contents use the name");
    await rename("");
    await until(async () => { const now = (await publishing(ids.media)).filename; return now.custom==="" && now.stem===start.default; },15,"default restored");
    await t.waitFor(`document.querySelector('[data-publishing-filename]').value===${q(start.default)}`,10,"field shows the default again");
    await rename(unicodeName);
    const saved = await until(async () => { const now = (await publishing(ids.media)).filename; return now.custom && now; },15,"Malayalam name saved");
    t.equal(saved.stem,unicodeName.normalize("NFC"),"Malayalam name kept as typed");
    [ok,header] = await mediaHeader(ids.media);
    t.assert(ok && header?.includes("filename*=UTF-8''"+encodeURIComponent(saved.stem+".mp4")),"download carries the Malayalam name: "+header);
    // The export preview shows the same name, and its existing actions are still there.
    await t.clickSelector("[data-publishing-back]");
    await t.waitFor(`document.querySelector('[data-export-filename]')?.value===${q(saved.stem)}`,15,"file name in the export preview");
    const link = await t.evaluate("(() => { const a = [...document.querySelectorAll('.preview .actions a')].find(e => e.textContent.trim()==='Download MP4'); return a ? [a.getAttribute('href'),a.hasAttribute('download')] : null; })()");
    t.equal(link,[`/api/clips/${ids.media}/media?v=${exported.mediaVersion}&download=1`,true],"Download MP4 link");
    t.assert(await t.evaluate("[...document.querySelectorAll('.preview .actions button')].some(b => /xport MP4$/.test(b.textContent.trim()))"),"export button still present");
    t.assert(await exists(".preview [data-reveal-export]"),"Show in folder still present");
  });

  // -------------------------------------------------------------------------------------------- package
  await t.test("package: the ZIP is named after the file name and holds the files listed; a folder copy is written", async () => {
    await openWorkspace(names.media);
    const state = await publishing(ids.media);
    const stem = state.filename.stem;
    t.equal(stem,unicodeName.normalize("NFC"),"the custom name from the previous test");
    const expected = [".mp4",...(state.hasThumbnail ? [".jpg"] : []),...(state.hasCaptions ? [".srt"] : []),".json",".txt"].map(extension => stem+extension);
    t.equal(await t.evaluate("[...document.querySelectorAll('[data-publishing-contents] code')].map(c => c.textContent)"),expected,"contents listed with their final names");
    // Let the hidden download link save into the sandbox instead of the profile's Downloads folder.
    const downloads = join(SANDBOX,"downloads-publishing");
    mkdirSync(downloads,{recursive:true});
    try { await t.send("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloads}); } catch {}
    await t.clickSelector("[data-publishing-zip]");
    await t.waitFor("document.querySelector('[data-publishing-package-result]')?.dataset.publishingPackageResult==='zip'",60,"ZIP built",
      "document.querySelector('[data-publishing-package-error]')?.innerText ?? null");
    t.equal(await t.evaluate("document.querySelector('[data-publishing-package-result]').dataset.packageStem"),stem,"package stem");
    const response = await fetch(`${API}/api/clips/${ids.media}/publishing/package/download`);
    t.equal(response.status,200,"ZIP served");
    const header = response.headers.get("content-disposition") ?? "";
    t.assert(header.includes("filename*=UTF-8''"+encodeURIComponent(stem+".zip")),"ZIP download carries the same stem: "+header);
    const entries = zipEntries(Buffer.from(await response.arrayBuffer()));
    t.equal(entries.map(entry => entry.name).sort(),expected.map(name => `${stem}/${name}`).sort(),"ZIP entries");
    t.equal(entries.find(entry => entry.name.endsWith(".mp4")).bytes,state.export.bytes,"the MP4 in the ZIP is the exported file's size");
    await t.clickSelector("[data-publishing-folder]");
    await t.waitFor("Boolean(document.querySelector('[data-publishing-package-folder]'))",60,"folder package",
      "document.querySelector('[data-publishing-package-error]')?.innerText ?? null");
    const folder = await t.evaluate("document.querySelector('[data-publishing-package-folder]').textContent");
    t.assert(resolve(folder).startsWith(resolve(SANDBOX)),"the folder package stays inside the sandbox: "+folder);
    t.assert(existsSync(folder),"folder exists: "+folder);
    t.equal(readdirSync(folder).sort(),[...expected].sort(),"files in the folder");
    t.assert(await exists("[data-publishing-reveal]"),"Show in folder offered");   // not pressed: it would open the file manager
  });

  await t.test("no publishing action re-exported or changed the clip", async () => {
    await openWorkspace(names.media);
    await chooseLanguage(ids.media,"en");
    await generate(ids.media,"confirm");
    const now = await clipState(ids.media);
    t.equal([now.revision,now.mediaVersion,now.hasMedia,now.decision],[exported.revision,exported.mediaVersion,true,"approved"],
      "revision and export unchanged after text, thumbnail, file name and packages");
    t.equal(now.timeline,exported.timeline,"timeline unchanged");
    t.equal((await api.get("projects/"+project)).jobs.filter(job => job.kind==="render").length,1,"no further render ran");
  });

  // ---------------------------------------------------------------------------------------------- brand
  await t.test("Settings: a brand profile's default hashtags are used by the next generation", async () => {
    await t.open("/");
    await t.click("Settings",".nav");
    await t.waitFor("Boolean(document.querySelector('[data-brand-profiles] [data-brand-name]'))",20,"brand profiles panel");
    t.equal(await value("[data-brand-name]"),"Second Cut Studio","the starting profile");
    t.equal(await value("[data-brand-hashtags]"),"#shorts","its default hashtags");
    await t.setValue("[data-brand-hashtags]","#shorts #secondcut");
    await t.clickSelector("[data-brand-save]");
    await t.waitFor("document.querySelector('[data-brand-note]')?.textContent==='Saved.'",15,"profile saved");
    const brands = (await api.get("publishing/brands")).brands;
    t.equal(brands.find(brand => brand.isDefault).defaultHashtags,["#shorts","#secondcut"],"saved hashtags");
    await openWorkspace(names.brand);
    await chooseLanguage(ids.brand,"en");
    await generate(ids.brand,"confirm");
    t.equal(await value('[data-publishing-field="hashtags"]'),"#market #morningwalk #sunrise #shorts #secondcut","the new default hashtag is in the text");
    t.assert((await value('[data-publishing-field="description"]')).includes("#secondcut"),"and in the description's hashtag line");
  });

  await t.test("Settings: a new brand profile can be created, chosen for a clip, and deleted after confirming", async () => {
    await t.open("/");
    await t.click("Settings",".nav");
    await t.waitFor("Boolean(document.querySelector('[data-brand-profiles] [data-brand-new]'))",20,"brand profiles panel");
    const name = "Temporary brand "+stamp;
    await t.clickSelector("[data-brand-new]");
    await t.setValue("[data-brand-name]",name);
    await t.clickSelector("[data-brand-save]");
    const made = await until(async () => (await api.get("publishing/brands")).brands.find(brand => brand.name===name),15,"profile created");
    await t.waitFor(`document.querySelector('[data-brand-select]').value===${q(made.id)}`,10,"the new profile is open");
    await openWorkspace(names.brand);
    t.assert(await t.evaluate(`[...document.querySelector('[data-publishing-brand]').options].some(o => o.value===${q(made.id)})`),"the workspace offers the new profile");
    await t.open("/");
    await t.click("Settings",".nav");
    await t.waitFor("Boolean(document.querySelector('[data-brand-select]'))",20,"brand profiles panel");
    await t.setValue("[data-brand-select]",made.id);
    await t.waitFor(`document.querySelector('[data-brand-name]').value===${q(name)}`,10,"profile opened");
    await t.clickSelector("[data-brand-delete]");
    t.equal((await api.get("publishing/brands")).brands.some(brand => brand.id===made.id),true,"nothing is deleted before confirming");
    await t.clickSelector("[data-brand-delete-yes]");
    await until(async () => !(await api.get("publishing/brands")).brands.some(brand => brand.id===made.id),15,"profile deleted");
  });

  // ------------------------------------------------------------------------------------------- overflow
  const OVERFLOW = `(() => {
    const limit = document.documentElement.clientWidth, past = [];
    for (const e of document.querySelectorAll('[data-publishing], [data-publishing] *')) {
      if (e.closest('svg') && e.tagName.toLowerCase()!=='svg') continue;
      const r = e.getBoundingClientRect();
      if (!r.width || !r.height || getComputedStyle(e).visibility!=='visible') continue;
      if ((r.right>limit+1 || r.left<-1) && past.length<12)
        past.push(e.tagName.toLowerCase()+(typeof e.className==='string' && e.className ? '.'+e.className.trim().split(/\\s+/).join('.') : '')+' ['+Math.round(r.left)+'..'+Math.round(r.right)+' of '+limit+']');
    }
    return {innerWidth,clientWidth:limit,scrollWidth:document.documentElement.scrollWidth,bodyScrollWidth:document.body.scrollWidth,past};
  })()`;
  for (const theme of ["Light","Dark"]) {
    await t.test(`no horizontal overflow of the workspace in ${theme} at 768, 1280 and 1440 wide`, async () => {
      const problems = [];
      try {
        await openWorkspace(names.media);
        await setTheme(theme);
        await t.waitFor("document.querySelector('[data-publishing-frames]')?.dataset.publishingFrames==='ready'",90,"candidate frames");
        for (const [width,height] of [[768,900],[1280,800],[1440,900]]) {
          await t.viewport(width,height);
          await t.waitFor(`innerWidth===${width} && innerHeight===${height}`,10,`viewport ${width}x${height}`);
          await delay(300);
          const found = await t.evaluate(OVERFLOW);
          await t.shot(`publishing-${theme.toLowerCase()}-${width}.jpg`);
          if (found.scrollWidth>found.clientWidth || found.bodyScrollWidth>found.clientWidth)
            problems.push(`${width}: the page scrolls sideways (html ${found.scrollWidth}, body ${found.bodyScrollWidth}, clientWidth ${found.clientWidth})`);
          for (const item of found.past) problems.push(`${width}: extends past the viewport: ${item}`);
          const columns = await t.evaluate("getComputedStyle(document.querySelector('.pubGrid')).gridTemplateColumns.split(' ').length");
          if (columns!==(width<=1050 ? 1 : 2)) problems.push(`${width}: ${columns} column(s)`);
        }
      } finally {
        await t.viewport(1366,768);
        await t.waitFor("innerWidth===1366 && innerHeight===768",10,"default viewport");
        if (theme==="Dark") await setTheme("Light");
      }
      t.assert(!problems.length,`${problems.length} overflow problem(s):\n${problems.join("\n")}`);
    });
  }
});
