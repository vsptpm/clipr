"""Compare manual dialogue with a provided source-time caption reference."""
import unicodedata
from difflib import SequenceMatcher

from .captions import normalize
from .story import source_annotations

TEXT_MODES = ("verbatim","condensed","overlay")


def tokens(text):
    # Keep combining marks inside words. Use character units for scripts that commonly omit spaces.
    result = []
    word = ""
    for char in unicodedata.normalize("NFC",text).casefold():
        name = unicodedata.name(char,"")
        if name.startswith(("CJK UNIFIED","HIRAGANA","KATAKANA")):
            if word:
                result.append(word)
                word = ""
            result.append(char)
        elif char.isalnum() or (word and (unicodedata.category(char).startswith("M") or char in "\u200c\u200d")):
            word += char
        elif word:
            result.append(word)
            word = ""
    if word:
        result.append(word)
    return result


def text_changes(reference, edited):
    return [
        dict(kind={"delete":"missing-words","insert":"inserted-words","replace":"substituted-words"}[tag],
             reference=reference[a:b],edited=edited[c:d])
        for tag,a,b,c,d in SequenceMatcher(None,reference,edited,autojunk=False).get_opcodes() if tag!="equal"
    ]


def inspect(clip, track=None):
    story = "segments" in clip
    manual = [cut for cut in clip.get("segments",[clip]) if "captions" in cut and cut.get("captionsEnabled",True)]
    if not manual:
        return None
    findings = []
    dialogue_count = 0
    has_reference = False
    for cut in manual:
        start,end = cut["startSeconds"],cut["endSeconds"]
        reference = normalize(track.cues,start,end) if track else []
        has_reference = has_reference or bool(reference)
        edits = cut["captions"] if story else source_annotations(cut["captions"],start)
        dialogue = [cue for cue in edits if cue.get("textMode","verbatim")!="overlay"]
        dialogue_count += len(dialogue)
        identity = {"segmentId":cut["id"]} if story else {}
        intersecting = []
        for index,cue in enumerate(dialogue,1):
            a,b = cue["start"],cue["end"]
            if a<start-1e-6 or b>end+1e-6:
                findings.append(dict(identity,kind="outside-cut",cue=index,
                                     message="The cue crosses or lies outside this cut's source range."))
            if max(a,start)>=min(b,end):
                continue
            matches = [item for item in reference if max(a,item.start)<min(b,item.end)]
            if not track or matches:
                intersecting.append(cue)
            elif track:
                findings.append(dict(identity,kind="no-reference-at-cue",cue=index,
                                     message="The supplied reference has no timed dialogue at this cue."))
            exact = [item for item in reference if tokens(cue["text"])==tokens(item.text)]
            if len(exact)==1:
                item = exact[0]
                if abs(a-item.start)>.15 or abs(b-item.end)>.15:
                    findings.append(dict(identity,kind="timing-difference",cue=index,
                                         message="Cue timing differs from the supplied reference by more than 150 ms."))
            if track and story and not any(tokens(cue["text"])==tokens(item.text) for item in matches):
                cue_tokens = tokens(cue["text"])
                if len(cue_tokens)>=3 and any(
                        (item.end<=start or end<=item.start) and cue_tokens==tokens(item.text) for item in track.cues):
                    findings.append(dict(identity,kind="possible-wrong-segment",cue=index,
                                         message="Matching text occurs outside this segment in the reference."))
        if not reference:
            continue
        expected = [word for item in reference for word in tokens(item.text)]
        actual = [word for cue in intersecting for word in tokens(cue["text"])]
        condensed = bool(intersecting) and all(cue.get("textMode")=="condensed" for cue in intersecting)
        for change in text_changes(expected,actual):
            findings.append(dict(identity,**change,reviewLevel="note" if condensed else "warning"))
    return dict(reference="provided-caption-track" if track else "unavailable",
                referenceVerified=False,dialogueCues=dialogue_count,findings=findings,
                status="review" if findings else ("matches-reference" if has_reference else "unverified"))
