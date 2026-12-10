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
export function captionLines(text: string, size = 66): string[] {
  const limit = perLine(size);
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
  return best ? best[1] : [text];
}

/** Whether a screen needs more than two lines at this size: such a screen covers the picture. */
export function needsMoreThanTwoLines(text: string, size = 66): boolean {
  return captionLines(text,size).length===1 && captionWidth(text.trim().split(/\s+/u).join(" "))>perLine(size);
}
