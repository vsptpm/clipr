// Sprint 32 Discover (DSC-003 to DSC-005): navigation, presets and owner defaults, search cards with YouTube's own
// fields and missing metadata, pagination, watchlist notes and status, saved channels, the Use in Clipr rights step,
// Settings › YouTube Data API, attribution and axe. Sample mode only (CLIPR_YOUTUBE_MOCK=1, key blank): no request
// reaches YouTube.
import {readFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {suite, api} from "./driver.mjs";

const AXE = readFileSync(fileURLToPath(new URL("../../apps/web/node_modules/axe-core/axe.min.js", import.meta.url)), "utf8");
const AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];
const q = JSON.stringify;

await suite("discover", async t => {
  const projectsBefore = (await api.get("projects")).length;
  const openDiscover = async () => {
    await t.open("/");
    await t.click("Discover");
    await t.waitFor(`Boolean(document.querySelector('[data-discover]')) && (document.querySelectorAll('.discoverPresets .filterChip').length>0 || Boolean(document.querySelector('[data-discover-accept]')))`, 20, "Discover loaded");
  };
  const search = async () => {
    await t.clickSelector(".discoverSearch button.primary");
    await t.waitFor(`document.querySelectorAll('[data-discover-video]').length>0`, 20, "results");
  };

  await t.test("Clipr's terms and privacy policy are linked on every page and must be accepted before Discover can search", async () => {
    await openDiscover();
    const gate = await t.evaluate(`(() => { const a = document.querySelector('[data-discover-accept]'); return a && {text: a.innerText,
      links: [...a.querySelectorAll('a')].map(l => l.getAttribute('href')), disabled: [...a.querySelectorAll('button')].find(b => b.textContent.includes('Accept')).disabled,
      search: Boolean(document.querySelector('.discoverSearch')), sidebar: [...document.querySelectorAll('.legalLinks a')].map(l => l.getAttribute('href'))}; })()`);
    t.assert(gate, "acceptance step shown first");
    t.assert(!gate.search, "no search form before acceptance");
    t.equal(gate.links, ["/terms", "/privacy", "https://www.youtube.com/t/terms", "https://policies.google.com/privacy"], "links");
    t.assert(gate.disabled, "Accept starts disabled");
    t.equal(gate.sidebar, ["/terms", "/privacy"], "always-visible links in the sidebar");
    t.equal((await fetch(process.env.CLIPR_TEST_API + "/api/discover/search", {method: "POST", headers: {"content-type": "application/json"}, body: q({q: "x"})})).status, 403, "API refuses before acceptance");
    await t.evaluate(`document.querySelector('[data-discover-accept] input[type=checkbox]').click()`);
    await t.click("Accept and continue");
    await t.waitFor(`document.querySelectorAll('.discoverPresets .filterChip').length>0`, 15, "Discover after acceptance");
    t.assert((await api.get("discover/status")).accepted?.version, "acceptance recorded");
    for (const [path, words] of [["/terms", ["agree to be bound by the", "YouTube Terms of Service", "does not download"]], ["/privacy", ["Google Privacy Policy", "at most 30 days", "Delete all Discover data"]]]) {
      await t.evaluate(`location.href = ${q(path)}; true`);
      await t.waitFor(`Boolean(document.querySelector('.legalPage h1'))`, 15, path);
      const text = await t.evaluate(`document.querySelector('.legalPage').innerText`);
      for (const word of words) t.assert(new RegExp(word).test(text), `${path} says ${word}`);
    }
  });

  await t.test("Discover is in the navigation, labelled as sample data, attributed to YouTube, and sends nothing on open", async () => {
    await openDiscover();
    const view = await t.evaluate(`(() => ({
      nav: [...document.querySelectorAll('nav[aria-label=Studio] button')].map(b => b.textContent.trim()),
      current: document.querySelector('nav[aria-label=Studio] [aria-current=page]')?.textContent.trim(),
      sample: Boolean(document.querySelector('[data-discover-sample]')),
      attribution: document.querySelector('.discoverAttribution')?.innerText,
      links: [...document.querySelectorAll('.discoverAttribution a')].map(a => a.href),
      results: document.querySelectorAll('[data-discover-video]').length,
      empty: document.querySelector('.empty')?.innerText }))()`);
    t.equal(view.nav, ["Projects", "Discover", "Settings"], "navigation");
    t.equal(view.current, "Discover", "current page");
    t.assert(view.sample && /sample data for development, not from YouTube/.test(view.attribution), "sample label: " + view.attribution);
    t.assert(view.links.includes("https://www.youtube.com/t/terms") && view.links.some(l => l.startsWith("https://policies.google.com/privacy")), "terms and privacy links: " + view.links);
    t.assert(/at most 30 days/.test(view.attribution), "retention stated");
    const brand = await t.evaluate(`(() => { const a = document.querySelector('a.ytBrand'); const img = [...a.querySelectorAll('img')].find(i => i.offsetParent!==null);
      return {href: a.href, src: img?.getAttribute('src'), loaded: img?.complete && img.naturalWidth===700, height: img?.getBoundingClientRect().height, margin: img && getComputedStyle(img).margin,
        heading: document.querySelector('[data-discover] h1').getBoundingClientRect().height}; })()`);
    t.equal(brand.href, "https://www.youtube.com/", "logo links to YouTube");
    t.assert(/developed-with-youtube-sentence-case-(dark|light)\.png$/.test(brand.src) && brand.loaded, "official logo shown: " + q(brand));
    // The file's transparent border is its clear space: never cropped by negative margins. The artwork (61 of 250 px of
    // the file's height) stays smaller than the page heading, so the logo is not the most prominent element.
    t.equal(brand.margin, "0px", "clear space kept: " + q(brand));
    t.assert(brand.height >= 60 && brand.height*61/250 < brand.heading, "logo size: " + q(brand));
    t.equal(view.results, 0, "no search runs automatically");
    t.assert(/Nothing is sent to YouTube until you press Search/.test(view.empty), "empty state: " + view.empty);
    t.equal((await api.get("discover/status")).cacheEntries, 0, "no request was made");
  });

  await t.test("the default preset is Malayalam daily vlogs: Creative Commons, last year (365 days), 5 to 60 minutes; English and the other presets are offered", async () => {
    const state = await t.evaluate(`(() => ({
      presets: [...document.querySelectorAll('.discoverPresets .filterChip')].map(b => b.textContent.trim()),
      active: document.querySelector('.discoverPresets [aria-pressed=true]')?.textContent.trim(),
      query: document.querySelector('.discoverQuery input').value,
      fields: Object.fromEntries([...document.querySelectorAll('.discoverFilters label')].map(l => [[...l.childNodes].find(n => n.nodeType===3 && n.textContent.trim())?.textContent.trim(),
        l.querySelector('input[type=checkbox]') ? l.querySelector('input').checked : l.querySelector('select,input')?.value])) }))()`);
    t.equal(state.active, "Malayalam daily vlogs", "default preset");
    for (const name of ["Malayalam family vlogs", "Kerala travel vlogs", "Malayalam fitness", "Malayalam podcasts", "English podcasts, full episodes", "English day in my life", "English gym workout vlogs"]) t.assert(state.presets.includes(name), "preset " + name);
    t.equal(state.query, "malayalam daily vlog", "preset query");
    t.equal([state.fields["Language relevance"], state.fields["Uploaded"], state.fields["Shortest (min)"], state.fields["Longest (min)"], state.fields["Creative Commons only"]],
      ["ml", "365", "5", "60", true], "owner defaults: " + q(state.fields));
    t.assert(await t.evaluate(`/does not prove the spoken language/.test(document.querySelector('.discoverFilters').innerText)`), "language caveat shown");
  });

  await t.test("search shows YouTube's own fields, says when metadata is missing, hides out-of-range durations and offers Open on YouTube", async () => {
    await search();
    const cards = await t.evaluate(`[...document.querySelectorAll('[data-discover-video]')].map(c => ({text: c.innerText,
      links: [...c.querySelectorAll('a')].map(a => ({href: a.href, target: a.target, rel: a.rel})),
      facts: Object.fromEntries([...c.querySelectorAll('.discoverFacts div')].map(d => [d.querySelector('dt').textContent, d.querySelector('dd').textContent]))}))`);
    t.assert(cards.length >= 5, "cards: " + cards.length);
    t.assert(cards.every(c => c.links.some(l => /^https:\/\/www\.youtube\.com\/watch\?v=/.test(l.href) && l.target === "_blank" && /noreferrer/.test(l.rel))), "every card links to YouTube in a new tab");
    t.assert(cards.every(c => /Open on YouTube/.test(c.text)), "Open on YouTube");
    t.assert(cards.every(c => ["Published", "Views", "Likes", "Comments", "Declared language", "Licence"].every(k => k in c.facts)), "facts on every card");
    t.assert(cards.some(c => c.facts.Likes === "Not available") && cards.some(c => c.facts.Comments === "Not available"), "hidden likes and disabled comments say Not available");
    t.assert(cards.some(c => c.facts["Declared language"] === "Not declared"), "missing declared language");
    t.assert(cards.some(c => /Live or upcoming/.test(c.text)), "live broadcast without a duration");
    t.equal(await t.evaluate(`document.querySelectorAll('.discoverThumb > :not(img):not(span)').length`), 0, "nothing drawn over thumbnails");
    t.assert(cards.every(c => "Duration" in c.facts), "duration listed below the thumbnail");
    t.assert(!cards.some(c => /score|viral|predict|engagement|%/i.test(c.text)), "no score, prediction or derived metric");
    const summary = await t.evaluate(`document.querySelector('[data-discover-summary]').innerText`);
    t.assert(/Page 1/.test(summary) && /outside 5–60 min hidden/.test(summary), "duration filter reported: " + summary);
  });

  await t.test("pagination moves forward and back and stops at the last page; repeating a page is answered from the cache", async () => {
    await t.click("Next");
    await t.waitFor(`/Page 2/.test(document.querySelector('[data-discover-summary]')?.innerText)`, 15, "page 2");
    t.assert(await t.evaluate(`![...document.querySelectorAll('.discoverPager button')].find(b => b.textContent==='Previous').disabled`), "Previous enabled");
    await t.click("Next");
    await t.waitFor(`/Page 3/.test(document.querySelector('[data-discover-summary]')?.innerText)`, 15, "page 3");
    t.assert(await t.evaluate(`[...document.querySelectorAll('.discoverPager button')].find(b => b.textContent==='Next').disabled`), "Next disabled on the last page");
    await t.click("Previous");
    await t.waitFor(`/Page 2/.test(document.querySelector('[data-discover-summary]')?.innerText) && /from the local cache/.test(document.querySelector('[data-discover-summary]').innerText)`, 15, "page 2 from cache");
  });

  let saved;
  await t.test("Save to watchlist; notes and Already reviewed persist; Use in Clipr needs both permissions and opens only the local-file form", async () => {
    saved = await t.evaluate(`document.querySelector('[data-discover-video]').dataset.discoverVideo`);
    await t.click("Save to watchlist");
    await t.waitFor(`Boolean(document.querySelector('[data-discover-video=${q(saved)}]')?.innerText.includes('In watchlist'))`, 15, "saved");
    await t.evaluate(`[...document.querySelectorAll('.projectTabs button')].find(b => b.textContent.startsWith('Watchlist')).click()`);
    await t.waitFor(`Boolean(document.querySelector('[data-watch-video=${q(saved)}]'))`, 15, "watchlist card");
    await t.setValue(`[data-watch-video=${q(saved)}] textarea`, "Ask the creator for the file");
    await t.evaluate(`document.querySelector('[data-watch-video=${q(saved)}] textarea').dispatchEvent(new FocusEvent('focusout',{bubbles:true}))`);
    await t.evaluate(`document.querySelector('[data-watch-video=${q(saved)}] input[type=checkbox]').click()`);
    await t.waitFor(`fetch('/api/discover/watchlist').then(r=>r.json()).then(l => l[0]?.note==='Ask the creator for the file' && l[0]?.reviewed===true)`, 15, "note and status saved");
    await t.click("Use in Clipr…");
    await t.waitFor(`Boolean(document.querySelector('dialog[open]'))`, 10, "rights dialog");
    const dialog = await t.evaluate(`(() => { const d = document.querySelector('dialog[open]'); return {text: d.innerText,
      disabled: [...d.querySelectorAll('button')].find(b => b.textContent.includes('Choose the local file')).disabled}; })()`);
    t.assert(/does not download YouTube videos/.test(dialog.text) && dialog.disabled, "explains and starts disabled");
    await t.evaluate(`document.querySelector('dialog[open] input[type=checkbox]').click()`);
    t.assert(await t.evaluate(`[...document.querySelectorAll('dialog[open] button')].find(b => b.textContent.includes('Choose the local file')).disabled`), "one permission is not enough");
    await t.evaluate(`document.querySelectorAll('dialog[open] input[type=checkbox]')[1].click()`);
    await t.click("Choose the local file");
    await t.waitFor(`Boolean(document.querySelector('input[type=file]'))`, 15, "project form");
    const form = await t.evaluate(`(() => ({url: document.querySelector('input[type=url]')?.value ?? '', title: [...document.querySelectorAll('input')].find(i => i.value.startsWith('Sample'))?.value}))()`);
    t.equal(form.url, "", "no YouTube URL handed to the downloader");
    t.assert(form.title && form.title.startsWith("Sample"), "title carried over: " + form.title);
    t.equal((await api.get("projects")).length, projectsBefore, "no project created");
  });

  await t.test("presets can be saved and removed; channels are saved after confirmation and can be searched", async () => {
    await openDiscover();
    await t.evaluate(`window.prompt = () => 'My Kerala search'`);
    await t.click("Save as preset");
    await t.waitFor(`[...document.querySelectorAll('.discoverPresets .filterChip')].some(b => b.textContent==='My Kerala search' && b.getAttribute('aria-pressed')==='true')`, 15, "preset saved");
    await t.clickSelector(`button[aria-label="Delete preset My Kerala search"]`);
    await t.waitFor(`![...document.querySelectorAll('.discoverPresets .filterChip')].some(b => b.textContent==='My Kerala search')`, 15, "preset removed");
    await t.evaluate(`[...document.querySelectorAll('.projectTabs button')].find(b => b.textContent.startsWith('Channels')).click()`);
    await t.setValue(".discoverQuery input", "@samplecreator");
    await t.click("Save channel");
    await t.waitFor(`Boolean(document.querySelector('dialog[open]')?.innerText.includes('1 quota unit'))`, 10, "channel confirmation");
    await t.click("Look up");
    await t.waitFor(`Boolean(document.querySelector('[data-channel]'))`, 15, "channel saved");
    await t.click("Search this channel");
    await t.waitFor(`Boolean(document.querySelector('.discoverFilters select'))`, 10, "search tab");
    const channel = await t.evaluate(`[...document.querySelectorAll('.discoverFilters label')].find(l => l.textContent.startsWith('Channel')).querySelector('select').value`);
    t.assert(/^UC/.test(channel), "channel filter set: " + channel);
  });

  await t.test("a search with no results shows the empty state, not an error", async () => {
    await t.setValue(".discoverQuery input", "no results please");
    await t.clickSelector(".discoverSearch button.primary");
    await t.waitFor(`/No videos match these filters/.test(document.querySelector('[data-discover]').innerText)`, 15, "empty state");
    t.assert(!(await t.evaluate(`Boolean(document.querySelector('[data-discover] [role=alert]'))`)), "no error");
  });

  await t.test("Settings shows the YouTube Data API panel without any key, saves a budget and tests only after confirmation", async () => {
    await t.click("Settings");
    await t.waitFor(`Boolean(document.querySelector('[data-youtube-settings] [data-youtube-state]'))`, 20, "YouTube panel");
    const panel = await t.evaluate(`document.querySelector('[data-youtube-settings]').innerText`);
    t.assert(/Sample mode/.test(panel) && /Searches today/.test(panel) && /midnight Pacific/.test(panel), "panel: " + panel);
    t.assert(!/AIza|api_key=|key=/.test(panel), "no key material");
    const budget = await t.evaluate(`(() => { const l = [...document.querySelectorAll('[data-youtube-settings] label')].find(l => l.textContent.startsWith('Daily search budget')); return l.querySelector('input'); })() ? true : false`);
    t.assert(budget, "budget field");
    await t.evaluate(`(() => { const i = [...document.querySelectorAll('[data-youtube-settings] label')].find(l => l.textContent.startsWith('Daily search budget')).querySelector('input');
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(i,'20'); i.dispatchEvent(new Event('input',{bubbles:true})); })()`);
    await t.click("Save budget");
    await t.waitFor(`fetch('/api/discover/status').then(r=>r.json()).then(s => s.quota.search.budget===20)`, 15, "budget saved");
    await t.click("Test connection");
    await t.waitFor(`Boolean(document.querySelector('dialog[open]')?.innerText.includes('1 quota unit'))`, 10, "test confirmation");
    await t.click("Send test request");
    await t.waitFor(`/Sample mode: no request was sent/.test(document.querySelector('[data-youtube-settings]').innerText)`, 15, "test result");
  });

  await t.test("axe finds no WCAG A or AA violation on Discover search results, the watchlist and the YouTube settings panel", async () => {
    const failures = [];
    const run = async context => {
      if (!(await t.evaluate("Boolean(window.axe)"))) await t.evaluate(AXE + "\n;true");
      const found = await t.evaluate(`axe.run(document,{runOnly:{type:'tag',values:${q(AXE_TAGS)}},resultTypes:['violations']}).then(r => r.violations.map(v => v.id+': '+v.nodes.map(n => n.target.join(' ')).slice(0,3).join(', ')))`);
      failures.push(...found.map(f => `[${context}] ${f}`));
    };
    await run("settings");
    await openDiscover();
    await search();
    await run("search results");
    await t.evaluate(`[...document.querySelectorAll('.projectTabs button')].find(b => b.textContent.startsWith('Watchlist')).click()`);
    await t.waitFor(`Boolean(document.querySelector('[data-watch-video]'))`, 15, "watchlist");
    await run("watchlist");
    await t.shot("discover-watchlist.png");
    t.equal(failures, [], "axe violations");
  });
});
