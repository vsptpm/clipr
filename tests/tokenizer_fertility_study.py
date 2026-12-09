"""EDT-013 stage 0: how many tokens local-model tokenizers spend on Clipr's own transcripts. No weights, no inference.

    python tests/tokenizer_fertility_study.py --tokenizers storage/models/tokenizers \
        --english tests/narrative_examples/nasa-hwhap-418.json --malayalam TRANSCRIPT.json --output REPORT.json

Each tokenizer folder holds one pinned `tokenizer.json`, loaded with the `tokenizers` library (data only, no code).
Rows are rendered as in the v3 highlight request (`id|h:mm:ss|-|text`), so tokens per minute is what a request
window would cost. Words are whitespace-separated; characters exclude whitespace.
"""
import argparse
import json
from pathlib import Path

from tokenizers import Tokenizer


def clock(value):
    value = int(value)
    return f"{value//3600}:{value % 3600//60:02d}:{value % 60:02d}"


def english_rows(path):
    return [(start, end, text) for start, end, text in json.loads(Path(path).read_text(encoding="utf-8"))["rows"]]


def transcript_rows(path):
    return [(item["start"], item["end"], item["text"]) for item in json.loads(Path(path).read_text(encoding="utf-8"))["segments"]
            if item["text"].strip()]


def measure(tokenizer, rows):
    text = " ".join(text for _, _, text in rows)
    request = "\n".join(f"{index}|{clock(start)}|-|{line}" for index, (start, _, line) in enumerate(rows))
    words, characters = len(text.split()), sum(not c.isspace() for c in text)
    plain = len(tokenizer.encode(text, add_special_tokens=False).ids)
    rendered = len(tokenizer.encode(request, add_special_tokens=False).ids)
    minutes = (rows[-1][1]-rows[0][0])/60
    return dict(rows=len(rows), words=words, characters=characters, minutes=round(minutes, 2), tokens=plain,
                requestTokens=rendered, tokensPerWord=round(plain/words, 2), tokensPerCharacter=round(plain/characters, 3),
                requestTokensPerMinute=round(rendered/minutes, 1),
                minutesIn4kWindow=round(4096*0.75/(rendered/minutes), 1))   # a quarter of the window kept for prompt and answer


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tokenizers", type=Path, required=True)
    parser.add_argument("--english", type=Path, required=True)
    parser.add_argument("--malayalam", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    corpora = dict(english=english_rows(args.english), malayalam=transcript_rows(args.malayalam))
    report = {}
    for folder in sorted(path for path in args.tokenizers.iterdir() if (path/"tokenizer.json").is_file()):
        tokenizer = Tokenizer.from_file(str(folder/"tokenizer.json"))
        report[folder.name] = dict(vocabulary=tokenizer.get_vocab_size(),
                                   **{name: measure(tokenizer, rows) for name, rows in corpora.items()})
    text = json.dumps(report, indent=1, ensure_ascii=False)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
