"""Score four local recognition arms and a frozen pronunciation-aware subset."""
import json
from pathlib import Path

from engine import transcript_eval as ev
from tests.malayalam_word_probe import token_words

PILOT = Path("storage/validation/sherpa-pilot")
OUT = Path("storage/validation/malayalam-hybrid")

# Fixed reference vocabulary for the constructed English passages. This limited
# lexicon tests common phonetic spellings. It does not translate Malayalam.
PRONUNCIATIONS = {
    "call": ("കോൾ", "കാൾ"), "miles": ("മൈൽസ്",), "satellite": ("സാറ്റലൈറ്റ്", "സാറ്റലൈറ്റു"),
    "archipelago": ("ആർക്കിപെലഗോ", "ആർക്കിപ്പെലാഗോ"), "javanese": ("ജാവനീസ്", "ജാവനീസ്സ്"),
    "cuisine": ("ക്വിസീൻ", "കുസീൻ", "ക്വിസിൻ"), "peanuts": ("പീനട്ട്സ്", "പീനട്സ്"),
    "chillies": ("ചില്ലീസ്", "ചില്ലിസ്"), "sugar": ("ഷുഗർ", "ഷുഗറ്"), "coconut": ("കോക്കനട്ട്", "കോകനട്ട്"),
    "aromatic": ("അരോമാറ്റിക്",), "spices": ("സ്പൈസസ്", "സ്പൈസിസ്"), "fund": ("ഫണ്ട്",),
    "global": ("ഗ്ലോബൽ",), "warming": ("വാർമിംഗ്", "വാമിങ്"), "impacts": ("ഇംപാക്ട്സ്",),
}


def score():
    fixtures = json.loads((PILOT/"fixtures.json").read_text(encoding="utf-8"))
    results = {row["id"]: row for row in json.loads((OUT/"comparison-raw.json").read_text(encoding="utf-8"))}
    # The Sherpa process remains resident even for a clip routed entirely to Whisper.
    worker_peak = max(row["hybrid"]["sherpaPeakMiB"] for row in results.values())
    saved = {name: {row["id"]: row for row in json.loads((PILOT/f"{name}-raw.json").read_text(encoding="utf-8"))["rows"]}
             for name in ("sherpa", "vegam")}
    aliases = {ev.normalise(alias): word for word, forms in PRONUNCIATIONS.items() for alias in forms}
    report, timings, points = {}, {}, []
    for fixture in fixtures:
        key, duration = fixture["id"], fixture["duration"]
        record = results[key]
        if record["sha256"] != fixture["sha256"]:
            raise ValueError("Comparison fixture identity changed")
        ref_text = " ".join(p["text"] for p in fixture["reference"])
        ref = ev.tokens(ref_text)
        real_english = [i for i, token in enumerate(ref) if ev.script_of(token) == "LATIN"]
        phonetic_set = {i for i in real_english if ref[i] in PRONUNCIATIONS}
        s = saved["sherpa"][key]
        native = s["native"]
        points.extend(native["timestamps"])
        groups = token_words(native["tokens"], native["timestamps"], duration)
        v = saved["vegam"][key]
        model_results = dict(sherpa=dict(text=s["text"], words=groups, seconds=s["recognitionSeconds"], peak=s["peakMiB"]),
                             vegam=dict(text=v["text"], words=[], seconds=v["recognitionSeconds"], peak=v["peakMiB"]),
                             whisper=dict(**record["whisper"], peak=record["whisper"]["peakMiB"]),
                             hybrid=dict(**record["hybrid"], peak=record["hybrid"]["parentPeakMiB"]+worker_peak))
        timings[key] = dict(sherpaTokenGroupTextMatches=ev.tokens(" ".join(w["text"] for w in groups)) == ev.tokens(s["text"]),
                            route=record["hybrid"]["decisions"], joins=record["hybrid"]["joins"],
                            whisperLanguage=record["whisper"]["language"],
                            hybridVersusWhisper=ev.score(record["whisper"]["text"], record["hybrid"]["text"])["words"],
                            hybridVersusSherpa=ev.score(s["text"], record["hybrid"]["text"])["words"],
                            labelledLanguageSpans=[dict(start=r["start"], end=r["end"], language=r["language"])
                                                   for r in fixture["reference"]])
        for arm, result in model_results.items():
            group = key.split("-")[0]
            entry = report.setdefault(arm, {}).setdefault(group, {})
            text_score = ev.score(ref_text, result["text"])
            hyp = ev.tokens(result["text"])
            alias_ops = ev.align(ref, [aliases.get(token, token) for token in hyp])
            intervals = sum(len(ev.tokens(w["text"])) for w in result["words"] if "end" in w)
            native_points = sum(len(ev.tokens(w["text"])) for w in result["words"] if "anchorTiming" in w)
            estimates = sum(len(ev.tokens(w["text"])) for w in result["words"] if "endEstimate" in w)
            counts = dict(clips=1, seconds=result["seconds"], audio=duration,
                          errors=text_score["words"]["errors"], words=len(ref), chars=text_score["characters"]["reference"],
                          charErrors=text_score["characters"]["errors"], latin=len(real_english),
                          latinExact=sum(op == "match" and i in real_english and ev.script_of(hyp[j]) == "LATIN"
                                         for op, i, j in text_score["operations"]),
                          phoneticSubset=len(phonetic_set),
                          exactOrPhonetic=sum(op == "match" and i in phonetic_set for op, i, _ in alias_ops),
                          phoneticOnly=sum(op == "match" and i in phonetic_set and hyp[j] in aliases for op, i, j in alias_ops),
                          emitted=len(hyp), nativeTokenGroups=native_points, inferredEnds=estimates,
                          recogniserWordIntervals=intervals)
            for name, value in counts.items():
                entry[name] = entry.get(name, 0)+value
            entry["peakMiB"] = max(entry.get("peakMiB", 0), result["peak"])
    for groups in report.values():
        for row in groups.values():
            row.update(WER=row["errors"]/row["words"] if row["words"] else None,
                       CER=row["charErrors"]/row["chars"] if row["chars"] else None,
                       RTF=row["seconds"]/row["audio"])
    quantised = sum(abs(t/0.04-round(t/0.04)) < 0.001 for t in points)
    (OUT/"score.json").write_text(json.dumps(dict(arms=report, quantisedTokenPoints=[quantised, len(points)], details=timings),
                                            ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    score()
