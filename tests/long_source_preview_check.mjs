// Browser half of tests/long_source_preview_check.py: seek far into a long source and play from there, the way the
// highlight and story editors move their preview. Run it through that script, which serves the file.
import {writeFileSync} from "node:fs";
import {join} from "node:path";
import {suite, ARTIFACTS} from "./browser/driver.mjs";

const url = process.env.CLIPR_PREVIEW_URL;
const points = JSON.parse(process.env.CLIPR_PREVIEW_AT);
const results = [];

await suite("long-source-preview", async t => {
  await t.test("the source loads its length without reading the whole file", async () => {
    await t.send("Page.navigate",{url});
    await t.waitFor(`document.getElementById('v')?.readyState>=1`,30,"metadata");
    const seconds = await t.evaluate(`document.getElementById('v').duration`);
    t.assert(seconds>3600,"The source is not longer than an hour: "+seconds);
    results.push({durationSeconds:seconds});
  });
  for (const at of points) await t.test(`seeks to ${at} s and plays from there`, async () => {
    const sought = await t.evaluate(`new Promise(done => { const v=document.getElementById('v'); const began=performance.now();
      v.pause(); v.addEventListener('seeked',() => done({ms:Math.round(performance.now()-began),time:v.currentTime}),{once:true}); v.currentTime=${at}; })`,true);
    t.assert(Math.abs(sought.time-at)<.05,`Seek landed at ${sought.time}`);
    const played = await t.evaluate(`new Promise(done => { const v=document.getElementById('v'); v.play().then(() => setTimeout(() => { v.pause(); done(v.currentTime); },1500)); })`,true);
    t.assert(played>at+1 && played<at+2.5,`After 1.5 s of play the preview is at ${played}`);
    // The editors stop a preview at the end of its cut by comparing currentTime with the cut's source end.
    results.push({soughtSeconds:at,landedSeconds:sought.time,seekMs:sought.ms,afterPlayingSeconds:played});
    const shot = await t.send("Page.captureScreenshot",{format:"jpeg",quality:70});
    writeFileSync(join(ARTIFACTS,`preview-${at}.jpg`),Buffer.from(shot.data,"base64"));
  });
  writeFileSync(join(ARTIFACTS,"preview.json"),JSON.stringify(results,null,1));
  console.log(JSON.stringify(results));
});
