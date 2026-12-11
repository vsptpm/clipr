/**
 * Where a caption screen breaks into its two lines, exactly as the export writes it (engine/caption_screens.py
 * `with_break`, sprint 19). The export turns the renderer's own wrapping off for a screen that needs two lines, so the
 * editor preview must break at the same word to show the same screen. No imports: tests run this file directly with
 * Node to compare it with the Python rule.
 */

const SENTENCE_END = /[.!?…।॥]["'”’)\]]*$/u;
const CLAUSE_END = /[,;:—–]["'”’)\]]*$/u;
const DANGLING = new Set(["a", "an", "the", "of", "to", "in", "on", "at", "for", "with", "by", "from", "and", "or", "but", "that", "which", "who",
  "is", "are", "was", "were", "be", "been", "has", "have", "had", "will", "would", "can", "could", "should", "not", "no",
  "my", "your", "his", "her", "its", "our", "their", "this", "these", "those", "if", "as", "so", "than", "into", "about", "i",
  "we", "you", "he", "she", "they", "it", "mr.", "mrs.", "ms.", "dr."]);
const OPENERS = new Set(["and", "but", "or", "because", "so", "that", "which", "who", "when", "where", "while", "if", "although", "though", "then",
  "since", "unless", "until", "whether", "before", "after"]);
const USABLE_WIDTH = 795;
const ADVANCE = 0.52;
// Wide and full-width characters, as Python's east_asian_width "W"/"F" (CJK, Hangul, full-width forms, emoji).
const WIDE = /[ᄀ-ᅟ⌚⌛〈〉⏩-⏬⏰⏳◽◾☔☕♈-♓♿⚓⚡⚪⚫⚽⚾⛄⛅⛎⛔⛪⛲⛳⛵⛺⛽✅✊✋✨❌❎❓-❕❗➕-➗➰➿⬛⬜⭐⭕⺀-〾ぁ-㏿㐀-䶿一-鿿ꀀ-꓏ꥠ-꥿가-힣豈-﫿︐-︙︰-﹒﹔-﹦﹨-﹫！-｠￠-￦\u{16FE0}-\u{1B2FF}\u{1F004}\u{1F0CF}\u{1F18E}\u{1F191}-\u{1F19A}\u{1F200}-\u{1F251}\u{1F260}-\u{1F265}\u{1F300}-\u{1F320}\u{1F32D}-\u{1F335}\u{1F337}-\u{1F37C}\u{1F37E}-\u{1F393}\u{1F3A0}-\u{1F3CA}\u{1F3CF}-\u{1F3D3}\u{1F3E0}-\u{1F3F0}\u{1F3F4}\u{1F3F8}-\u{1F43E}\u{1F440}\u{1F442}-\u{1F4FC}\u{1F4FF}-\u{1F53D}\u{1F54B}-\u{1F54E}\u{1F550}-\u{1F567}\u{1F57A}\u{1F595}\u{1F596}\u{1F5A4}\u{1F5FB}-\u{1F64F}\u{1F680}-\u{1F6C5}\u{1F6CC}\u{1F6D0}-\u{1F6D2}\u{1F6D5}-\u{1F6D7}\u{1F6DC}-\u{1F6DF}\u{1F6EB}\u{1F6EC}\u{1F6F4}-\u{1F6FC}\u{1F7E0}-\u{1F7EB}\u{1F7F0}\u{1F90C}-\u{1F93A}\u{1F93C}-\u{1F945}\u{1F947}-\u{1F9FF}\u{1FA70}-\u{1FAFF}\u{20000}-\u{2FFFD}\u{30000}-\u{3FFFD}]/u;

/** Display width in average Latin glyphs, as the Python `width`. */
export function captionWidth(text: string): number {
  let total = 0;
  for (const char of text) {
    if (/[\p{Mn}\p{Me}\p{Cf}]/u.test(char) || char === "‌" || char === "‍") continue;
    if (/\p{Mc}/u.test(char)) total += 0.6;
    else if (char >= "ऀ" && char <= "෿") total += 1.35;
    else if (WIDE.test(char)) total += 1.9;
    else total += 1;
  }
  return total;
}

export function perLine(size = 66): number {
  return Math.max(8, Math.floor(USABLE_WIDTH / (size * ADVANCE)));
}

/* Font-aware fitting (CAP-023, engine/caption_metrics.py). A caption style that names a Malayalam font is fitted by
   advances measured through the export's renderer (caption-metrics.json, the same table the export reads) against the
   caption safe area. A style without it keeps the estimate above. The table is passed in: this file has no imports. */

type MalayalamMetrics = { stacks: Record<string, number>; signs: Record<string, number>; virama: number; space: number; default: number };
type LatinMetrics = { advance: Record<string, number>; space: number; default: number };
export type CaptionMetrics = { malayalam: Record<string, MalayalamMetrics>; latin: Record<string, LatinMetrics> };
/** How a style's lines are fitted: `width(text)` and the widest line allowed, in the same units. */
export type CaptionFit = { width: (text: string) => number; limit: number; id: string };

const VIRAMA = "\u0d4d";
const U_SIGNS = "\u0d41\u0d42\u0d43";
const VOWEL_SIGNS = /^[\u0d3e-\u0d44\u0d46-\u0d48\u0d4a-\u0d4c\u0d57\u0d62\u0d63]$/u;
const isMalayalam = (char: string | undefined) => char !== undefined && char >= "\u0d00" && char <= "\u0d7f";
const isConsonant = (char: string | undefined) => char !== undefined && char >= "\u0d15" && char <= "\u0d3a";

function stackAdvance(stack: string, font: MalayalamMetrics): number {
  const known = font.stacks[stack];
  if (known !== undefined) return known;
  const consonants = stack.split(VIRAMA);
  const single = (char: string) => font.stacks[char] ?? font.default;
  let total = single(consonants[0]);
  for (let i = 1; i < consonants.length; i++) {
    const pair = font.stacks[consonants[i - 1] + VIRAMA + consonants[i]];
    total += pair !== undefined ? Math.max(0, pair - single(consonants[i - 1])) : single(consonants[i]);
  }
  return total;
}

/** The drawn width of `text` per unit of font size, as Python's `caption_metrics.advance`. */
export function metricAdvance(text: string, metrics: CaptionMetrics, malayalam: string, latin: string): number {
  const ml = metrics.malayalam[malayalam], la = metrics.latin[latin];
  const chars = [...text.replaceAll("\u0d7b\u0d4d\u0d31", "\u0d28\u0d4d\u0d31")];
  const count = chars.length;
  let total = 0, at = 0;
  while (at < count) {
    const char = chars[at];
    if (isConsonant(char)) {
      let stack = char;
      at++;
      while (at + 1 < count && chars[at] === VIRAMA && isConsonant(chars[at + 1])) {
        stack += VIRAMA + chars[at + 1];
        at += 2;
      }
      if (at < count && chars[at] === VIRAMA) {
        total += stackAdvance(stack, ml) + ml.virama;
        at++;
      } else if (at < count && U_SIGNS.includes(chars[at])) {
        total += ml.stacks[stack + chars[at]] ?? (stackAdvance(stack, ml) + ml.signs[chars[at]]);
        at++;
      } else if (at < count && VOWEL_SIGNS.test(chars[at])) {
        total += stackAdvance(stack, ml) + (ml.signs[chars[at]] ?? 0.3);
        at++;
      } else total += stackAdvance(stack, ml);
    } else if (char === "\u0d02" || char === "\u0d03") {
      total += ml.signs[char];
      at++;
    } else if (VOWEL_SIGNS.test(char) || char === VIRAMA || char === "\u200c" || char === "\u200d") {
      at++;
    } else if (isMalayalam(char)) {
      total += ml.stacks[char] ?? ml.default;
      at++;
    } else if (char === " ") {
      let before = at - 1, after = at + 1;
      while (before >= 0 && chars[before] === " ") before--;
      while (after < count && chars[after] === " ") after++;
      total += before >= 0 && after < count && isMalayalam(chars[before]) && isMalayalam(chars[after]) ? ml.space : la.space;
      at++;
    } else {
      const known = la.advance[char];
      total += known !== undefined ? known : captionWidth(char) * ADVANCE;
      at++;
    }
  }
  return total;
}

/** The fitting rule of a style that names a Malayalam font (`malayalam`: "noto" or "sangam"), as Python's `fit`. */
export function captionFit(metrics: CaptionMetrics, size: number, malayalam: string, boldTemplate: boolean): CaptionFit {
  const latin = boldTemplate ? "arial-bold" : "arial";
  const cache = new Map<string, number>();
  const width = (text: string) => {
    let value = cache.get(text);
    if (value === undefined) {
      value = metricAdvance(text, metrics, malayalam, latin) / ADVANCE;
      if (cache.size > 20000) cache.clear();
      cache.set(text, value);
    }
    return value;
  };
  return { width, limit: USABLE_WIDTH / (size * ADVANCE), id: `${malayalam}:${latin}:${size}` };
}

/** Font scale for a screen whose lines hold a word wider than the safe area (Python's `scale`): 1, or down to 0.6. */
export function captionScale(lines: string[], fit?: CaptionFit): number {
  if (!fit) return 1;
  const widest = Math.max(0, ...lines.map(line => fit.width(line)));
  if (widest <= fit.limit) return 1;
  return Math.max(0.6, Math.trunc(100 * fit.limit / widest) / 100);
}

function strip(word: string) {
  return word.toLowerCase().replace(/^["'“‘(]+|["'“‘(]+$/gu, "");
}

function boundaryCost(tokens: string[], cut: number): number {
  const before = tokens[cut - 1], after = tokens[cut];
  if (SENTENCE_END.test(before)) return 0;
  if (CLAUSE_END.test(before)) return 1;
  let cost = 6;
  if (OPENERS.has(strip(after))) cost = 2.5;
  if (DANGLING.has(strip(before))) cost += 6;
  return cost;
}

/** The screen's lines: one when it fits one line, two at the export's break when it fits two, else the text unbroken. */
export function captionLines(text: string, size = 66, fit?: CaptionFit): string[] {
  const limit = fit ? fit.limit : perLine(size);
  const captionWidth = fit ? fit.width : estimatedWidth;
  const tokens = text.trim().split(/\s+/u).filter(Boolean);
  if (tokens.length < 2 || captionWidth(tokens.join(" ")) <= limit) return [text];
  let best: [number, string[]] | null = null;
  for (let cut = 1; cut < tokens.length; cut++) {
    const first = tokens.slice(0, cut).join(" "), second = tokens.slice(cut).join(" ");
    const a = captionWidth(first), b = captionWidth(second);
    if (a > limit || b > limit) continue;
    const cost = Math.abs(a - b) + boundaryCost(tokens, cut) * 2;
    if (!best || cost < best[0]) best = [cost, [first, second]];
  }
  if (best) return best[1];
  // Measured fitting keeps two lines even when one holds a word wider than the line (drawn smaller, captionScale).
  const rows = fit ? layout(tokens, limit, captionWidth) : [];
  return rows.length === 2 ? rows : [text];
}

const estimatedWidth = captionWidth;

/** Whether a screen needs more than two lines at this size: such a screen covers the picture. */
export function needsMoreThanTwoLines(text: string, size = 66, fit?: CaptionFit): boolean {
  const tokens = text.trim().split(/\s+/u);
  // With measured widths, one unbreakable word is drawn smaller instead of wrapping (captionScale).
  if (fit) return captionLines(text,size,fit).length===1 && tokens.length>1 && fit.width(tokens.join(" "))>fit.limit;
  return captionLines(text,size).length===1 && captionWidth(tokens.join(" "))>perLine(size);
}

/* Display screens (engine/caption_screens.py `display_screens`): a verbatim or condensed cue too long for two lines is
   drawn as consecutive two-line screens, cut where `shape` would cut it and timed the same way. Everything below follows
   the Python step for step, including its float sums and its rounding, so the screens match to the millisecond. */

const MINIMUM_SECONDS = 0.7;

type DisplayWord = { text?: unknown; start?: unknown; end?: unknown };
export type DisplayCue = { start: number; end: number; text: string; textMode?: string | null; words?: DisplayWord[] | null };
export type DisplayScreen = { start: number; end: number; text: string };

/** Python's `str.split()` with no argument. */
function pySplit(text: string): string[] {
  return text.split(/[\t-\r\x1c-\x20\x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+/u).filter(Boolean);
}

function codePoints(text: string): number {
  let count = 0;
  for (const _ of text) count++;
  return count;
}

/** Python's built-in `sum` of floats, which compensates rounding (Neumaier) since Python 3.12. */
function pySum(values: number[]): number {
  let total = 0, compensation = 0;
  for (const value of values) {
    const next = total + value;
    if (Math.abs(total) >= Math.abs(value)) compensation += (total - next) + value;
    else compensation += (value - next) + total;
    total = next;
  }
  if (compensation && Number.isFinite(compensation)) total += compensation;
  return total;
}

/** Python's `round(value, 3)`: the exact binary value rounded to three decimals, ties to even. */
function pyRound3(value: number): number {
  const doubled = value * 2000;
  if (Number.isInteger(doubled) && Math.abs(doubled % 2) === 1) {      // exactly halfway between two thousandths
    const below = Math.floor(value * 1000);
    return (below % 2 === 0 ? below : below + 1) / 1000;
  }
  return Number(value.toFixed(3));
}

function cost(tokens: string[], cut: number, gaps: number[] | null): number {
  const before = tokens[cut - 1], after = tokens[cut];
  if (SENTENCE_END.test(before)) return 0;
  if (CLAUSE_END.test(before)) return 1;
  let total = 6;
  if (gaps && gaps.length && gaps[cut - 1] >= 0.3) total = 1.5;
  else if (OPENERS.has(strip(after))) total = 2.5;
  if (DANGLING.has(strip(before))) total += 6;
  return total;
}

type Width = (text: string) => number;

function layout(tokens: string[], limit: number, captionWidth: Width): string[] {
  const text = tokens.join(" ");
  if (captionWidth(text) <= limit || tokens.length === 1) return [text];
  let best: [number, string[]] | null = null;
  for (let cut = 1; cut < tokens.length; cut++) {
    const first = tokens.slice(0, cut).join(" "), second = tokens.slice(cut).join(" ");
    if (captionWidth(first) > limit || captionWidth(second) > limit) continue;
    const total = Math.abs(captionWidth(first) - captionWidth(second)) + cost(tokens, cut, null) * 2;
    if (!best || total < best[0]) best = [total, [first, second]];
  }
  if (best) return best[1];
  const out: string[] = [];
  let row: string[] = [];
  for (const token of tokens) {
    if (row.length && captionWidth([...row, token].join(" ")) > limit) {
      out.push(row.join(" "));
      row = [];
    }
    row.push(token);
  }
  return [...out, row.join(" ")];
}

function fits(tokens: string[], limit: number, captionWidth: Width): boolean {
  const rows = layout(tokens, limit, captionWidth);
  return rows.length <= 2 && rows.every(row => captionWidth(row) <= limit);
}

function screenStarts(tokens: string[], limit: number, gaps: number[] | null, seconds: number[], captionWidth: Width): number[] {
  const count = tokens.length;
  if (fits(tokens, limit, captionWidth)) return [0];
  const best: [number, number | null][] = Array.from({ length: count + 1 }, () => [Infinity, null]);
  best[0] = [0, null];
  for (let end = 1; end <= count; end++) {
    for (let start = end - 1; start >= 0; start--) {
      const piece = tokens.slice(start, end);
      if (!fits(piece, limit, captionWidth) && end - start > 1) break;
      if (best[start][0] === Infinity) continue;
      let total = best[start][0] + (end < count ? cost(tokens, end, gaps) : 0);
      total += 3 * piece.slice(0, -1).filter(token => SENTENCE_END.test(token)).length;
      if (piece.length === 1 && count > 1) total += 5;
      total += Math.max(0, 0.45 - captionWidth(piece.join(" ")) / (2 * limit)) * 4;
      if (seconds.length && end < count && seconds[end] - seconds[start] < MINIMUM_SECONDS) total += 3;
      if (total < best[end][0]) best[end] = [total, start];
    }
  }
  const starts: number[] = [];
  let at = count;
  while (at) {
    at = best[at][1] as number;
    starts.push(at);
  }
  return starts.reverse();
}

type Timed = { start: number; end: number };

function tokenTimes(cue: DisplayCue, tokens: string[], captionWidth: Width): [[number, number][], boolean] {
  const words = cue.words || [];
  const number = (value: unknown) => typeof value === "number" || typeof value === "boolean";
  let usable = words.length > 0 && words.every(word => word !== null && typeof word === "object" && !Array.isArray(word)
    && typeof word.text === "string" && number(word.start) && number(word.end));
  const groups: Timed[][] = [];
  let at = 0;
  if (usable) {
    for (const token of tokens) {
      let built = "";
      const group: Timed[] = [];
      const size = codePoints(token);
      while (at < words.length && codePoints(built) < size) {
        built += pySplit(words[at].text as string).join("");
        group.push({ start: Number(words[at].start), end: Number(words[at].end) });
        at++;
      }
      if (built !== token) {
        usable = false;
        break;
      }
      groups.push(group);
    }
    usable = usable && at === words.length && words.every((word, i) => i === 0 || Number(words[i - 1].start) <= Number(word.start))
      && groups.every((group, i) => i === 0 || groups[i - 1][0].start < group[0].start);
  }
  if (usable) return [groups.map(group => [group[0].start, group[group.length - 1].end]), true];
  const weights = tokens.map(token => Math.max(1, captionWidth(token)) + 1);
  const total = pySum(weights);
  const out: [number, number][] = [];
  let time = cue.start;
  for (const weight of weights) {
    const step = (cue.end - cue.start) * weight / total;
    out.push([time, time + step]);
    time += step;
  }
  return [out, false];
}

/** The screens a cue is drawn as in the export, in order. One screen, the cue itself, when it fits two lines or cannot be cut. */
export function displayScreens(cue: DisplayCue, size = 66, fit?: CaptionFit): DisplayScreen[] {
  const whole = [{ start: cue.start, end: cue.end, text: cue.text }];
  const mode = cue.textMode === undefined ? "verbatim" : cue.textMode;
  const text = cue.text ?? "";
  if ((mode !== "verbatim" && mode !== "condensed") || text.includes("\n") || text.includes("\\N")) return whole;
  const limit = fit ? fit.limit : perLine(size);
  const width = fit ? fit.width : captionWidth;
  const tokens = pySplit(text);
  if (tokens.length < 2 || fits(tokens, limit, width)) return whole;
  const [times, measured] = tokenTimes(cue, tokens, width);
  const gaps = measured ? tokens.slice(0, -1).map((_, i) => times[i + 1][0] - times[i][1]) : null;
  const starts = screenStarts(tokens, limit, gaps, [...times.map(([start]) => start), cue.end], width);
  if (cue.end - cue.start < 0.1 * starts.length) return whole;
  return starts.map((first, index) => {
    const last = index + 1 < starts.length ? starts[index + 1] : tokens.length;
    const begin = index === 0 ? cue.start : Math.max(cue.start, times[first][0]);
    let end = last === tokens.length ? cue.end : Math.min(cue.end, times[last][0]);
    if (measured && last < tokens.length) end = Math.min(end, times[last - 1][1] + 0.6);
    return { start: pyRound3(begin), end: pyRound3(Math.max(end, begin + 0.05)), text: tokens.slice(first, last).join(" ") };
  });
}

// Cutting a long cue costs a few milliseconds and the preview asks on every frame, so recent answers are kept.
const screenCache = new Map<string, DisplayScreen[]>();

/**
 * The lines of the screen the export shows at time `t` (same time base as the cue), or null when none is shown.
 * Each screen breaks as `captionLines` breaks it, so this is one or two lines except for a single word too wide for a line.
 * Overlay cues and text with its own line breaks are not cut and come back as written.
 */
export function displayLinesAt(cue: DisplayCue, t: number, size = 66, fit?: CaptionFit): string[] | null {
  const mode = cue.textMode === undefined ? "verbatim" : cue.textMode;
  if (mode === "overlay" || cue.text.includes("\n") || cue.text.includes("\\N"))
    return cue.start <= t && t < cue.end ? [cue.text] : null;
  if (t < cue.start - 1 || t > cue.end + 1) return null;            // screens never leave the cue's interval
  const key = JSON.stringify([size, fit?.id ?? null, cue.start, cue.end, mode, cue.text, cue.words ?? null]);
  let screens = screenCache.get(key);
  if (!screens) {
    screens = displayScreens(cue, size, fit);
    if (screenCache.size >= 500) screenCache.delete(screenCache.keys().next().value as string);
    screenCache.set(key, screens);
  }
  const screen = screens.find(item => item.start <= t && t < item.end);
  return screen ? captionLines(screen.text, size, fit) : null;
}
