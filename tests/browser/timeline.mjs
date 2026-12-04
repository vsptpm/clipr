// Timeline editing regression suite: block widths, reordering, trimming (bounds, speeds, ripple), ruler scrubbing,
// zoom, numeric editing and the guarantee that no invalid timeline can be saved.
// Run through tests/run_browser_regression.py, or directly with the sandbox env (printed by `python tests/run_browser_regression.py --serve`).
import {suite, seedProject, api, API, CTRL, SHIFT, delay} from "./driver.mjs";

const SOURCE = 60;       // fixture length in seconds
const MINIMUM_CUT = .5;  // shortest source range a story trim handle leaves (story-editor.tsx)
const MINIMUM_CLIP = 1;  // shortest highlight, and shortest whole story, that the server saves (studio/api.py validate)
const FRAME = 1/30;
const q = JSON.stringify;
const round2 = value => Math.round(value*100)/100;
const clockSeconds = text => { const [m,s] = text.split(":"); return Number(m)*60+Number(s); };

await suite("timeline", async t => {
  const stamp = Date.now();
  const names = {
    highlight:"TL highlight "+stamp, widths:"TL widths "+stamp, reorder:"TL reorder "+stamp, bounds:"TL bounds "+stamp,
    speeds:"TL speeds "+stamp, ripple:"TL ripple "+stamp, numeric:"TL numeric "+stamp, invalid:"TL invalid "+stamp, short:"TL short "+stamp,
  };
  const threeSpeeds = () => [{startSeconds:5,endSeconds:15},{startSeconds:20,endSeconds:30,playbackSpeed:2},
    {startSeconds:40,endSeconds:50,playbackSpeed:.5}];
  const project = await seedProject("Timeline "+stamp,{
    clips:[{title:names.highlight,startSeconds:10,endSeconds:20}],
    stories:[
      {title:names.widths,segments:[{startSeconds:0,endSeconds:10},{startSeconds:20,endSeconds:52}]},
      {title:names.reorder,segments:[{startSeconds:0,endSeconds:4},{startSeconds:10,endSeconds:18},{startSeconds:30,endSeconds:42}]},
      {title:names.bounds,segments:[{startSeconds:30,endSeconds:40},{startSeconds:2,endSeconds:12},
        {startSeconds:50,endSeconds:58},{startSeconds:20,endSeconds:30}]},
      {title:names.speeds,segments:threeSpeeds()},
      {title:names.ripple,segments:[{startSeconds:4,endSeconds:14},...threeSpeeds().slice(1)]},
      {title:names.numeric,segments:[{startSeconds:10,endSeconds:20},{startSeconds:30,endSeconds:40},{startSeconds:45,endSeconds:50}]},
      {title:names.invalid,segments:[{startSeconds:10,endSeconds:20},{startSeconds:30,endSeconds:40}]},
      {title:names.short,segments:[{startSeconds:10,endSeconds:13}]},
    ],
  });

  // ---------- helpers ----------
  const saved = async title => (await api.get("projects/"+project.id)).clips.find(clip => clip.timeline.title===title);
  const SAVE = `[...document.querySelectorAll('.editorBar button')].find(b => b.textContent.trim()==='Save changes')`;
  const VIDEO_READY = `(() => { const v = document.querySelector('.editMonitor video'); return Boolean(v) && v.readyState>=1 && !v.seeking; })()`;
  /** The story draft has a validated server mapping (Save enabled) and the preview can seek. */
  const STORY_READY = `(() => { const s = ${SAVE}; return Boolean(s) && !s.disabled && ${VIDEO_READY}; })()`;
  /** Let React commit what the last real input event scheduled: two animation frames and a task. */
  const painted = () => t.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(done,0))))");
  const settled = async (story = true) => { await painted(); await t.waitFor(story ? STORY_READY : VIDEO_READY,20,"validated timeline"); };

  async function openClip(title, story = true) {
    await t.openProject(project.title);
    const index = await t.waitFor(`(() => { const i = [...document.querySelectorAll('.candidate')].findIndex(c => c.querySelector('h3')?.textContent.trim()===${q(title)}); return i<0 ? null : String(i); })()`,15,"clip card "+title);
    await t.openEditor(Number(index));
    await t.waitFor(`document.querySelector('.editorBar h1')?.textContent.trim()===${q(title)}`,15,"editor for "+title);
    await settled(story);
    await t.evaluate("document.querySelector('.timelinePanel').scrollIntoView({block:'end'})");
  }

  /** Everything the editor shows about the timeline, read from the DOM. */
  async function snap() {
    const raw = await t.evaluate(`(() => {
      const track = document.querySelector('.storyTrack').getBoundingClientRect();
      const tracks = document.querySelector('.rulerTracks').getBoundingClientRect();
      const save = ${SAVE};
      const field = label => { const hit = [...document.querySelectorAll('.inspectorPanel:not([hidden]) label')].find(e => e.textContent.trim().startsWith(label));
        return hit ? hit.querySelector('input').value : null; };
      return {
        rail:[...document.querySelectorAll('.storySegments li')].map(li => ({selected:li.querySelector('button').getAttribute('aria-pressed')==='true',
          lines:[...li.querySelectorAll('small')].map(s => s.textContent)})),
        blocks:[...document.querySelectorAll('.storyTrack .segmentBlock')].map(b => { const r = b.getBoundingClientRect(); return {
          x:r.left,w:r.width,basis:parseFloat(b.style.flexBasis),selected:b.dataset.selected==='true',
          label:b.querySelector('strong').textContent,src:b.querySelector('small').textContent,
          description:b.querySelector('.segmentBody').getAttribute('aria-description')}; }),
        track:{x:track.left,w:track.width},tracks:{x:tracks.left,w:tracks.width},
        total:document.querySelector('.timelinePanel h2 small').textContent,
        readout:document.querySelector('.timeReadout').textContent,
        heading:document.querySelector('.editorBar span')?.textContent,
        undo:!document.querySelector('[aria-label=Undo]').disabled,redo:!document.querySelector('[aria-label=Redo]').disabled,
        save:Boolean(save) && !save.disabled,
        alert:document.querySelector('form.editorWorkspace > p[role=alert]')?.textContent ?? "",
        loading:document.querySelector('.editMonitor .loadingState')?.textContent ?? "",
        start:field("Source start (s)"),end:field("Source end (s)"),speed:field("Playback speed"),
        zoom:document.querySelector('select[aria-label="Timeline zoom"]').value,
      };
    })()`);
    const readout = /Output (\S+) · Source (\S+)/.exec(raw.readout);
    return {...raw,
      output:readout ? clockSeconds(readout[1]) : NaN,source:readout ? clockSeconds(readout[2]) : NaN,
      totalSeconds:raw.total.includes(":") ? clockSeconds(raw.total.split(" ")[0]) : parseFloat(raw.total),
      segments:raw.rail.map(item => {
        const range = /Source (\S+)–(\S+)/.exec(item.lines[0] ?? "");
        const out = /Output ([\d.]+) s(?: at ([\d.]+)×)?/.exec(item.lines[1] ?? "");
        return {start:range ? clockSeconds(range[1]) : NaN,end:range ? clockSeconds(range[2]) : NaN,
          out:out ? Number(out[1]) : NaN,speed:out?.[2] ? Number(out[2]) : 1,selected:item.selected};
      }),
      blockRanges:raw.blocks.map(block => { const m = /src (\S+)–(\S+)/.exec(block.src); return m ? [clockSeconds(m[1]),clockSeconds(m[2])] : null; }),
      blockDurations:raw.blocks.map(block => parseFloat(block.description)),
    };
  }
  const ranges = state => state.segments.map(item => [item.start,item.end]);
  const handle = (index, edge) => `.storyTrack .segmentBlock:nth-child(${index+1}) .trimHandle.${edge}`;
  const body = index => `.storyTrack .segmentBlock:nth-child(${index+1}) .segmentBody`;

  /** Real mouse drag of an element by dx pixels. Returns the track geometry the gesture started with. */
  async function dragBy(selector, dx, steps = 14) {
    const r = await t.rect(selector);
    const from = {x:Math.round(r.cx),y:Math.round(r.cy)};
    t.assert(from.x+dx>=1 && from.x+dx<=1364 && from.y>0 && from.y<767,`drag target off screen: ${selector} ${from.x}+${dx},${from.y}`);
    await t.drag(from,{x:from.x+dx,y:from.y},steps);
    await painted();
  }
  /** Source seconds a handle should move for a drag of dx pixels, per segment-track.tsx. */
  const sourceDelta = (state, dx, speed) => dx/state.track.w*state.blockDurations.reduce((sum,value) => sum+value,0)*speed;

  async function setField(label, value) {
    const selector = await t.labelled(label);
    t.assert(selector,"field "+label+" not found");
    await t.setValue(selector,value);
    await painted();
  }
  const selectSegment = async index => {
    await t.evaluate(`document.querySelectorAll('.storySegments li button')[${index}].click()`);
    await t.waitFor(`document.querySelectorAll('.storySegments li button')[${index}].getAttribute('aria-pressed')==='true'`,5,"segment "+(index+1)+" selected");
  };
  async function nudge(selector, direction, shift = false, times = 1) {
    await t.focus(selector);
    for (let i=0; i<times; i++)
      await t.key(direction>0 ? "ArrowRight" : "ArrowLeft",{vk:direction>0 ? 39 : 37,modifiers:shift ? SHIFT : 0});
    await painted();
  }
  async function saveAndClose() {
    await t.waitFor(STORY_READY,20,"timeline validated before save");
    await t.click("Save changes",".editorBar button");
    await t.waitFor("!document.querySelector('.editorPanels')",20,"editor closed after save");
  }
  /** A persisted story must be inside the source, forwards, at a legal speed, with a consistent mapping. */
  function assertValidStory(timeline, label) {
    t.assert(timeline.segments.length>=1 && timeline.segments.length<=8,label+": segment count");
    let output = 0;
    timeline.segments.forEach((segment,index) => {
      const speed = segment.playbackSpeed ?? 1;
      t.assert(Number.isFinite(segment.startSeconds) && Number.isFinite(segment.endSeconds) && segment.startSeconds>=0 &&
        segment.endSeconds<=SOURCE && segment.endSeconds>segment.startSeconds,`${label}: segment ${index+1} range ${segment.startSeconds}-${segment.endSeconds}`);
      t.assert(speed>=.5 && speed<=2,`${label}: segment ${index+1} speed ${speed}`);
      const cut = timeline.mapping.segments[index];
      t.equal(cut.id,segment.id,label+": mapping order");
      t.assert(cut.durationSeconds>0,`${label}: segment ${index+1} has no output duration`);
      t.near(cut.durationSeconds,(segment.endSeconds-segment.startSeconds)/speed,FRAME+.01,`${label}: segment ${index+1} output duration`);
      t.near(cut.outputStartSeconds,output,.001,`${label}: segment ${index+1} output start`);
      output = cut.outputEndSeconds;
    });
    t.near(timeline.mapping.durationSeconds,output,.001,label+": total");
  }
  const scrubTo = async (state, seconds, from = null) => {
    const strip = await t.rect(".rulerLabels");
    const x = seconds => Math.round(state.tracks.x+state.tracks.w*seconds/state.totalSeconds);
    const y = Math.round(strip.cy);
    const end = x(seconds), start = from===null ? end-40 : x(from);
    await t.drag({x:start,y},{x:end,y},10);
    await painted();
    // The output second the pointer really ended on, given whole pixels.
    return Math.min(state.totalSeconds,Math.max(0,(end-state.tracks.x)/state.tracks.w*state.totalSeconds));
  };
  const videoTime = () => t.evaluate("document.querySelector('.editMonitor video').currentTime");

  // ---------- tests ----------
  await t.test("block widths follow output duration (10 s + 32 s -> 23.8% / 76.2%), also after a 2x and a 0.5x speed", async () => {
    await openClip(names.widths);
    let state = await snap();
    t.equal(ranges(state),[[0,10],[20,52]],"seeded source ranges");
    const check = (state, durations, label) => {
      const total = durations.reduce((a,b) => a+b,0);
      durations.forEach((duration,index) => {
        t.near(state.blockDurations[index],duration,FRAME+.01,`${label}: block ${index+1} output seconds`);
        t.near(state.blocks[index].basis,100*duration/total,.15,`${label}: block ${index+1} flex-basis %`);
        t.near(100*state.blocks[index].w/state.track.w,100*duration/total,.5,`${label}: block ${index+1} rendered width %`);
      });
      t.near(state.totalSeconds,total,FRAME+.01,label+": total output");
    };
    check(state,[10,32],"1x");
    t.near(state.blocks[0].basis,23.81,.15,"10 s of 42 s");
    t.near(state.blocks[1].basis,76.19,.15,"32 s of 42 s");

    await selectSegment(1);
    await setField("Playback speed","2");
    await settled();
    state = await snap();
    t.equal(state.segments[1].speed,2,"rail shows 2x");
    check(state,[10,16],"second segment at 2x");

    await selectSegment(0);
    await setField("Playback speed","0.5");
    await settled();
    state = await snap();
    check(state,[20,16],"first segment at 0.5x");
    t.equal(ranges(state),[[0,10],[20,52]],"speed changes leave source ranges alone");
  });

  await t.test("dragging a block reorders rail, blocks and the saved timeline; a click or a tiny drag does not", async () => {
    await openClip(names.reorder);
    let state = await snap();
    t.equal(ranges(state),[[0,4],[10,18],[30,42]],"seeded order");
    t.assert(!state.undo,"nothing to undo before the drag");

    // A press and release without movement selects the block and keeps the order.
    const second = await t.rect(body(1));
    await t.mouseClick(Math.round(second.cx),Math.round(second.cy));
    await painted();
    state = await snap();
    t.equal(ranges(state),[[0,4],[10,18],[30,42]],"click keeps order");
    t.assert(state.blocks[1].selected && state.segments[1].selected,"click selects the block");
    // Movement under the 4 px threshold is still a click.
    await dragBy(body(0),3,3);
    state = await snap();
    t.equal(ranges(state),[[0,4],[10,18],[30,42]],"3 px drag keeps order");
    t.assert(!state.undo,"no history entry without a reorder");

    // First block onto the last one: A B C -> B C A.
    const last = await t.rect(body(2)), first = await t.rect(body(0));
    await t.drag({x:Math.round(first.cx),y:Math.round(first.cy)},{x:Math.round(last.cx),y:Math.round(last.cy)},16);
    await settled();
    state = await snap();
    t.equal(ranges(state),[[10,18],[30,42],[0,4]],"rail order after dragging first block to the end");
    t.equal(state.blockRanges,[[10,18],[30,42],[0,4]],"block order after dragging first block to the end");
    t.equal(state.blocks.map(block => block.label.split(" ")[0]),["1","2","3"],"blocks renumbered");
    t.assert(state.undo,"reorder is undoable");
    t.near(state.totalSeconds,24,.05,"total unchanged by reorder");
    [8,12,4].forEach((seconds,index) => t.near(state.blocks[index].basis,100*seconds/24,.2,`width of block ${index+1} follows its segment`));

    // Second block onto the first: B C A -> C B A.
    const target = await t.rect(body(0)), moving = await t.rect(body(1));
    await t.drag({x:Math.round(moving.cx),y:Math.round(moving.cy)},{x:Math.round(target.cx),y:Math.round(target.cy)},16);
    await settled();
    state = await snap();
    t.equal(ranges(state),[[30,42],[10,18],[0,4]],"rail order after dragging second block to the front");
    t.equal(state.blockRanges,[[30,42],[10,18],[0,4]],"block order after dragging second block to the front");
    t.assert(!(await t.evaluate("document.querySelector('.storyTrack').hasAttribute('data-reordering')")),"reorder indicator cleared");

    await saveAndClose();
    const clip = await saved(names.reorder);
    t.equal(clip.timeline.segments.map(item => [item.startSeconds,item.endSeconds]),[[30,42],[10,18],[0,4]],"saved segment order");
    t.equal(clip.timeline.segments.map(item => item.id),["segment-3","segment-2","segment-1"],"saved segment ids");
    t.equal(clip.timeline.mapping.segments.map(cut => round2(cut.outputStartSeconds)),[0,12,20],"saved output starts");
    assertValidStory(clip.timeline,"saved reorder");
  });

  await t.test("trim handles stop at source 0, at the source end (60) and 0.5 s before the opposite edge, by drag and by keyboard", async () => {
    await openClip(names.bounds);
    let state = await snap();
    t.equal(ranges(state),[[30,40],[2,12],[50,58],[20,30]],"seeded ranges");
    const perSecond = state.track.w/state.totalSeconds;

    // Start of [2,12] dragged left by well over 2 s of source.
    let dx = -Math.round(5*perSecond);
    t.assert(sourceDelta(state,dx,1)<-4,"gesture asks for more than the 2 s available");
    await dragBy(handle(1,"start"),dx);
    await settled();
    state = await snap();
    t.equal(ranges(state)[1],[0,12],"start clamps at 0");
    await nudge(handle(1,"start"),-1);
    await nudge(handle(1,"start"),-1,true);
    await delay(250); // no observable change is expected: give a wrong edit time to appear
    state = await snap();
    t.equal(ranges(state)[1],[0,12],"keyboard cannot move the start below 0");
    t.assert(state.save && !state.alert,"timeline still valid at the lower bound");

    // End of [50,58] dragged right by well over 2 s of source.
    dx = Math.round(5*state.track.w/state.totalSeconds);
    t.assert(sourceDelta(state,dx,1)>4,"gesture asks for more than the 2 s available");
    await dragBy(handle(2,"end"),dx);
    await settled();
    state = await snap();
    t.equal(ranges(state)[2],[50,SOURCE],"end clamps at the source duration");
    await nudge(handle(2,"end"),1);
    await nudge(handle(2,"end"),1,true);
    await delay(250);
    state = await snap();
    t.equal(ranges(state)[2],[50,SOURCE],"keyboard cannot move the end past the source duration");

    // End of [30,40] dragged left across its own start.
    const firstEnd = await t.rect(handle(0,"end"));
    dx = -Math.round(firstEnd.cx-2);
    t.assert(sourceDelta(state,dx,1)<-9.7,"gesture crosses the start edge");
    await dragBy(handle(0,"end"),dx);
    await settled();
    state = await snap();
    t.equal(ranges(state)[0],[30,30+MINIMUM_CUT],"end stops 0.5 s after the start");
    t.near(state.segments[0].out,MINIMUM_CUT,FRAME+.01,"shortest cut is 0.5 s of output");
    await nudge(handle(0,"end"),-1);
    await nudge(handle(0,"end"),-1,true);
    await delay(250);
    state = await snap();
    t.equal(ranges(state)[0],[30,30.5],"keyboard cannot shorten below the minimum cut from the end");
    await nudge(handle(0,"start"),1);
    await nudge(handle(0,"start"),1,true);
    await delay(250);
    state = await snap();
    t.equal(ranges(state)[0],[30,30.5],"keyboard cannot shorten below the minimum cut from the start");

    // Start of the last segment [20,30] dragged right across its own end.
    const lastStart = await t.rect(handle(3,"start"));
    dx = Math.round(1363-lastStart.cx);
    t.assert(sourceDelta(state,dx,1)>9.7,"gesture crosses the end edge");
    await dragBy(handle(3,"start"),dx);
    await settled();
    state = await snap();
    t.equal(ranges(state)[3],[29.5,30],"start stops 0.5 s before the end");
    t.assert(state.blockDurations.every(value => value>0),"no zero-length block on the track");
    t.assert(state.save && !state.alert,"clamped timeline validates");

    await saveAndClose();
    const clip = await saved(names.bounds);
    t.equal(clip.timeline.segments.map(item => [item.startSeconds,item.endSeconds]),[[30,30.5],[0,12],[50,60],[29.5,30]],"saved clamped ranges");
    assertValidStory(clip.timeline,"saved bounds");
  });

  await t.test("trimming by a known pixel distance at 1x, 2x and 0.5x gives the right source change and output duration", async () => {
    await openClip(names.speeds);
    let state = await snap();
    t.equal(ranges(state),[[5,15],[20,30],[40,50]],"seeded ranges");
    t.equal(state.segments.map(item => item.speed),[1,2,.5],"seeded speeds");
    t.equal(state.segments.map(item => item.out),[10,5,20],"seeded output durations");
    const speeds = [1,2,.5];
    // [segment, edge, pixels]
    for (const [index,edge,dx] of [[0,"end",-90],[1,"end",-60],[2,"start",120],[1,"start",-45],[0,"start",70],[2,"end",-150]]) {
      const before = await snap();
      const origin = before.segments[index][edge];
      const expected = round2(origin+sourceDelta(before,dx,speeds[index]));
      await dragBy(handle(index,edge),dx);
      await settled();
      const after = await snap();
      const label = `segment ${index+1} (${speeds[index]}x) ${edge} dragged ${dx}px`;
      t.near(after.segments[index][edge],expected,.03,label+": source time");
      t.assert(Math.abs(after.segments[index][edge]-origin)>1,label+": moved by more than a second");
      const length = after.segments[index].end-after.segments[index].start;
      t.near(after.segments[index].out,length/speeds[index],FRAME+.01,label+": rail output duration");
      t.near(after.blockDurations[index],length/speeds[index],FRAME+.01,label+": block output duration");
      t.equal(after.blockRanges[index],[after.segments[index].start,after.segments[index].end],label+": block label matches rail");
      const other = edge==="start" ? "end" : "start";
      t.equal(after.segments[index][other],before.segments[index][other],label+": opposite edge untouched");
      before.segments.forEach((item,i) => { if (i!==index) t.equal([after.segments[i].start,after.segments[i].end,after.segments[i].out],[item.start,item.end,item.out],label+`: segment ${i+1} untouched`); });
      const total = after.segments.reduce((sum,item) => sum+(item.end-item.start)/item.speed,0);
      t.near(after.totalSeconds,total,3*FRAME+.01,label+": total output");
      after.blocks.forEach((block,i) => t.near(block.basis,100*after.blockDurations[i]/after.blockDurations.reduce((a,b) => a+b,0),.15,label+`: block ${i+1} width`));
    }
    t.assert((await snap()).undo,"drags are undoable");
  });

  await t.test("keyboard nudge on trim handles moves 0.1 s, Shift 1 s, and output follows the segment speed", async () => {
    await openClip(names.speeds);
    // 2x segment [20,30]: end handle.
    await nudge(handle(1,"end"),1);
    await settled();
    let state = await snap();
    t.near(state.segments[1].end,30.1,.001,"ArrowRight on end: +0.1 s");
    t.near(state.segments[1].out,10.1/2,FRAME+.01,"2x output after +0.1 s");
    await nudge(handle(1,"end"),-1,true);
    await settled();
    state = await snap();
    t.near(state.segments[1].end,29.1,.001,"Shift+ArrowLeft on end: -1 s");
    t.near(state.segments[1].out,9.1/2,FRAME+.01,"2x output after -1 s");
    // 0.5x segment [40,50]: start handle.
    await nudge(handle(2,"start"),-1);
    await settled();
    state = await snap();
    t.near(state.segments[2].start,39.9,.001,"ArrowLeft on start: -0.1 s");
    t.near(state.segments[2].out,10.1/.5,FRAME+.01,"0.5x output after -0.1 s");
    await nudge(handle(2,"start"),1,true);
    await settled();
    state = await snap();
    t.near(state.segments[2].start,40.9,.001,"Shift+ArrowRight on start: +1 s");
    t.near(state.segments[2].out,9.1/.5,FRAME+.01,"0.5x output after +1 s");
    // 1x segment [5,15]: three quick nudges.
    await nudge(handle(0,"start"),1,false,3);
    await settled();
    state = await snap();
    t.near(state.segments[0].start,5.3,.001,"three ArrowRight: +0.3 s");
    t.near(state.segments[0].out,9.7,FRAME+.01,"1x output after +0.3 s");
    t.equal(state.output,0,"arrow keys on a handle do not move the playhead");
    t.equal(ranges(state),[[5.3,15],[20,29.1],[39.9+1,50]].map(pair => pair.map(round2)),"only the nudged edges changed");
  });

  await t.test("left trims ripple: later segments keep their source ranges and shift by the change in output duration", async () => {
    await openClip(names.ripple);
    let state = await snap();
    t.equal(ranges(state),[[4,14],[20,30],[40,50]],"seeded ranges");
    const offsets = state => state.blocks.map(block => (block.x-state.track.x)/state.track.w*state.totalSeconds);
    [0,10,15].forEach((start,index) => t.near(offsets(state)[index],start,.15,`seeded block ${index+1} output start`));

    // Trim the 1x segment's start to the right: it gets shorter, the others move earlier.
    await dragBy(handle(0,"start"),111);
    await settled();
    state = await snap();
    const first = state.segments[0];
    t.assert(first.start>6 && first.start<8.5,"first start moved right by about 3 s, got "+first.start);
    t.equal(first.end,14,"first end unchanged");
    t.equal(ranges(state).slice(1),[[20,30],[40,50]],"later source ranges unchanged after first trim");
    t.equal(state.segments.slice(1).map(item => item.out),[5,20],"later output durations unchanged after first trim");
    const firstOut = 14-first.start;
    [0,firstOut,firstOut+5].forEach((start,index) => t.near(offsets(state)[index],start,.15,`block ${index+1} output start after first trim`));
    t.near(state.totalSeconds,firstOut+25,2*FRAME+.01,"total after first trim");

    // Trim the 2x segment's start to the left: it gets longer, the third moves later by half the source change.
    await dragBy(handle(1,"start"),-52);
    await settled();
    state = await snap();
    const second = state.segments[1];
    t.assert(second.start<19 && second.start>14,"second start moved left, got "+second.start);
    t.equal(second.end,30,"second end unchanged");
    t.equal(ranges(state)[0],[first.start,14],"earlier segment unchanged by second trim");
    t.equal(ranges(state)[2],[40,50],"third source range unchanged by second trim");
    const secondOut = (30-second.start)/2;
    t.near(second.out,secondOut,FRAME+.01,"second output duration");
    [0,firstOut,firstOut+secondOut].forEach((start,index) => t.near(offsets(state)[index],start,.15,`block ${index+1} output start after second trim`));

    // Selecting a segment moves the playhead to its output start: the readout shows the rippled position.
    await selectSegment(2);
    await t.waitFor(`/Source 0:40\\.00/.test(document.querySelector('.timeReadout').textContent) && ${VIDEO_READY}`,10,"playhead at third segment");
    state = await snap();
    t.near(state.output,firstOut+secondOut,FRAME+.02,"third segment output start in the readout");
    t.near(await videoTime(),40,.02,"preview at the third segment's unchanged source start");
    await selectSegment(1);
    await t.waitFor(`${VIDEO_READY} && Math.abs(document.querySelector('.editMonitor video').currentTime-${second.start})<.05`,10,"playhead at second segment");
    state = await snap();
    t.near(state.output,firstOut,FRAME+.02,"second segment output start in the readout");

    await saveAndClose();
    const clip = await saved(names.ripple);
    t.equal(clip.timeline.segments.map(item => [item.startSeconds,item.endSeconds]),[[first.start,14],[second.start,30],[40,50]],"saved source ranges");
    const cuts = clip.timeline.mapping.segments;
    t.near(cuts[1].outputStartSeconds,firstOut,FRAME+.001,"saved second output start");
    t.near(cuts[2].outputStartSeconds,firstOut+secondOut,2*FRAME+.001,"saved third output start");
    t.near(cuts[2].durationSeconds,20,.001,"saved third duration unchanged");
    assertValidStory(clip.timeline,"saved ripple");
  });

  await t.test("ruler scrubbing maps output time to source time in each segment (1x, inside 2x, 0.5x) and clamps at the end", async () => {
    await openClip(names.speeds);
    const state = await snap();
    t.near(state.totalSeconds,35,.01,"total output");
    // cut: [outputStart, sourceStart, speed]
    const source = output => { const [from,start,speed] = output<10 ? [0,5,1] : output<15 ? [10,20,2] : [15,40,.5]; return start+(output-from)*speed; };
    for (const [target,from] of [[4,null],[12,2],[13.7,null],[25,12],[7.3,30]]) {
      const output = await scrubTo(state,target,from);
      const expected = source(output);
      await t.waitFor(`${VIDEO_READY} && Math.abs(document.querySelector('.editMonitor video').currentTime-${expected})<.03`,10,
        `preview at source ${expected.toFixed(2)} for output ${output.toFixed(2)}`);
      const now = await snap();
      t.near(now.output,output,.02,`readout output for scrub to ${target}`);
      t.near(now.source,expected,.03,`readout source for scrub to ${target}`);
      t.near(await videoTime(),expected,.03,`video time for scrub to ${target}`);
      const playhead = await t.evaluate(`(() => { const p = document.querySelector('.rulerPlayhead').getBoundingClientRect(), r = document.querySelector('.rulerTracks').getBoundingClientRect(); return (p.left-r.left)/r.width; })()`);
      t.near(playhead*state.totalSeconds,output,.15,`playhead line for scrub to ${target}`);
      t.near(Number(await t.evaluate(`document.querySelector('input[aria-label="Timeline playhead"]').value`)),output,.02,`range input for scrub to ${target}`);
    }
    // Dragging past the right end stops at the total and at the last segment's source end.
    const strip = await t.rect(".rulerLabels");
    await t.drag({x:Math.round(state.tracks.x+state.tracks.w*.8),y:Math.round(strip.cy)},{x:Math.min(1364,Math.round(state.tracks.x+state.tracks.w+12)),y:Math.round(strip.cy)},8);
    await t.waitFor(`${VIDEO_READY} && Math.abs(document.querySelector('.editMonitor video').currentTime-50)<.03`,10,"preview at the last source end");
    let now = await snap();
    t.near(now.output,35,.02,"output clamps at the total");
    t.near(now.source,50,.02,"source clamps at the last segment end");
    // And past the left end at zero.
    await t.drag({x:Math.round(state.tracks.x+state.tracks.w*.2),y:Math.round(strip.cy)},{x:Math.max(1,Math.round(state.tracks.x-12)),y:Math.round(strip.cy)},8);
    await t.waitFor(`${VIDEO_READY} && Math.abs(document.querySelector('.editMonitor video').currentTime-5)<.03`,10,"preview at the first source start");
    now = await snap();
    t.equal([now.output,now.source],[0,5],"output clamps at zero");
    t.assert(!now.undo && now.save,"scrubbing is not an edit");
    t.equal(ranges(now),[[5,15],[20,30],[40,50]],"scrubbing leaves the timeline alone");
  });

  await t.test("zooming the timeline changes only the drawing: fields, order, total, history and dirty state stay, and trims stay proportional", async () => {
    await openClip(names.speeds);
    const before = await snap();
    const data = state => ({segments:state.segments,blockRanges:state.blockRanges,blockDurations:state.blockDurations,
      basis:state.blocks.map(block => block.basis),labels:state.blocks.map(block => block.label),total:state.total,
      start:state.start,end:state.end,speed:state.speed,undo:state.undo,redo:state.redo,save:state.save,alert:state.alert,
      heading:state.heading,readout:state.readout});
    t.equal(before.zoom,"100","starts at 100%");
    for (const zoom of [200,400,150,300,100]) {
      await t.setValue('select[aria-label="Timeline zoom"]',zoom);
      await t.waitFor(`Math.abs(document.querySelector('.storyTrack').getBoundingClientRect().width-document.querySelector('.rulerScroll').clientWidth*${zoom/100})<3`,5,`track drawn at ${zoom}%`);
      const now = await snap();
      t.equal(now.zoom,String(zoom),"zoom control");
      t.equal(data(now),data(before),`timeline data at ${zoom}%`);
      now.blocks.forEach((block,index) => t.near(block.w/now.track.w,before.blocks[index].w/before.track.w,.005,`block ${index+1} proportion at ${zoom}%`));
    }
    // Leaving now asks nothing: zoom did not mark the draft as changed.
    await t.click("Back to clips");
    await t.waitFor("!document.querySelector('.editorPanels')",10,"editor closed without a discard prompt");
    t.assert(!(await t.evaluate("Boolean(document.querySelector('dialog[open]'))")),"no unsaved-changes dialog after zooming only");
    const clip = await saved(names.speeds);
    t.equal(clip.revision,project.clips.find(item => item.id===clip.id).revision,"revision untouched");
    t.equal(clip.timeline.segments.map(item => [item.startSeconds,item.endSeconds,item.playbackSpeed ?? 1]),[[5,15,1],[20,30,2],[40,50,.5]],"stored timeline untouched");

    // A trim at 200% uses the zoomed track width, so the edit still follows the pointer.
    await openClip(names.speeds);
    await t.setValue('select[aria-label="Timeline zoom"]',200);
    await t.waitFor(`Math.abs(document.querySelector('.storyTrack').getBoundingClientRect().width-document.querySelector('.rulerScroll').clientWidth*2)<3`,5,"track drawn at 200%");
    const zoomed = await snap();
    const expected = round2(15+sourceDelta(zoomed,-120,1));
    await dragBy(handle(0,"end"),-120);
    await settled();
    let after = await snap();
    t.near(after.segments[0].end,expected,.03,"1x end dragged -120px at 200%");
    t.near(15-after.segments[0].end,120/before.track.w*35/2,.1,"half the source change the same drag makes at 100%");
    const origin = after.segments[1].end, expectedFast = round2(origin+sourceDelta(after,-80,2));
    await dragBy(handle(1,"end"),-80);
    await settled();
    after = await snap();
    t.near(after.segments[1].end,expectedFast,.03,"2x end dragged -80px at 200%");
    t.equal(after.zoom,"200","zoom kept while editing");
  });

  await t.test("numeric source start/end and Move earlier / Move later edit the timeline and are saved", async () => {
    await openClip(names.numeric);
    let state = await snap();
    t.equal(ranges(state),[[10,20],[30,40],[45,50]],"seeded ranges");
    t.equal([state.start,state.end,state.speed],["10","20","1"],"inspector shows the first segment");
    const moveState = () => t.evaluate(`[document.querySelector('[aria-label="Move earlier"]').disabled,document.querySelector('[aria-label="Move later"]').disabled]`);
    t.equal(await moveState(),[true,false],"first segment cannot move earlier");

    await setField("Source start (s)","12.5");
    await settled();
    await setField("Source end (s)","18.25");
    await settled();
    state = await snap();
    t.equal(ranges(state)[0],[12.5,18.25],"rail after numeric edit");
    t.equal(state.blockRanges[0],[12.5,18.25],"block after numeric edit");
    t.near(state.segments[0].out,5.75,FRAME+.01,"output after numeric edit");
    t.near(state.totalSeconds,20.75,2*FRAME+.01,"total after numeric edit");
    t.near(state.blocks[0].basis,100*5.75/20.75,.3,"width after numeric edit");
    t.assert(state.undo,"numeric edit is undoable");

    await selectSegment(1);
    state = await snap();
    t.equal([state.start,state.end],["30","40"],"inspector follows the selection");
    await setField("Source end (s)","36");
    await settled();
    await setField("Playback speed","2");
    await settled();
    state = await snap();
    t.equal(ranges(state)[1],[30,36],"second segment end edited");
    t.near(state.segments[1].out,3,FRAME+.01,"second segment output at 2x");

    // Move the selected (second) segment later, then the last-but-one earlier twice.
    await t.clickSelector('[aria-label="Move later"]');
    await settled();
    state = await snap();
    t.equal(ranges(state),[[12.5,18.25],[45,50],[30,36]],"Move later");
    t.assert(state.segments[2].selected,"selection follows the moved segment");
    t.equal(await moveState(),[false,true],"last segment cannot move later");
    await t.clickSelector('[aria-label="Move earlier"]');
    await settled();
    await t.clickSelector('[aria-label="Move earlier"]');
    await settled();
    state = await snap();
    t.equal(ranges(state),[[30,36],[12.5,18.25],[45,50]],"Move earlier twice");
    t.equal(state.blockRanges,[[30,36],[12.5,18.25],[45,50]],"blocks follow the buttons");
    t.equal(await moveState(),[true,false],"first position reached");
    t.equal([state.start,state.end,state.speed],["30","36","2"],"inspector still on the moved segment");

    await saveAndClose();
    const clip = await saved(names.numeric);
    t.equal(clip.timeline.segments.map(item => [item.startSeconds,item.endSeconds,item.playbackSpeed ?? 1]),
      [[30,36,2],[12.5,18.25,1],[45,50,1]],"saved numeric edits and order");
    t.near(clip.timeline.mapping.durationSeconds,3+5.75+5,3*FRAME,"saved total");
    assertValidStory(clip.timeline,"saved numeric");
  });

  await t.test("story: invalid numeric entries (start >= end, negative, past 60, bad speed, empty) are rejected and cannot be saved", async () => {
    await openClip(names.invalid);
    const original = await saved(names.invalid);
    const trySave = async () => {
      // Every route to Save: the button, Ctrl+S and submitting the form.
      const button = await t.evaluate(`(() => { const s = ${SAVE}; if (!s.disabled) s.click(); return s.disabled; })()`);
      await t.key("s",{code:"KeyS",vk:83,modifiers:CTRL});
      await t.evaluate("document.querySelector('form.editorWorkspace').requestSubmit()");
      await painted();
      return button;
    };
    // [field, value, what it is]
    const cases = [
      ["Source end (s)","10","end equal to start (zero duration)"],
      ["Source end (s)","4","end before start"],
      ["Source start (s)","20","start equal to end (zero duration)"],
      ["Source start (s)","25","start after end"],
      ["Source start (s)","-5","negative start"],
      ["Source end (s)","61","end past the source duration"],
      ["Source end (s)","600","end far past the source duration"],
      ["Playback speed","0","zero speed"],
      ["Playback speed","3","speed above 2x"],
      ["Playback speed","0.25","speed below 0.5x"],
    ];
    for (const [field,value,label] of cases) {
      await setField(field,value);
      // The editor keeps the typed value, the server refuses to map it, and Save stays disabled.
      await t.waitFor("Boolean(document.querySelector('form.editorWorkspace > p[role=alert]'))",10,"validation message for "+label);
      let state = await snap();
      t.assert(!state.save,label+": Save must be disabled");
      t.assert(/bounds|speed/i.test(state.alert),label+": message names the problem, got "+q(state.alert));
      t.assert(/unavailable/i.test(state.loading),label+": preview replaced by a notice, got "+q(state.loading));
      t.assert(await trySave(),label+": Save button disabled");
      state = await snap();
      t.assert(Boolean(state.alert) && !state.save,label+": still blocked after trying to save");
      t.assert(await t.evaluate("Boolean(document.querySelector('.editorPanels'))"),label+": editor still open");
      const stored = await saved(names.invalid);
      t.equal([stored.revision,stored.timeline.segments],[original.revision,original.timeline.segments],label+": nothing persisted");
      // Undo returns to the valid draft.
      await t.clickSelector("[aria-label=Undo]");
      await settled();
      state = await snap();
      t.equal(ranges(state),[[10,20],[30,40]],label+": undo restores the valid ranges");
      t.assert(!state.alert && state.save,label+": valid again after undo");
    }
    // An emptied field is not an edit at all.
    for (const field of ["Source start (s)","Source end (s)","Playback speed"]) {
      await setField(field,"");
      await delay(300); // nothing observable should happen
      const state = await snap();
      t.equal(ranges(state),[[10,20],[30,40]],"empty "+field+" leaves the ranges");
      t.assert(state.save && !state.alert,"empty "+field+" keeps the timeline valid");
      t.equal(state.segments[0].speed,1,"empty "+field+" keeps the speed");
    }
    // The server refuses the same timelines if they are sent directly.
    for (const patch of [{endSeconds:10},{startSeconds:-1},{endSeconds:61},{startSeconds:25},{playbackSpeed:4}]) {
      const timeline = {...original.timeline,segments:original.timeline.segments.map((item,index) => index ? item : {...item,...patch})};
      const response = await fetch(`${API}/api/clips/${original.id}`,{method:"PATCH",headers:{"content-type":"application/json"},
        body:JSON.stringify({revision:original.revision,timeline,decision:original.decision})});
      t.equal(response.status,422,"API rejects "+q(patch));
    }
    // A valid edit after all that still saves, and what is stored is valid.
    await setField("Source end (s)","15");
    await settled();
    await saveAndClose();
    const clip = await saved(names.invalid);
    t.equal(clip.timeline.segments.map(item => [item.startSeconds,item.endSeconds]),[[10,15],[30,40]],"saved valid edit");
    t.equal(clip.revision,original.revision+1,"exactly one save happened");
    assertValidStory(clip.timeline,"saved after invalid attempts");
  });

  await t.test("highlight: trim handles clamp to 0, 60 and the 1 s minimum; drags are proportional; scrubbing maps to source", async () => {
    await openClip(names.highlight,false);
    const read = async () => {
      const state = await snap();
      const rail = await t.evaluate("[...document.querySelectorAll('.singleSegment small')].map(s => s.textContent)");
      const range = /Source (\S+)–(\S+)/.exec(rail[0]);
      return {...state,from:clockSeconds(range[1]),to:clockSeconds(range[2]),span:clockSeconds(rail[1].replace("Output ",""))};
    };
    let state = await read();
    t.equal([state.from,state.to,state.span,state.start,state.end],[10,20,10,"10","20"],"seeded highlight");
    t.near(state.blocks[0].basis,100,.01,"single block fills the track");

    // Scrub: output second t is source second start+t.
    const output = await scrubTo(state,6.2,1);
    await t.waitFor(`${VIDEO_READY} && Math.abs(document.querySelector('.editMonitor video').currentTime-${10+output})<.03`,10,"highlight preview at scrubbed time");
    state = await read();
    t.near(state.output,output,.02,"highlight readout output");
    t.near(state.source,10+output,.02,"highlight readout source");

    // Proportional drag: the end handle moved left by dx pixels.
    let expected = round2(20+sourceDelta(state,-200,1));
    await dragBy(handle(0,"end"),-200);
    await settled(false);
    state = await read();
    t.near(state.to,expected,.03,"end dragged -200px");
    t.near(state.span,state.to-10,.011,"output duration follows the trim");
    t.equal(state.end,String(state.to),"end field follows the drag");
    // And the start handle moved right.
    expected = round2(10+sourceDelta(state,150,1));
    await dragBy(handle(0,"start"),150);
    await settled(false);
    state = await read();
    t.near(state.from,expected,.03,"start dragged +150px");
    t.near(state.span,state.to-state.from,.011,"output duration follows the start trim");

    // Crossing: end dragged left past the start stops one second after it, the shortest highlight Save accepts.
    const end = await t.rect(handle(0,"end"));
    await dragBy(handle(0,"end"),-Math.round(end.cx-state.track.x-3));
    await settled(false);
    const start = state.from;
    state = await read();
    t.equal([state.from,state.to],[start,round2(start+MINIMUM_CLIP)],"end stops 1 s after the start");
    await nudge(handle(0,"end"),-1);
    await nudge(handle(0,"end"),-1,true);
    await nudge(handle(0,"start"),1);
    await nudge(handle(0,"start"),1,true);
    await delay(250);
    state = await read();
    t.equal([state.from,state.to],[start,round2(start+MINIMUM_CLIP)],"keyboard cannot go below the minimum cut");
    t.near(state.span,MINIMUM_CLIP,.011,"output is 1 s");

    // Keyboard to the source limits.
    await nudge(handle(0,"start"),-1,true,Math.ceil(start)+3);
    await painted();
    state = await read();
    t.equal(state.from,0,"start stops at 0");
    await nudge(handle(0,"end"),1,true,SOURCE+3);
    await painted();
    state = await read();
    t.equal([state.from,state.to],[0,SOURCE],"end stops at the source duration");
    t.equal([state.start,state.end],["0","60"],"fields show the clamped values");
    // Fine nudge.
    await nudge(handle(0,"end"),-1);
    await nudge(handle(0,"start"),1,true);
    await painted();
    state = await read();
    t.equal([state.from,state.to],[1,59.9],"0.1 s and 1 s nudges");
    t.equal((await saved(names.highlight)).revision,project.clips.find(item => item.timeline.title===names.highlight).revision,"nothing saved yet");
  });

  await t.test("highlight: invalid numeric entries (start >= end, negative, past 60, empty) are blocked at Save and nothing is persisted", async () => {
    await openClip(names.highlight,false);
    const original = await saved(names.highlight);
    const alertText = () => t.evaluate("document.querySelector('form.editorWorkspace > p[role=alert]')?.textContent ?? ''");
    for (const [field,value,label] of [["Source end (s)","10","end equal to start"],["Source end (s)","3","end before start"],
      ["Source start (s)","-2","negative start"],["Source end (s)","61","end past the source"],["Source start (s)","20","start equal to end"]]) {
      await setField(field,value);
      await t.click("Save changes",".editorBar button");
      await t.waitFor("Boolean(document.querySelector('form.editorWorkspace > p[role=alert]'))",10,"validation message for "+label);
      t.assert(/valid clip/i.test(await alertText()),label+": message, got "+q(await alertText()));
      await t.key("s",{code:"KeyS",vk:83,modifiers:CTRL});
      await painted();
      t.assert(await t.evaluate("Boolean(document.querySelector('.editorPanels'))"),label+": editor still open");
      const stored = await saved(names.highlight);
      t.equal([stored.revision,stored.timeline.startSeconds,stored.timeline.endSeconds],[original.revision,10,20],label+": nothing persisted");
      await t.clickSelector("[aria-label=Undo]");
      await painted();
      const state = await snap();
      t.equal([state.start,state.end],["10","20"],label+": undo restores the valid cut");
    }
    await setField("Source start (s)","");
    await delay(300);
    let state = await snap();
    t.equal([state.blockRanges[0],state.undo],[[10,20],false],"an emptied field is not an edit (no history entry)");

    // A valid edit after all that still saves.
    await setField("Source end (s)","18");
    await t.click("Save changes",".editorBar button");
    await t.waitFor("!document.querySelector('.editorPanels')",20,"editor closed after save");
    const stored = await saved(names.highlight);
    t.equal([stored.revision,stored.timeline.startSeconds,stored.timeline.endSeconds],[original.revision+1,10,18],"saved valid highlight");
  });

  // The shortest cut the handles allow must be one that Save accepts: one second for a highlight and for a whole story.
  // These two tests check that Save agrees, and in any case that nothing invalid is stored.
  await t.test("highlight: a cut at the editor's 1 s minimum can be saved", async () => {
    await openClip(names.highlight,false);
    const original = await saved(names.highlight);
    const from = original.timeline.startSeconds;
    await setField("Source end (s)",String(from+MINIMUM_CLIP));
    await t.click("Save changes",".editorBar button");
    await t.waitFor("!document.querySelector('.editorPanels') || Boolean(document.querySelector('[role=alert]'))",20,"save outcome for a 1 s highlight");
    await painted();
    const stored = await saved(names.highlight);
    const span = stored.timeline.endSeconds-stored.timeline.startSeconds;
    t.assert(stored.timeline.startSeconds>=0 && stored.timeline.endSeconds<=SOURCE && span>0,"stored highlight is inside the source and forwards");
    const open = await t.evaluate("Boolean(document.querySelector('.editorPanels'))");
    const message = await t.evaluate("[...document.querySelectorAll('[role=alert]')].map(e => e.textContent.trim()).join(' | ')");
    t.assert(!open && span===MINIMUM_CLIP,`Save refused a 1 s highlight: stored ${stored.timeline.startSeconds}-${stored.timeline.endSeconds}, editor ${open ? "still open with "+q(message) : "closed"}`);
  });

  await t.test("story: a single segment stops at the 1 s story minimum and can be saved", async () => {
    await openClip(names.short);
    await dragBy(handle(0,"end"),-Math.round((await t.rect(handle(0,"end"))).cx-2));
    await settled();
    let state = await snap();
    t.equal(ranges(state),[[10,10+MINIMUM_CLIP]],"end handle stops where the story is still 1 s long");
    t.assert(state.save && !state.alert,"the editor reports the 1 s story as valid (Save enabled, no message)");
    await t.click("Save changes",".editorBar button");
    await t.waitFor("!document.querySelector('.editorPanels') || Boolean(document.querySelector('[role=alert]'))",20,"save outcome for a 1 s story");
    await painted();
    const stored = await saved(names.short);
    assertValidStory(stored.timeline,"stored short story");
    const open = await t.evaluate("Boolean(document.querySelector('.editorPanels'))");
    const message = await t.evaluate("[...document.querySelectorAll('[role=alert]')].map(e => e.textContent.trim()).join(' | ')");
    const range = [stored.timeline.segments[0].startSeconds,stored.timeline.segments[0].endSeconds];
    t.assert(!open && range[1]===10+MINIMUM_CLIP,`Save refused a 1 s story: stored ${range.join("-")}, editor ${open ? "still open with "+q(message) : "closed"}`);
  });
});
