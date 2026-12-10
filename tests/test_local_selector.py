"""Local selector (EDT-013): the contract with a local model, checked against a fake Ollama server. No model runs.

These tests show the machinery: offered ids only, bounded answers, progress, cancellation, refusal of a missing or
unapproved model, token-sized windows and the no-model baseline. They say nothing about a real model's choices.
"""
import json
import os
import stat
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from engine import highlights, local_selector
from engine.stages import Store
from engine.workspace import Cancelled

sys.path.insert(0, str(Path(__file__).parent))
from test_highlights import talk  # noqa: E402


class FakeOllama:
    """Answers /api/chat with a scripted stream and records each request body."""
    def __init__(self, answer):
        self.answer, self.bodies = answer, []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                owner.bodies.append(body)
                chunks = owner.answer(body) if callable(owner.answer) else owner.answer
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson")
                self.end_headers()
                for chunk in chunks:
                    self.wfile.write((json.dumps(chunk)+"\n").encode())
                    self.wfile.flush()

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return dict(url=f"http://127.0.0.1:{self.server.server_address[1]}", version="test")

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


def stream(text, reason="stop"):
    """An Ollama chat stream that writes `text` in pieces."""
    pieces = [text[i:i+7] for i in range(0, len(text), 7)]
    return ([dict(message=dict(content=piece), done=False) for piece in pieces]
            + [dict(message=dict(content=""), done=True, done_reason=reason, prompt_eval_count=900, eval_count=len(pieces),
                    load_duration=2e9, prompt_eval_duration=3e9, eval_duration=4e9)])


def choose_first(body):
    """Pick the first offered candidate of the schema's enum."""
    ids = body["format"]["properties"]["highlights"]["items"]["properties"]["candidate"]["enum"]
    return stream(json.dumps(dict(highlights=[dict(candidate=ids[0], title="First", reason="r", topic="t", score=70)])))


RULES = dict(context=4096, output=640, seed=7, timeout=30, tokenizer=Path("missing"))


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"CLIPR_HIGHLIGHT_PROMPT": "v3"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.source = talk(20)
        self.rows = highlights.rows(self.source)

    def request(self):
        window = highlights.windows(self.rows)[0]
        return dict(highlights.prompt(self.rows, window, 15, 60, 4), window=0)

    def test_the_schema_offers_exactly_the_printed_candidates(self):
        request = self.request()
        ids = local_selector.offered(request)
        found = highlights.candidates(self.rows, highlights.windows(self.rows)[0], 15, 60)
        expected = [f"{self.rows[start]['id']}+{end-start}" for start in sorted(found) for end in found[start]]
        self.assertEqual(ids, expected)
        schema = local_selector.schema(request, 4)
        item = schema["properties"]["highlights"]
        self.assertEqual(item["maxItems"], 4)
        self.assertEqual(item["items"]["properties"]["candidate"]["enum"], ids)
        self.assertFalse(item["items"]["additionalProperties"])

    def test_a_local_run_is_validated_labelled_and_resumable(self):
        with FakeOllama(choose_first) as server, tempfile.TemporaryDirectory() as folder:
            call = local_selector.caller(server, "fake:model", RULES, count_tokens=lambda text: len(text)//4)
            rules = local_selector.window_rules(RULES, (lambda text: len(text)//4, "quarter"))
            with Store(Path(folder)/"s.sqlite3") as store:
                result = highlights.build(self.source, call, model_id="local-ai:test", store=store, run_id="r1", window_rules=rules)
                again = highlights.build(self.source, call, model_id="local-ai:test", store=store, run_id="r1", window_rules=rules)
        self.assertTrue(result["complete"])
        self.assertEqual(result["origin"]["kind"], "local-ai")
        self.assertTrue(all(item["source"] == "local-ai" for item in result["recommendations"]))
        self.assertTrue(all("narrativeFlags" in item for item in result["recommendations"]))
        read = [entry for entry in result["windows"] if entry["state"] == "read"]
        self.assertGreater(len(read), 1)                       # token windows are smaller than the default ones
        self.assertTrue(all(entry["usage"]["local"] and entry["usage"]["promptTokens"] == 900 for entry in read))
        self.assertEqual(again["requests"]["made"], 0)

    def test_request_options_pin_sampling_and_context(self):
        fake = FakeOllama(choose_first)
        with fake as server:
            call = local_selector.caller(server, "fake:model", RULES, count_tokens=lambda text: 10)
            answer = call(self.request())
        self.assertEqual(answer["highlights"][0]["title"], "First")
        self.assertEqual(answer["usage"]["outputSeconds"], 4.0)
        options = fake.bodies[0]["options"]
        self.assertEqual((options["temperature"], options["seed"], options["num_ctx"], options["num_predict"]), (0, 7, 4096, 640))
        self.assertEqual(fake.bodies[0]["model"], "fake:model")

    def test_only_the_candidate_wording_is_answered(self):
        with patch.dict(os.environ, {"CLIPR_HIGHLIGHT_PROMPT": "v1"}):
            request = dict(highlights.prompt(self.rows, highlights.windows(self.rows)[0], 15, 60, 4), window=0)
        call = local_selector.caller(dict(url="http://127.0.0.1:9"), "fake:model", RULES, count_tokens=len)
        with self.assertRaises(local_selector.LocalModelError):
            call(request)

    def test_an_answer_cut_off_by_the_output_limit_fails_the_window(self):
        with FakeOllama(lambda body: stream('{"highlights": [', reason="length")) as server, tempfile.TemporaryDirectory() as folder:
            call = local_selector.caller(server, "fake:model", RULES, count_tokens=lambda text: 10)
            with Store(Path(folder)/"s.sqlite3") as store:
                result = highlights.build(self.source, call, model_id="local-ai:test", store=store, attempts=1)
        self.assertFalse(result["complete"])
        self.assertTrue(all(entry["state"] == "failed" for entry in result["windows"]))
        self.assertTrue(result["coverage"]["unread"])

    def test_a_prompt_over_the_context_is_refused_before_sending(self):
        call = local_selector.caller(dict(url="http://127.0.0.1:9"), "fake:model", RULES, count_tokens=lambda text: 4000)
        with self.assertRaisesRegex(local_selector.LocalModelError, "over the local context"):
            call(self.request())

    def test_cancellation_stops_a_streaming_answer(self):
        def slow(body):
            return stream(json.dumps(dict(highlights=[])))
        calls = []

        def report(progress=None, detail=None):
            calls.append(detail)
            raise Cancelled()
        with FakeOllama(slow) as server, patch.object(local_selector.time, "monotonic", side_effect=iter(range(0, 10**6, 2)).__next__):
            call = local_selector.caller(server, "fake:model", RULES, count_tokens=lambda text: 10)
            with self.assertRaises(Cancelled):
                call(dict(self.request(), report=report))
        self.assertTrue(calls and "tokens written" in calls[0])


class ArtifactTests(unittest.TestCase):
    def write(self, folder, name, model_digest, size=4):
        models = Path(folder)
        blob = models/"blobs"/model_digest.replace(":", "-")
        blob.parent.mkdir(parents=True, exist_ok=True)
        blob.write_bytes(b"x"*size)
        config = models/"blobs"/"sha256-c"
        config.write_bytes(b"{}")
        manifest = local_selector.manifest_path(models, name)
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps(dict(config=dict(digest="sha256:c", size=2, mediaType="config"),
                                            layers=[dict(digest=model_digest, size=4, mediaType="application/vnd.ollama.image.model")])))
        return models

    def test_a_missing_model_is_refused_and_never_pulled(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(local_selector.LocalModelError, "does not download"):
            local_selector.verify(folder, local_selector.DEFAULT_MODEL)

    def test_an_unapproved_build_of_a_pinned_name_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            models = self.write(folder, local_selector.DEFAULT_MODEL, "sha256:"+"0"*64)
            with self.assertRaisesRegex(local_selector.LocalModelError, "approved build"):
                local_selector.verify(models, local_selector.DEFAULT_MODEL)

    def test_an_incomplete_layer_is_refused(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(local_selector.PINNED, {"other:tag": "sha256:"+"1"*64}):
            models = self.write(folder, "other:tag", "sha256:"+"1"*64, size=3)
            with self.assertRaisesRegex(local_selector.LocalModelError, "incomplete"):
                local_selector.verify(models, "other:tag")
            models = self.write(folder, "other:tag", "sha256:"+"1"*64, size=4)
            self.assertEqual(local_selector.verify(models, "other:tag")["layers"], 2)
            with self.assertRaisesRegex(local_selector.LocalModelError, "damaged"):
                local_selector.verify(models, "other:tag", check_hashes=True)

    def test_a_missing_runtime_is_refused(self):
        with self.assertRaisesRegex(local_selector.LocalModelError, "not installed"):
            with local_selector.runtime(dict(RULES, binary=Path("/nonexistent/ollama"), models=Path(tempfile.gettempdir()))):
                pass

    @unittest.skipIf(os.name == "nt", "a shell-script stand-in for the runtime")
    def test_the_runtime_is_private_and_stopped_on_exit(self):
        script = (f"#!{sys.executable}\nimport http.server, json, os, sys\n"
                  "host, port = os.environ['OLLAMA_HOST'].split(':')\n"
                  "open(os.path.join(os.environ['HOME'], 'env.json'), 'w').write(json.dumps({k: v for k, v in os.environ.items() if k.startswith(('OLLAMA', 'GEMINI', 'LLAMA'))}))\n"
                  "class H(http.server.BaseHTTPRequestHandler):\n"
                  "    def log_message(self, *a): pass\n"
                  "    def do_GET(self):\n"
                  "        self.send_response(200); self.end_headers(); self.wfile.write(b'{\"version\": \"9.9\"}')\n"
                  "http.server.HTTPServer((host, int(port)), H).serve_forever()\n")
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"GEMINI_API_KEY": "secret", "CLIPR_STATE_DIR": tempfile.gettempdir(),
                                                                          "CLIPR_LOCAL_SELECTOR_MIN_AVAILABLE_MB": "0"}):
            binary = Path(folder)/"ollama"
            binary.write_text(script)
            binary.chmod(binary.stat().st_mode | stat.S_IEXEC)
            models = Path(folder)/"models"
            models.mkdir()
            with local_selector.runtime(dict(RULES, binary=binary, models=models)) as server:
                process = server["process"]
                self.assertEqual(server["version"], "9.9")
                self.assertTrue(server["url"].startswith("http://127.0.0.1:"))
            self.assertIsNotNone(process.poll())
            env = json.loads((Path(folder)/"home"/"env.json").read_text())
        self.assertEqual(env["OLLAMA_NO_CLOUD"], "1")
        self.assertEqual(env["OLLAMA_MODELS"], str(models))
        self.assertNotIn("GEMINI_API_KEY", env)
        self.assertEqual(env["LLAMA_ARG_CACHE_RAM"], "0")

    def test_the_model_is_refused_when_memory_is_short(self):
        from engine.workspace import ResourceLimit
        low = type("Memory", (), {"available": 1 << 30})()
        with patch("psutil.virtual_memory", return_value=low), patch.dict(os.environ, {"CLIPR_LOCAL_SELECTOR_MIN_AVAILABLE_MB": "3800"}):
            with self.assertRaisesRegex(ResourceLimit, "available memory"):
                local_selector.admit(RULES)

    def test_one_heavy_model_at_a_time(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"CLIPR_STATE_DIR": folder}):
            with local_selector.heavy_slot():
                waited = []
                with self.assertRaises(Cancelled):
                    with local_selector.heavy_slot(cancelled=lambda: waited.append(1) or len(waited) > 2):
                        pass
                self.assertEqual(len(waited), 3)
            with local_selector.heavy_slot():                 # free again once the holder has left
                pass


class WindowAndBaselineTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"CLIPR_HIGHLIGHT_PROMPT": "v3"})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_token_windows_stay_inside_the_budget_and_change_the_stage_identity(self):
        source = talk(40)
        rows = highlights.rows(source)
        count = lambda text: len(text)//3
        rules = local_selector.window_rules(RULES, (count, "third"))
        spans = highlights.windows(rows, **{k: v for k, v in rules.items() if k != "costName"})
        budget = RULES["context"]-RULES["output"]-580
        self.assertTrue(all(sum(count(rows[i]["text"])+30 for i in range(a, b+1)) <= budget for a, b in spans))
        exact = local_selector.window_rules(RULES, (count, "third"), row_list=rows, maximum=60)
        for a, b in highlights.windows(rows, **{k: v for k, v in exact.items() if k != "costName"}):
            request = highlights.prompt(rows, (a, b), 15, 60, 4)
            self.assertLessEqual(count(request["system"])+count(request["text"])+40, RULES["context"]-RULES["output"])
        self.assertEqual(sorted({i for a, b in spans for i in range(a, b+1)}), list(range(len(rows))))
        answer = lambda request: dict(highlights=[])
        with tempfile.TemporaryDirectory() as folder, Store(Path(folder)/"s.sqlite3") as store:
            highlights.build(source, answer, model_id="local-ai:x", store=store, run_id="a", window_rules=rules)
            second = highlights.build(source, answer, model_id="local-ai:x", store=store, run_id="b")
        self.assertGreater(second["requests"]["made"], 0)      # default windows are other stages, not reused token windows

    def test_the_baseline_chooses_offered_candidates_that_do_not_overlap(self):
        source = talk(20)
        call = local_selector.baseline(source)
        result = highlights.build(source, call, model_id="deterministic:test")
        self.assertEqual(result["origin"]["kind"], "deterministic")
        self.assertTrue(result["complete"])
        refused = [item for entry in result["windows"] for item in entry.get("refused", ())]
        self.assertEqual(refused, [])
        spans = sorted((item["startSeconds"], item["endSeconds"]) for item in result["recommendations"])
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(spans, spans[1:])))


class NarrativeFlagTests(unittest.TestCase):
    def rows(self, *texts):
        return [dict(id=f"r{i:05d}", start=i*5.0, end=i*5.0+4.5, text=text) for i, text in enumerate(texts)]

    def test_flags(self):
        rows = self.rows("Intro here.", "And then it broke.", "What happened next?", "It exploded.", "There were three phases:")
        self.assertEqual(highlights.narrative_flags(rows, 0, 0), [])
        self.assertIn("starts on a connective", highlights.narrative_flags(rows, 1, 1))
        self.assertIn("ends on a question answered right after", highlights.narrative_flags(rows, 1, 2))
        self.assertIn("ends announcing more", highlights.narrative_flags(rows, 3, 4))
        self.assertIn("ends without closing punctuation", highlights.narrative_flags(self.rows("It was so", "x."), 0, 0))
        self.assertIn("starts on a reference to something earlier", highlights.narrative_flags(self.rows("A.", "He left."), 1, 1))

    def test_origin_kinds(self):
        self.assertEqual(highlights.origin_kind("provider:transcript-route"), "gemini")
        self.assertEqual(highlights.origin_kind("local-ai:ollama"), "local-ai")
        self.assertEqual(highlights.origin_kind("deterministic:x"), "deterministic")
        self.assertEqual(highlights.origin_kind("saved-answers:a.json"), "saved-answers")
        self.assertEqual(highlights.origin_kind("stand-in"), "unnamed")


class ApprovedModelTests(unittest.TestCase):
    def test_only_pinned_models_load_and_evaluation_models_are_not_selectors(self):
        from engine import local_selector
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(local_selector.LocalModelError, "not an approved model"):
                local_selector.verify(folder, "llama3:8b")
        self.assertTrue(local_selector.EVALUATION_ONLY <= set(local_selector.PINNED))
        self.assertNotIn(local_selector.DEFAULT_MODEL, local_selector.EVALUATION_ONLY)


class LanguageRefusalTests(unittest.TestCase):
    """EDT-015: the local selector runs on English projects and transcripts only."""
    def test_english_passes_and_other_languages_are_refused(self):
        from engine.local_selector import language_refusal
        self.assertIsNone(language_refusal("en"))
        self.assertIsNone(language_refusal("en-US", {"language": {"requested": "en", "scripts": {"LATIN": 0.99}}}))
        self.assertIsNone(language_refusal(document={"segments": []}))
        self.assertIn("Malayalam", language_refusal("ml"))
        self.assertIn("Malayalam", language_refusal(document={"language": {"requested": "ml"}}))
        self.assertIn("Hindi", language_refusal("en", {"language": {"requested": "en", "detected": "hi"}}))
        self.assertIn("Latin script", language_refusal(document={"language": {"scripts": {"MALAYALAM": 0.9, "LATIN": 0.1}}}))


if __name__ == "__main__":
    unittest.main()
