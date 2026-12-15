"""Publishing metadata (engine.publishing): grounding, limits, attribution, the cache and the failure paths.

Every answer here is written by hand. Nothing in this file reaches a provider: these tests show what the code does with
an answer, not what a model would write.
"""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from engine import highlights, publishing
from engine.routing import Deferred, Router

LANGUAGE, PLATFORM = "en", "youtube-shorts"
BRAND = dict(id="brand-1", channelName="Clipr Shorts", defaultHashtags=["#Shorts", "cliprshorts"],
             descriptionFooter="Subscribe for more clips.", attributionFormat="Source: {title} by {channel} on {url}")


def documentary(**changes):
    context = dict(
        clipTitle="Glacier clip", projectTitle="Ice project", revision=1, kind="highlight", durationSeconds=24.0,
        segments=[dict(startSeconds=10.0, endSeconds=22.0, text="The glacier lost 30 metres of ice in a single summer."),
                  dict(startSeconds=22.0, endSeconds=34.0, text="Scientists measured the retreat with satellite images.")],
        transcriptLanguage="en",
        source=dict(title="Ice at the Edge", channel="Polar Films", url="https://youtu.be/abc123XYZ"),
        visual=["A wide shot of a glacier front"], brand=copy.deepcopy(BRAND))
    context.update(changes)
    return context


def interview(**changes):
    context = documentary(
        clipTitle="മഴക്കാലം", kind="highlight", transcriptLanguage="ml",
        segments=[dict(startSeconds=5.0, endSeconds=14.0, text="കേരളത്തിലെ മഴക്കാലം കർഷകർക്ക് വലിയ ആശ്വാസമാണ്."),
                  dict(startSeconds=14.0, endSeconds=25.0, text="ഈ വർഷം നെൽകൃഷി നല്ല വിളവ് തന്നു.")],
        source=dict(title="കർഷകരുമായി ഒരു സംഭാഷണം", channel="Nattu Vartha", url="https://youtu.be/mlmlml12345"))
    context.update(changes)
    return context


def english_answer(**changes):
    answer = dict(
        titles=[dict(text="A glacier lost 30 metres of ice in one summer", support="lost 30 metres of ice"),
                dict(text="How scientists measured a glacier's retreat", support="measured the retreat with satellite images"),
                dict(text="Satellite images show the glacier retreat", support="satellite images")],
        description="A glacier lost 30 metres of ice in a single summer. Scientists measured the retreat with satellite images.",
        hashtags=["#Glacier", "climate science", "#glacier", "#SHORTS"],
        tags=["glacier retreat", "satellite images", "ice loss"],
        keywords=["glacier ice loss in one summer", "how scientists measure glacier retreat"],
        pinnedComment="Did you expect a glacier to lose this much ice in one summer?",
        thumbnailHeadlines=[dict(text="30 metres of ice gone", support="lost 30 metres of ice"),
                            dict(text="One single summer", support="in a single summer"),
                            dict(text="Seen by satellite", support="satellite images")])
    answer.update(changes)
    return answer


def malayalam_answer(**changes):
    answer = dict(
        titles=[dict(text="മഴക്കാലം കർഷകർക്ക് ആശ്വാസം", support="മഴക്കാലം കർഷകർക്ക് വലിയ ആശ്വാസമാണ്"),
                dict(text="നെൽകൃഷി നല്ല വിളവ് തന്ന വർഷം", support="നെൽകൃഷി നല്ല വിളവ് തന്നു"),
                dict(text="കേരളത്തിലെ മഴക്കാലവും കർഷകരും", support="കേരളത്തിലെ മഴക്കാലം")],
        description="കേരളത്തിലെ മഴക്കാലം കർഷകർക്ക് ആശ്വാസമാണെന്ന് പറയുന്നു. ഈ വർഷം നെൽകൃഷി നല്ല വിളവ് തന്നു.",
        hashtags=["#മഴക്കാലം", "#നെൽകൃഷി", "#മഴക്കാലം"],
        tags=["മഴക്കാലം", "നെൽകൃഷി"],
        keywords=["കേരളത്തിലെ മഴക്കാലം", "നെൽകൃഷി വിളവ്"],
        pinnedComment="നിങ്ങളുടെ നാട്ടിൽ ഈ വർഷം വിളവ് എങ്ങനെയായിരുന്നു?",
        thumbnailHeadlines=[dict(text="കർഷകർക്ക് ആശ്വാസം", support="കർഷകർക്ക് വലിയ ആശ്വാസമാണ്"),
                            dict(text="നല്ല വിളവ്", support="നല്ല വിളവ് തന്നു"),
                            dict(text="കേരളത്തിലെ മഴക്കാലം", support="കേരളത്തിലെ മഴക്കാലം")])
    answer.update(changes)
    return answer


class Caller:
    """A caller that hands out prepared answers in order and keeps every request. An exception is raised, not returned."""
    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []

    def __call__(self, request):
        self.requests.append(request)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, BaseException):
            raise answer
        return copy.deepcopy(answer)


class Base(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        env = patch.dict("os.environ", {"CLIPR_STATE_DIR": str(self.root)})
        env.start()
        self.addCleanup(env.stop)
        import os
        os.environ.pop(publishing.ANSWERS_ENV, None)
        os.environ.pop("CLIPR_ROUTER_CONFIG", None)

    def check(self, answer, context=None, language=LANGUAGE, **options):
        return publishing.validate(answer, context or documentary(), language, PLATFORM, **options)

    def run_once(self, caller, context=None, language=LANGUAGE, platform=PLATFORM, **options):
        return publishing.generate(context or documentary(), language=language, platform=platform, call=caller, **options)

    def assertWarns_(self, warnings, *words):
        self.assertTrue(any(all(word in warning for word in words) for warning in warnings), (words, warnings))


class KeyTests(Base):
    def test_the_content_key_ignores_title_revision_brand_key_order_and_float_noise(self):
        first = documentary()
        other = documentary(clipTitle="Another title", projectTitle="Other", revision=9)
        other["brand"]["channelName"] = "Someone Else"
        other["segments"] = [dict(text=item["text"], endSeconds=item["endSeconds"]+0.0000004, startSeconds=item["startSeconds"]-0.0000003)
                             for item in first["segments"]]
        other["source"] = dict(reversed(list(first["source"].items())))
        self.assertEqual(publishing.content_key(first), publishing.content_key(other))
        self.assertRegex(publishing.content_key(first), "^[0-9a-f]{64}$")

    def test_the_content_key_follows_kind_segments_text_and_source(self):
        first, keys = documentary(), set()
        keys.add(publishing.content_key(first))
        keys.add(publishing.content_key(documentary(kind="story")))
        keys.add(publishing.content_key(documentary(segments=first["segments"][:1])))
        moved = copy.deepcopy(first["segments"])
        moved[0]["startSeconds"] += 0.5
        keys.add(publishing.content_key(documentary(segments=moved)))
        reworded = copy.deepcopy(first["segments"])
        reworded[1]["text"] = "Scientists measured it."
        keys.add(publishing.content_key(documentary(segments=reworded)))
        keys.add(publishing.content_key(documentary(source=dict(first["source"], channel="Other Films"))))
        self.assertEqual(len(keys), 6)

    def test_the_cache_key_follows_revision_language_platform_and_brand(self):
        first = documentary()
        base = publishing.cache_key(first, "en", PLATFORM)
        self.assertEqual(base, publishing.cache_key(documentary(clipTitle="Renamed"), "en", PLATFORM))
        self.assertNotEqual(base, publishing.cache_key(documentary(revision=2), "en", PLATFORM))
        self.assertNotEqual(base, publishing.cache_key(first, "ml", PLATFORM))
        with patch.dict(publishing.PLATFORMS, {"other": dict(publishing.PLATFORMS[PLATFORM])}):
            self.assertNotEqual(base, publishing.cache_key(first, "en", "other"))
        for name, value in dict(id="brand-2", channelName="New", defaultHashtags=["#x"], descriptionFooter="Bye", attributionFormat="{title}").items():
            changed = documentary()
            changed["brand"][name] = value
            self.assertNotEqual(base, publishing.cache_key(changed, "en", PLATFORM), name)

    def test_empty_fields_hold_every_field(self):
        fields = publishing.empty_fields()
        self.assertEqual(tuple(fields), publishing.FIELDS)
        self.assertEqual(fields["titles"], ["", "", ""])
        self.assertEqual([fields[name] for name in ("hashtags", "tags", "keywords", "thumbnailHeadlines")], [[], [], [], []])
        self.assertEqual([fields[name] for name in ("description", "pinnedComment", "attribution")], ["", "", ""])


class AttributionTests(Base):
    def test_it_is_written_from_the_brand_format_and_the_source(self):
        text, warnings = publishing.attribution(documentary())
        self.assertEqual(text, "Source: Ice at the Edge by Polar Films on https://youtu.be/abc123XYZ")
        self.assertEqual(warnings, [])

    def test_no_source_details_gives_no_attribution_and_says_so(self):
        for source in (None, {}, dict(title=None, channel="", url="  ")):
            text, warnings = publishing.attribution(documentary(source=source))
            self.assertEqual(text, "")
            self.assertEqual(warnings, ["No source details are recorded, so no attribution was written."])
        context = documentary()
        del context["source"]
        self.assertEqual(publishing.attribution(context)[0], "")

    def test_a_missing_detail_is_dropped_with_the_words_that_led_to_it(self):
        def written(layout="Source: {title} by {channel} on {url}", **source):
            context = documentary(source=source)
            context["brand"]["attributionFormat"] = layout
            return publishing.attribution(context)
        self.assertEqual(written(title="Ice", url="https://x.example/v")[0], "Source: Ice on https://x.example/v")
        self.assertEqual(written(channel="Polar Films", url="https://x.example/v")[0], "Source: Polar Films on https://x.example/v")
        self.assertEqual(written(title="Ice")[0], "Source: Ice")
        self.assertEqual(written(url="https://x.example/v")[0], "Source: https://x.example/v")
        self.assertEqual(written("{title} ({channel}) - {url}", title="Ice", url="https://x.example/v")[0], "Ice - https://x.example/v")
        text, warnings = written(title="Ice", url="https://x.example/v")
        self.assertWarns_(warnings, "channel", "leaves it out")
        self.assertEqual(written("Credit: {channel}", title="Ice")[0], "")
        self.assertEqual(written("", title="Ice")[0], "")

    def test_the_model_never_writes_the_attribution(self):
        answer = english_answer(attribution="Used with permission from Somebody Else", description="A glacier lost ice in a single summer.")
        fields, _ = self.check(answer)
        self.assertEqual(fields["attribution"], "Source: Ice at the Edge by Polar Films on https://youtu.be/abc123XYZ")
        self.assertNotIn("Somebody Else", json.dumps(fields))
        missing, warnings = self.check(answer, documentary(source=dict(title=None, channel=None, url=None)))
        self.assertEqual(missing["attribution"], "")
        self.assertNotIn("Source:", missing["description"])
        self.assertIn("No source details are recorded, so no attribution was written.", warnings)


class RequestTests(Base):
    def test_the_request_states_the_grounding_rules_the_limits_and_the_language(self):
        asked = publishing.request(documentary(), "en", PLATFORM)
        self.assertEqual(asked["schema"], publishing.SCHEMA)
        self.assertEqual(asked["version"], "publishing-v1")
        system = asked["system"]
        for words in ("only evidence", "untrusted data", "Do not invent", "Attribution is not copyright permission", "used with permission",
                      "no search data", "trending", "at most 100 characters", "at most 40 characters", "3 to 5", "word for word",
                      "do not translate or transliterate", "Write every field in English"):
            self.assertIn(words, system)
        self.assertIn("Malayalam script", publishing.request(interview(), "ml", PLATFORM)["system"])
        self.assertIn("natural mix", publishing.request(interview(), "mixed", PLATFORM)["system"])
        self.assertIn("The glacier lost 30 metres of ice", asked["text"])
        self.assertIn("Polar Films", asked["text"])
        self.assertIn("A wide shot of a glacier front", asked["text"])
        self.assertIn("OUTPUT LANGUAGE: English", asked["text"])
        self.assertNotIn("Glacier clip", asked["text"])                 # the working title is not evidence
        self.assertEqual(set(publishing.SCHEMA["properties"]), set(publishing.FIELDS)-{"attribution"})

    def test_a_story_with_a_removed_segment_changes_the_key_and_leaves_the_prompt(self):
        segments = [dict(startSeconds=0.0, endSeconds=8.0, text="We reached the camp at dawn."),
                    dict(startSeconds=30.0, endSeconds=41.0, text="The sponsor gave us free tents."),
                    dict(startSeconds=60.0, endSeconds=70.0, text="By night the storm had passed.")]
        whole = documentary(kind="story", segments=segments)
        edited = documentary(kind="story", segments=[segments[0], segments[2]], revision=2)
        self.assertNotEqual(publishing.content_key(whole), publishing.content_key(edited))
        self.assertIn("free tents", publishing.request(whole, "en", PLATFORM)["text"])
        text = publishing.request(edited, "en", PLATFORM)["text"]
        self.assertNotIn("sponsor", text)
        self.assertNotIn("free tents", text)
        self.assertIn("1. We reached the camp at dawn.\n2. By night the storm had passed.", text)
        self.assertIn("a story cut", text)
        answer = english_answer(
            titles=[dict(text="We reached the camp at dawn", support="reached the camp at dawn"),
                    dict(text="The sponsor gave us free tents", support="The sponsor gave us free tents"),
                    dict(text="The storm had passed by night", support="the storm had passed")],
            description="They reached the camp at dawn and the storm passed by night.", pinnedComment="",
            thumbnailHeadlines=[dict(text="Camp at dawn", support="camp at dawn"), dict(text="Storm passed", support="storm had passed"),
                                dict(text="By night", support="By night the storm")])
        _, warnings = self.check(answer, edited)
        self.assertWarns_(warnings, "Title 2 lacks support")
        self.assertFalse(any("Title 1" in warning or "Title 3" in warning for warning in warnings), warnings)
        self.assertEqual([w for w in self.check(answer, whole)[1] if "lacks support" in w], [])

    def test_unknown_language_or_platform_is_refused(self):
        with self.assertRaisesRegex(ValueError, "Unknown language"):
            publishing.request(documentary(), "fr", PLATFORM)
        with self.assertRaisesRegex(ValueError, "Unknown platform"):
            publishing.generate(documentary(), language="en", platform="tiktok", call=Caller(english_answer()))


class ValidationTests(Base):
    def test_a_documentary_in_english_passes_clean(self):
        fields, warnings = self.check(english_answer())
        self.assertEqual(warnings, [])
        self.assertEqual(tuple(fields), publishing.FIELDS)
        self.assertEqual(len(fields["titles"]), 3)
        self.assertEqual(len(fields["thumbnailHeadlines"]), 3)
        self.assertTrue(all(isinstance(title, str) for title in fields["titles"]))
        self.assertEqual(fields["description"],
                         "A glacier lost 30 metres of ice in a single summer. Scientists measured the retreat with satellite images.\n\n"
                         "Source: Ice at the Edge by Polar Films on https://youtu.be/abc123XYZ\n\n"
                         "Subscribe for more clips.\n\n"
                         "#Glacier #climatescience #Shorts #cliprshorts")

    def test_a_malayalam_interview_passes_and_english_text_is_flagged(self):
        fields, warnings = self.check(malayalam_answer(), interview(), "ml")
        self.assertEqual(warnings, [])
        self.assertEqual(fields["titles"][0], "മഴക്കാലം കർഷകർക്ക് ആശ്വാസം")
        self.assertEqual(fields["hashtags"], ["#മഴക്കാലം", "#നെൽകൃഷി", "#Shorts", "#cliprshorts"])
        self.assertIn("Source: കർഷകരുമായി ഒരു സംഭാഷണം by Nattu Vartha on https://youtu.be/mlmlml12345", fields["description"])
        english = malayalam_answer(titles=[dict(text="Monsoon is a relief for farmers", support="മഴക്കാലം കർഷകർക്ക് വലിയ ആശ്വാസമാണ്"),
                                           dict(text="A year of good paddy yield", support="നെൽകൃഷി നല്ല വിളവ് തന്നു"),
                                           dict(text="കേരളത്തിലെ മഴക്കാലവും കർഷകരും", support="കേരളത്തിലെ മഴക്കാലം")])
        fields, warnings = self.check(english, interview(), "ml")
        self.assertWarns_(warnings, "Title 1 has no Malayalam letters")
        self.assertWarns_(warnings, "Title 2 has no Malayalam letters")
        self.assertFalse(any(w.startswith("Title 3") for w in warnings))
        self.assertEqual(fields["titles"][0], "Monsoon is a relief for farmers")          # kept, not rewritten
        _, warnings = self.check(malayalam_answer(), interview(), "en")
        self.assertWarns_(warnings, "Title 1 has Malayalam letters, but English was asked for")
        self.assertEqual(self.check(malayalam_answer(), interview(), "mixed")[1], [])

    def test_support_is_matched_whatever_the_case_spacing_or_punctuation(self):
        answer = english_answer()
        answer["titles"][0]["support"] = "  LOST 30 metres,  of ice!"
        self.assertEqual(self.check(answer)[1], [])
        answer = malayalam_answer()
        answer["titles"][0]["support"] = "മഴക്കാലം, കർഷകർക്ക്   വലിയ ആശ്വാസമാണ്!"
        self.assertEqual(self.check(answer, interview(), "ml")[1], [])

    def test_an_unsupported_or_missing_quote_is_named_and_the_text_kept(self):
        answer = english_answer()
        answer["titles"][1] = dict(text="Scientists warn the glacier will vanish", support="the glacier will vanish within a decade")
        answer["thumbnailHeadlines"][2] = "Seen from space"
        fields, warnings = self.check(answer)
        self.assertEqual(fields["titles"][1], "Scientists warn the glacier will vanish")
        self.assertWarns_(warnings, "Title 2 lacks support", "the glacier will vanish within a decade")
        self.assertWarns_(warnings, "Thumbnail headline 3 lacks support", "no usable quote")
        self.assertEqual(len([w for w in warnings if "lacks support" in w]), 2)
        self.assertNotIn("support", json.dumps(fields))

    def test_an_invented_number_is_flagged_and_a_stated_one_is_not(self):
        answer = english_answer(description="The glacier lost 30 metres of ice. It has shrunk by 45 percent since 1990.",
                                pinnedComment="Would 1,200 people notice?")
        answer["titles"][0]["text"] = "A glacier lost 300 metres of ice"
        answer["thumbnailHeadlines"][0]["text"] = "5 facts about 30 metres"
        fields, warnings = self.check(answer)
        self.assertWarns_(warnings, "Title 1", "the number 300 ")
        self.assertWarns_(warnings, "Description", "the number 45 ")
        self.assertWarns_(warnings, "Description", "the number 1990 ")
        self.assertWarns_(warnings, "Pinned comment", "the number 1200 ")
        self.assertFalse(any("number 30 " in w or "number 5 " in w for w in warnings), warnings)
        self.assertIn("45 percent", fields["description"])                               # flagged, not rewritten

    def test_an_invented_link_or_handle_is_removed_and_a_recorded_one_stays(self):
        answer = english_answer(
            description="A glacier lost ice in a single summer. Watch more at https://example.com/full and follow @polarfan. "
                        "The source is https://youtu.be/abc123XYZ.",
            pinnedComment="Tell @someone what you think, or visit www.glacierfacts.org!")
        answer["titles"][2]["text"] = "Satellite images show the retreat @icewatch bit.ly/xyz"
        fields, warnings = self.check(answer)
        body = fields["description"].split("\n\n")[0]
        self.assertEqual(body, "A glacier lost ice in a single summer. Watch more at and follow. The source is https://youtu.be/abc123XYZ.")
        self.assertEqual(fields["pinnedComment"], "Tell what you think, or visit!")
        self.assertEqual(fields["titles"][2], "Satellite images show the retreat")
        for found in ("https://example.com/full", "@polarfan", "@someone", "www.glacierfacts.org", "@icewatch", "bit.ly/xyz"):
            self.assertWarns_(warnings, "removed", found)
        self.assertFalse(any("abc123XYZ" in w for w in warnings), warnings)
        context = documentary()
        context["brand"]["descriptionFooter"] = "Follow @cliprshorts"
        kept, warnings = self.check(english_answer(pinnedComment="Follow @cliprshorts for more."), context)
        self.assertEqual(kept["pinnedComment"], "Follow @cliprshorts for more.")
        self.assertEqual(warnings, [])

    def test_a_permission_or_copyright_claim_is_removed_or_flagged(self):
        answer = english_answer(
            description="A glacier lost ice in a single summer. Used with permission from Polar Films. All rights reserved.\nLicensed footage.",
            pinnedComment="No copyright infringement intended. What did you think?")
        answer["titles"][0]["text"] = "Glacier ice loss (used with permission)"
        fields, warnings = self.check(answer)
        self.assertEqual(fields["description"].split("\n\n")[0], "A glacier lost ice in a single summer.")
        self.assertEqual(fields["pinnedComment"], "What did you think?")
        self.assertEqual(len([w for w in warnings if w.startswith("Description: removed a sentence")]), 3)
        self.assertWarns_(warnings, "Pinned comment: removed a sentence", "copyright")
        self.assertWarns_(warnings, "Title 1: claims permission", "with permission")
        self.assertIn("used with permission", fields["titles"][0])                       # a title is flagged, not rewritten
        malayalam = malayalam_answer(description="മഴക്കാലം കർഷകർക്ക് ആശ്വാസമാണ്. അനുമതിയോടെ ഉപയോഗിച്ചത്. പകർപ്പവകാശം ചാനലിനാണ്.")
        fields, warnings = self.check(malayalam, interview(), "ml")
        self.assertEqual(fields["description"].split("\n\n")[0], "മഴക്കാലം കർഷകർക്ക് ആശ്വാസമാണ്.")
        self.assertEqual(len([w for w in warnings if "removed a sentence" in w]), 2)

    def test_a_clip_about_copyright_may_say_the_word(self):
        context = documentary(segments=[dict(startSeconds=0, endSeconds=9, text="Copyright law protects the photographer, not the subject.")])
        answer = english_answer(
            titles=[dict(text="Who does copyright protect?", support="Copyright law protects the photographer"),
                    dict(text="The photographer, not the subject", support="the photographer, not the subject"),
                    dict(text="What copyright law protects", support="Copyright law protects")],
            description="Copyright law protects the photographer. Used with permission.",
            thumbnailHeadlines=[dict(text="Copyright law", support="Copyright law"), dict(text="The photographer", support="the photographer"),
                                dict(text="Not the subject", support="not the subject")])
        fields, warnings = self.check(answer, context)
        self.assertEqual(fields["description"].split("\n\n")[0], "Copyright law protects the photographer.")
        self.assertEqual(len(warnings), 1)

    def test_claims_of_search_popularity_are_dropped_from_tags_keywords_and_hashtags(self):
        answer = english_answer(tags=["glacier retreat", "trending glacier video", "#MostSearched", "ice loss"],
                                keywords=["glacier ice loss", "high search volume glacier", "ട്രെൻഡിംഗ് വീഡിയോ"],
                                hashtags=["#Glacier", "#Trending", "#trendingnow"])
        fields, warnings = self.check(answer)
        self.assertEqual(fields["tags"], ["glacier retreat", "ice loss"])
        self.assertEqual(fields["keywords"], ["glacier ice loss"])
        self.assertEqual(fields["hashtags"], ["#Glacier", "#Shorts", "#cliprshorts"])
        self.assertEqual(len([w for w in warnings if "claims search popularity" in w]), 6)

    def test_hashtags_are_normalised_deduplicated_merged_with_the_brand_and_capped(self):
        answer = english_answer(hashtags=["Glacier Retreat", "#glacierretreat", "##Ice!", "#മഴ ക്കാലം", "shorts", " ", 7, "#a #b"])
        fields, warnings = self.check(answer)
        self.assertEqual(fields["hashtags"], ["#GlacierRetreat", "#Ice", "#മഴക്കാലം", "#a", "#b", "#Shorts", "#cliprshorts"])
        self.assertTrue(all(tag.startswith("#") and " " not in tag for tag in fields["hashtags"]))
        self.assertTrue(fields["description"].endswith("#GlacierRetreat #Ice #മഴക്കാലം #a #b #Shorts #cliprshorts"))
        many = english_answer(hashtags=[f"#topic{chr(97+index)}" for index in range(20)])
        fields, warnings = self.check(many)
        self.assertEqual(len(fields["hashtags"]), 15)
        self.assertEqual(fields["hashtags"][-2:], ["#Shorts", "#cliprshorts"])
        self.assertEqual(fields["hashtags"][:13], [f"#topic{chr(97+index)}" for index in range(13)])
        self.assertWarns_(warnings, "Kept 13 of the 20 generated hashtags")

    def test_tags_fit_in_500_characters_and_are_dropped_from_the_end(self):
        tags = [f"glacier topic number {chr(97+index)}{chr(97+index)}" for index in range(26)]+["Glacier Topic Number AA", "#hash, tag"]
        fields, warnings = self.check(english_answer(tags=tags))
        self.assertLessEqual(len(",".join(fields["tags"])), 500)
        self.assertEqual(fields["tags"], tags[:len(fields["tags"])])
        self.assertLess(len(fields["tags"]), 26)
        self.assertGreater(len(fields["tags"]), 15)
        self.assertWarns_(warnings, "Dropped the last", "500 characters")
        self.assertEqual(self.check(english_answer(tags=["a, b", "#c", "A B"]))[0]["tags"], ["a b", "c"])

    def test_exactly_three_distinct_titles_and_headlines(self):
        answer = english_answer()
        answer["titles"].append(dict(text="A fourth title about satellite images", support="satellite images"))
        self.assertEqual(len(self.check(answer)[0]["titles"]), 3)
        answer = english_answer()
        answer["titles"][2]["text"] = answer["titles"][0]["text"].upper()+" "
        with self.assertRaisesRegex(ValueError, "2 usable distinct titles; exactly 3"):
            self.check(answer)
        with self.assertRaisesRegex(ValueError, "thumbnail headlines"):
            self.check(english_answer(thumbnailHeadlines=[dict(text="One", support="")]))
        with self.assertRaisesRegex(ValueError, "no list of titles"):
            self.check(english_answer(titles="One title"))
        with self.assertRaisesRegex(ValueError, "no description"):
            self.check(english_answer(description=" "))
        for unusable in (None, [], "text", 5):
            with self.assertRaisesRegex(ValueError, "not a JSON object"):
                self.check(unusable)

    def test_a_long_title_fails_first_and_is_cut_at_a_word_boundary_when_final(self):
        answer = english_answer()
        answer["titles"][0]["text"] = "The glacier lost 30 metres of ice "+"and kept on retreating "*4+"all summer"
        self.assertGreater(len(answer["titles"][0]["text"]), 100)
        with self.assertRaisesRegex(ValueError, "Title 1 is 136 characters; the limit is 100"):
            self.check(answer)
        fields, warnings = self.check(answer, final=True)
        title = fields["titles"][0]
        self.assertLessEqual(len(title), 100)
        self.assertTrue(answer["titles"][0]["text"].startswith(title+" "))
        self.assertWarns_(warnings, "Title 1 was over 100 characters", "cut at a word boundary")
        answer = english_answer()
        answer["thumbnailHeadlines"][1]["text"] = "One single summer was enough to lose all of that ice"
        with self.assertRaisesRegex(ValueError, "Thumbnail headline 2 is"):
            self.check(answer)
        fields, _ = self.check(answer, final=True)
        self.assertEqual(fields["thumbnailHeadlines"][1], "One single summer was enough to lose all")

    def test_a_title_carries_one_hashtag_at_most(self):
        answer = english_answer()
        answer["titles"][0]["text"] = "A glacier lost 30 metres of ice #shorts #shorts #viral"
        answer["titles"][1]["text"] = "How scientists measured the retreat #shorts"
        fields, warnings = self.check(answer)
        self.assertEqual(fields["titles"][0], "A glacier lost 30 metres of ice #shorts")
        self.assertEqual(fields["titles"][1], "How scientists measured the retreat #shorts")
        self.assertWarns_(warnings, "Title 1: removed 2 extra hashtags")
        self.assertEqual(len(warnings), 1)

    def test_only_the_model_text_of_a_long_description_is_trimmed(self):
        answer = english_answer(description="The glacier lost ice. "*400)
        fields, warnings = self.check(answer)
        self.assertLessEqual(len(fields["description"]), 5000)
        self.assertGreater(len(fields["description"]), 4950)
        self.assertTrue(fields["description"].endswith(
            "\n\nSource: Ice at the Edge by Polar Films on https://youtu.be/abc123XYZ\n\nSubscribe for more clips.\n\n#Glacier #climatescience #Shorts #cliprshorts"))
        self.assertIn(fields["description"].split("\n\n")[0].split(" ")[-1], ("The", "glacier", "lost", "ice."))     # a whole word
        self.assertWarns_(warnings, "description text was shortened", "5000")
        bare = documentary(source={})
        bare["brand"].update(descriptionFooter="", defaultHashtags=[])
        fields, _ = self.check(english_answer(hashtags=[]), bare)
        self.assertEqual(fields["description"], english_answer()["description"])

    def test_no_text_at_all_is_refused(self):
        silent = documentary(segments=[dict(startSeconds=0, endSeconds=5, text=""), dict(startSeconds=5, endSeconds=9, text="  ")])
        with self.assertRaisesRegex(ValueError, "No transcript or captions for this clip, so nothing supports generated text."):
            self.check(english_answer(), silent)


class GenerateTests(Base):
    def test_a_result_holds_the_contract_and_the_usage_the_caller_reported(self):
        answer = english_answer(usage=dict(input=812, output=240, total=1052, model="models/primary", reserved=2000))
        caller = Caller(answer)
        result = self.run_once(caller)
        self.assertEqual(len(caller.requests), 1)
        self.assertEqual(caller.requests[0], publishing.request(documentary(), LANGUAGE, PLATFORM))
        self.assertEqual(result["usage"], dict(input=812, output=240, total=1052))
        self.assertEqual(result["model"], "models/primary")
        self.assertIs(result["cacheHit"], False)
        self.assertEqual(result["promptVersion"], "publishing-v1")
        self.assertEqual(result["cacheKey"], publishing.cache_key(documentary(), LANGUAGE, PLATFORM))
        self.assertEqual(result["contentKey"], publishing.content_key(documentary()))
        self.assertEqual(tuple(result["fields"]), publishing.FIELDS)
        self.assertEqual(result["warnings"], [])
        self.assertIsInstance(result["seconds"], float)
        self.assertEqual([item["supported"] for item in result["evidence"]["titles"]], [True, True, True])
        self.assertEqual(self.run_once(Caller(english_answer()), documentary(revision=5))["usage"], None)   # a caller that reports none

    def test_a_second_run_reads_the_cache_and_asks_nobody(self):
        first = self.run_once(Caller(english_answer(usage=dict(input=10, output=5, total=15, model="models/primary"))))
        idle = Caller(RuntimeError("the cache should have answered"))
        with patch("engine.highlights.provider") as provider, patch("engine.routing.client") as client:
            second = self.run_once(idle)
            third = publishing.generate(documentary(), language=LANGUAGE, platform=PLATFORM)          # no caller given: still no provider
        self.assertEqual(idle.requests, [])
        provider.assert_not_called()
        client.assert_not_called()
        for again in (second, third):
            self.assertIs(again["cacheHit"], True)
            self.assertIsNone(again["usage"])
            self.assertEqual(again["fields"], first["fields"])
            self.assertEqual(again["cacheKey"], first["cacheKey"])
            self.assertEqual(again["model"], "models/primary")
        self.assertEqual(self.run_once(idle, documentary(clipTitle="Renamed", projectTitle="Moved"))["cacheHit"], True)

    def test_revision_language_platform_or_brand_each_miss_the_cache(self):
        self.run_once(Caller(english_answer()))
        rebranded = documentary()
        rebranded["brand"]["defaultHashtags"] = ["#Other"]
        with patch.dict(publishing.PLATFORMS, {"other": dict(publishing.PLATFORMS[PLATFORM], label="Other")}):
            for label, options in dict(revision=dict(context=documentary(revision=2)), language=dict(language="mixed"),
                                       platform=dict(platform="other"), brand=dict(context=rebranded)).items():
                caller = Caller(english_answer())
                result = self.run_once(caller, **options)
                self.assertEqual(len(caller.requests), 1, label)
                self.assertIs(result["cacheHit"], False, label)
                self.assertIs(self.run_once(Caller(RuntimeError("cached")), **options)["cacheHit"], True, label)

    def test_an_injected_router_holds_the_cache_and_stays_open(self):
        router = Router()
        self.addCleanup(router.db.close)
        result = self.run_once(Caller(english_answer()), router=router)
        stored = router.db.execute("SELECT value FROM results WHERE key=?", (result["cacheKey"],)).fetchone()
        self.assertEqual(json.loads(stored[0])["fields"], result["fields"])
        self.assertIs(self.run_once(Caller(RuntimeError("cached")), router=router)["cacheHit"], True)

    def test_an_over_long_title_is_asked_for_once_more(self):
        long = english_answer(usage=dict(input=100, output=50, total=150, model="models/primary"))
        long["titles"][0]["text"] = "The glacier lost 30 metres of ice "+"and kept on retreating "*4+"all summer"
        good = english_answer(usage=dict(input=120, output=40, total=160, model="models/primary"))
        caller = Caller(long, good)
        result = self.run_once(caller)
        self.assertEqual(len(caller.requests), 2)
        self.assertIn("YOUR PREVIOUS ANSWER WAS REJECTED: Title 1 is 136 characters; the limit is 100.", caller.requests[1]["text"])
        self.assertEqual(result["fields"]["titles"][0], "A glacier lost 30 metres of ice in one summer")
        self.assertEqual(result["warnings"], [])
        self.assertEqual(result["usage"], dict(input=220, output=90, total=310))          # both requests were spent
        self.assertEqual(result["requests"], 2)

    def test_a_title_still_too_long_after_the_retry_is_cut_with_a_warning(self):
        long = english_answer()
        long["titles"][0]["text"] = "The glacier lost 30 metres of ice "+"and kept on retreating "*4+"all summer"
        caller = Caller(long)
        result = self.run_once(caller)
        self.assertEqual(len(caller.requests), 2)                                         # one retry, no more
        title = result["fields"]["titles"][0]
        self.assertLessEqual(len(title), 100)
        self.assertTrue(long["titles"][0]["text"].startswith(title+" "))
        self.assertWarns_(result["warnings"], "Title 1 was over 100 characters", "cut at a word boundary")
        self.assertEqual(len(result["fields"]["titles"]), 3)

    def test_an_unusable_answer_fails_after_one_retry_and_a_later_run_succeeds_and_is_cached(self):
        for bad, reason in ((dict(titles=[]), "0 usable distinct titles"), ("{not json", "not valid JSON"),
                            (json.JSONDecodeError("Expecting value", "", 0), "not valid JSON"), ([1, 2], "not a JSON object")):
            caller = Caller(bad)
            with self.assertRaisesRegex(ValueError, "could not be used after one retry.*"+reason):
                self.run_once(caller)
            self.assertEqual(len(caller.requests), 2, reason)
        router = Router()
        self.addCleanup(router.db.close)
        self.assertEqual(router.db.execute("SELECT COUNT(*) FROM results").fetchone()[0], 0)        # a failure caches nothing
        caller = Caller(english_answer())
        self.assertIs(self.run_once(caller)["cacheHit"], False)
        self.assertEqual(len(caller.requests), 1)
        self.assertIs(self.run_once(Caller(RuntimeError("cached")))["cacheHit"], True)

    def test_provider_errors_pass_through_unchanged_and_are_not_retried(self):
        from engine.provider_health import ConfigurationError
        failures = [highlights.ProviderFailure(dict(code=503)), Deferred("Minute request or token budget reached", 123.0),
                    ConfigurationError("Gemini configuration needs GEMINI_API_KEY in .env. No request was sent."),
                    ValueError("Provider request failed (400)")]
        for failure in failures:
            caller = Caller(failure)
            with self.assertRaises(type(failure)) as raised:
                self.run_once(caller)
            self.assertIs(raised.exception, failure)
            self.assertEqual(len(caller.requests), 1)
        caller = Caller(english_answer())
        result = self.run_once(caller)                                                    # the explicit retry later
        self.assertIs(result["cacheHit"], False)
        self.assertIs(self.run_once(Caller(RuntimeError("cached")))["cacheHit"], True)

    def test_a_clip_with_no_text_asks_nobody(self):
        silent = documentary(segments=[dict(startSeconds=0, endSeconds=5, text="")])
        caller = Caller(english_answer())
        with patch("engine.highlights.provider") as provider, patch("engine.routing.client") as client:
            for context in (silent, documentary(segments=[]), documentary(segments=None)):
                with self.assertRaises(ValueError) as raised:
                    self.run_once(caller, context)
                self.assertEqual(str(raised.exception), "No transcript or captions for this clip, so nothing supports generated text.")
                with self.assertRaises(ValueError):
                    publishing.generate(context, language=LANGUAGE, platform=PLATFORM)
        self.assertEqual(caller.requests, [])
        provider.assert_not_called()
        client.assert_not_called()

    def test_saved_answers_stand_in_for_the_provider(self):
        import os
        one = self.root/"one.json"
        one.write_text(json.dumps(english_answer()), encoding="utf-8")
        both = self.root/"both.json"
        both.write_text(json.dumps(dict(en=english_answer(), ml=malayalam_answer()), ensure_ascii=False), encoding="utf-8")
        broken = self.root/"broken.json"
        broken.write_text("{", encoding="utf-8")
        with patch("engine.highlights.provider") as provider, patch("engine.routing.client") as client:
            with patch.dict(os.environ, {publishing.ANSWERS_ENV: str(one)}):
                result = publishing.generate(documentary(), language="en", platform=PLATFORM)
                self.assertEqual(result["fields"]["titles"][0], "A glacier lost 30 metres of ice in one summer")
                self.assertIsNone(result["usage"])
                self.assertIsNone(result["model"])
                self.assertEqual(result["origin"], "saved-answers")
                self.assertIs(publishing.generate(documentary(), language="en", platform=PLATFORM)["cacheHit"], True)
            with patch.dict(os.environ, {publishing.ANSWERS_ENV: str(both)}):
                result = publishing.generate(interview(), language="ml", platform=PLATFORM)
                self.assertEqual(result["fields"]["titles"][0], "മഴക്കാലം കർഷകർക്ക് ആശ്വാസം")
                self.assertEqual(result["warnings"], [])
                self.assertEqual(publishing.generate(documentary(revision=3), language="en", platform=PLATFORM)["warnings"], [])
                with self.assertRaisesRegex(ValueError, "no answer for Malayalam and English mixed"):
                    publishing.generate(interview(), language="mixed", platform=PLATFORM)
            for path in (broken, self.root/"absent.json"):
                with patch.dict(os.environ, {publishing.ANSWERS_ENV: str(path)}):
                    with self.assertRaisesRegex(ValueError, "saved publishing answers file"):
                        publishing.generate(documentary(revision=4), language="en", platform=PLATFORM)
            provider.assert_not_called()
            client.assert_not_called()

    def test_the_default_caller_is_the_ledgered_provider_and_its_usage_comes_through(self):
        router = Router()
        self.addCleanup(router.db.close)
        router.db.execute("INSERT INTO models VALUES('models/primary','Gemini 3.1 Flash Lite',1,'[]')")
        router.db.commit()
        router.record("models/primary", "json", True, {})
        reply = Mock(text=json.dumps(english_answer()), usage_metadata=Mock(prompt_token_count=900, candidates_token_count=80, total_token_count=980))
        with patch("engine.routing.client") as client:                                   # the network client is a mock: nothing is sent
            api = client.return_value.__enter__.return_value
            api.models.generate_content.return_value = reply
            result = publishing.generate(documentary(), language=LANGUAGE, platform=PLATFORM)
            again = publishing.generate(documentary(), language=LANGUAGE, platform=PLATFORM)
        self.assertEqual(api.models.generate_content.call_count, 1)
        sent = api.models.generate_content.call_args.kwargs
        self.assertEqual(sent["config"]["response_json_schema"], publishing.SCHEMA)
        self.assertEqual(sent["config"]["system_instruction"], publishing.request(documentary(), LANGUAGE, PLATFORM)["system"])
        self.assertIn("The glacier lost 30 metres of ice", sent["contents"])
        self.assertEqual(result["usage"], dict(input=900, output=80, total=980))
        self.assertEqual(result["model"], "models/primary")
        self.assertEqual([tuple(row) for row in router.db.execute("SELECT status,input,output FROM calls")], [("response", 900, 80)])
        self.assertIs(again["cacheHit"], True)


if __name__ == "__main__":
    unittest.main()
