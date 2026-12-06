// Click-test of a review page written by `python -m engine.review_page`. Not part of the Studio regression suite:
// it opens a local file, never a Studio port. The answers it clicks are test input, saved under a name that says so,
// and must never be kept as ratings.
//
//   CLIPR_TEST_FIXTURE=none CLIPR_REVIEW_PAGE=<folder with review.html> CLIPR_TEST_ARTIFACTS=<scratch folder> node tests/review_page_check.mjs
import {writeFileSync, readFileSync} from "node:fs";
import {join, resolve} from "node:path";
import {pathToFileURL} from "node:url";
import {suite, ARTIFACTS} from "./browser/driver.mjs";

const folder = resolve(process.env.CLIPR_REVIEW_PAGE);
const url = pathToFileURL(join(folder,"review.html")).href;
const blank = JSON.parse(readFileSync(join(folder,"rating-sheet.json"),"utf8"));
const numbers = blank.clips.map(clip => clip.number);
const q = JSON.stringify;

await suite("review-page", async t => {
  const open = async () => { await t.send("Page.navigate",{url}); await t.waitFor(`document.getElementById('progress')?.textContent.includes('clips answered')`,15,"page script ran"); };

  await t.test("opens with every clip, a player each, and no model score, title or reason", async () => {
    await open();
    await t.evaluate(`localStorage.clear()`);
    await open();
    t.equal(await t.evaluate(`document.querySelectorAll('section').length`),numbers.length,"clip sections");
    t.equal(await t.evaluate(`document.querySelectorAll('section audio, section video').length`),numbers.length,"players");
    t.equal(await t.evaluate(`document.getElementById('progress').textContent`),`0 of ${numbers.length} clips answered`,"progress at the start");
    const shown = await t.evaluate(`document.body.innerText`);
    const comparison = JSON.parse(readFileSync(join(folder,"comparison.json"),"utf8"));
    for (const clip of comparison.clips) for (const run of clip.runs) {
      t.assert(!shown.includes(run.title),"A model title is shown: "+run.title);
      t.assert(!shown.includes(run.reason),"A model reason is shown");
    }
    // Nothing in the page, shown or not, says which run chose a clip or what wording that run used.
    const source = await t.evaluate(`document.documentElement.outerHTML`);
    for (const run of comparison.runs) {
      t.assert(!source.includes(run.run),"The page names a run: "+run.run);
      t.assert(!source.includes(run.prompt),"The page names a request wording: "+run.prompt);
    }
    t.assert(!/\brank\b|model score/i.test(shown),"The page mentions a rank or a model score");
  });

  await t.test("every clip loads and plays", async () => {
    for (const number of numbers) {
      const player = `document.querySelector('#clip-${number} audio, #clip-${number} video')`;
      await t.evaluate(`(${player}).load()`);
      await t.waitFor(`(${player}).readyState>=1 && (${player}).duration>0`,20,"metadata of clip "+number);
      const sheet = blank.clips.find(clip => clip.number===number);
      t.near(await t.evaluate(`(${player}).duration`),sheet.endSeconds-sheet.startSeconds,.15,"duration of clip "+number);
      await t.evaluate(`(${player}).play().then(() => true)`);
      await t.waitFor(`(${player}).currentTime>0.3`,15,"playback of clip "+number);
      await t.evaluate(`(${player}).pause()`);
    }
  });

  const choose = (number,name,value) => t.clickSelector(`#clip-${number} input[data-name="${name}"][value="${value}"]`);
  await t.test("answers are kept across a reload and the downloaded sheet has the expected form", async () => {
    await t.evaluate(`(() => { scrollTo(0,0); document.getElementById('reviewer').focus(); })()`);
    await t.typeText("CLICK TEST - not a rating");
    t.equal(await t.evaluate(`document.getElementById('reviewer').value`),"CLICK TEST - not a rating","reviewer as typed");
    for (const number of numbers) {
      await choose(number,"worthPosting",1+number%5);
      await choose(number,"firstThreeSeconds",5-number%5);
      await choose(number,"understoodAlone",number%2 ? "yes" : "no");
      await choose(number,"finishedThought",number%3 ? "yes" : "no");
    }
    await t.setValue(`#clip-${numbers[1]} select[data-name="sameTopicAs"]`,String(numbers[0]));
    await t.setValue(`#clip-${numbers[0]} textarea`,"note from the click test");
    t.equal(await t.evaluate(`document.getElementById('progress').textContent`),`${numbers.length} of ${numbers.length} clips answered`,"progress when all are answered");
    await open();
    t.equal(await t.evaluate(`document.getElementById('reviewer').value`),"CLICK TEST - not a rating","reviewer after a reload");
    t.equal(await t.evaluate(`document.getElementById('progress').textContent`),`${numbers.length} of ${numbers.length} clips answered`,"progress after a reload");
    t.equal(await t.evaluate(`document.querySelector('#clip-${numbers[2]} input[data-name="worthPosting"]:checked').value`),String(1+numbers[2]%5),"a score after a reload");
    t.equal(await t.evaluate(`document.querySelector('#clip-${numbers[1]} select').value`),String(numbers[0]),"same-topic choice after a reload");
    t.equal(await t.evaluate(`document.querySelector('#clip-${numbers[0]} textarea').value`),"note from the click test","note after a reload");
    await t.evaluate(`(() => { window.__saved = null; const make = URL.createObjectURL; URL.createObjectURL = blob => { blob.text().then(text => { window.__saved = text; }); return make.call(URL,blob); };
      HTMLAnchorElement.prototype.click = function() { window.__name = this.download; }; })()`);
    await t.clickSelector("#download");
    await t.waitFor(`window.__saved!==null`,10,"the sheet was produced");
    const sheet = JSON.parse(await t.evaluate(`window.__saved`));
    t.equal(await t.evaluate(`window.__name`),"rating-sheet-filled.json","download name");
    t.equal(sheet.reviewer,"CLICK TEST - not a rating","reviewer in the sheet");
    t.equal(sheet.clips.map(clip => [clip.number,clip.startSeconds,clip.endSeconds]),blank.clips.map(clip => [clip.number,clip.startSeconds,clip.endSeconds]),"clips in the sheet");
    for (const clip of sheet.clips)
      t.equal(clip.ratings,{worthPosting:1+clip.number%5,firstThreeSeconds:5-clip.number%5,understoodAlone:clip.number%2 ? "yes" : "no",
        finishedThought:clip.number%3 ? "yes" : "no",sameTopicAs:clip.number===numbers[1] ? numbers[0] : null},"ratings of clip "+clip.number);
    t.equal(sheet.clips[0].notes,"note from the click test","note in the sheet");
    writeFileSync(join(ARTIFACTS,"CLICK-TEST-not-a-rating.json"),JSON.stringify(sheet,null,1));
    await t.evaluate(`localStorage.clear()`);
  });
});
