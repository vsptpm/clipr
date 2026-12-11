/** Malayalam caption text as it is drawn (CAP-020): the browser twin of engine/malayalam_text.py. The saved caption is
 *  never changed. NFC; chillu-virama-ra ("ൻ്റ") drawn in the older, widely supported spelling ("ന്റ"); a vowel sign or a
 *  virama without a consonant before it (which every font draws as a dotted circle) is left out. */
const VIRAMA = "്";
const isSign = (c: number) => (c>=0x0d3e && c<=0x0d44) || (c>=0x0d46 && c<=0x0d48) || (c>=0x0d4a && c<=0x0d4c) || c===0x0d57 || c===0x0d62 || c===0x0d63;
const isConsonant = (c: number) => c>=0x0d15 && c<=0x0d3a;

export function malayalamDisplay(text: string): string {
  if (!/[ഀ-ൿ]/.test(text)) return text;
  const normal = text.normalize("NFC").replace(/ൻ്റ/g,"ന്റ");
  let out = "";
  for (const ch of normal) {
    const previous = out ? out.codePointAt(out.length-1)! : 0;
    const code = ch.codePointAt(0)!;
    if ((isSign(code) || ch===VIRAMA) && !isConsonant(previous)) continue;
    out += ch;
  }
  return out;
}
