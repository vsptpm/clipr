"""LFA-012: the render command and caption measurement work in owned, marked folders (engine.workspace)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from engine import caption_placement, workspace
from engine.caption_styles import TEMPLATES


class OwnedTemporaryFolders(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def leftover(self, seen):
        """The folder as a killed process would leave it: same name and marker, owner no longer running."""
        folder = self.root/seen["name"]
        folder.mkdir()
        (folder/"partial.bin").write_bytes(b"x")
        (folder/workspace.MARKER).write_text(json.dumps(dict(seen["record"], started=seen["record"]["started"]-1000)),
                                             encoding="utf-8")
        return folder

    def test_caption_measurement_uses_an_owned_folder_and_leaves_nothing(self):
        seen = {}
        def run(command, **options):
            work = Path(options["cwd"])
            seen.update(name=work.name, parent=work.parent, record=workspace.owned(work, self.root))
            return SimpleNamespace(returncode=1, stdout=b"")
        clip = dict(captions=[dict(start=0, end=1, text="One"), dict(start=1, end=2, text="Two")])
        style = dict(template=next(iter(TEMPLATES)), stroke=2, shadow=1)
        with mock.patch.dict(os.environ, {"CLIPR_TEMP_DIR": str(self.root)}), \
                mock.patch("engine.media.video_filters", return_value="null,fps=30"), \
                mock.patch.object(caption_placement.subprocess, "run", side_effect=run):
            self.assertEqual(caption_placement.rendered_sizes(clip, style, 2.0), [None, None])
        self.assertEqual(seen["parent"], self.root)
        self.assertTrue(seen["name"].startswith("clipr-captions-"))
        self.assertIsNotNone(seen["record"], "the folder carried Clipr's owner marker while in use")
        self.assertEqual(seen["record"]["kind"], "captions")
        self.assertTrue(workspace.alive(seen["record"]))
        self.assertEqual(list(self.root.iterdir()), [], "removed when the measurement ends")
        left = self.leftover(seen)
        self.assertEqual(workspace.sweep(self.root), [left.name], "a stopped measurement's folder goes at the next sweep")

    def test_render_command_uses_an_owned_folder_in_the_output_folder_and_leaves_only_the_run(self):
        from engine import __main__ as command
        seen = {}
        output = self.root/"job"
        timeline = self.root/"timeline.json"
        timeline.write_text(json.dumps({"clips": [{"start": 0, "end": 5}]}), encoding="utf-8")
        source = self.root/"source.mp4"
        source.write_bytes(b"media")
        def render(source, meta, clip, target, work):
            seen.update(name=work.name, parent=work.parent, record=workspace.owned(work, output.resolve()))
            target.write_bytes(b"clip")
        argv = ["engine", "render", "--input", str(source), "--timeline", str(timeline), "--confirm-rights",
                "--output", str(output)]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(command, "load_settings"), \
                mock.patch("engine.runtime.check_engine"), mock.patch.object(command, "probe", return_value={"duration": 60}), \
                mock.patch.object(command, "validate", return_value=[{"start": 0, "end": 5}]), \
                mock.patch.object(command, "render", side_effect=render), mock.patch("builtins.print"):
            command.main()
        self.assertEqual(seen["parent"], output.resolve())
        self.assertTrue(seen["name"].startswith("clipr-export-"))
        self.assertIsNotNone(seen["record"], "the folder carried Clipr's owner marker while in use")
        self.assertTrue(workspace.alive(seen["record"]))
        runs = list(output.iterdir())
        self.assertEqual(len(runs), 1, "only the published run folder remains")
        self.assertTrue(runs[0].name.startswith("run-"))
        self.assertEqual(sorted(path.name for path in runs[0].iterdir()), ["clip-01.mp4", "report.json", "timeline.json"])
        self.root, kept = output.resolve(), self.root
        left = self.leftover(seen)
        self.assertEqual(workspace.sweep(output), [left.name], "a stopped render's folder goes at the next sweep")
        self.assertTrue(runs[0].is_dir(), "the sweep leaves the published run alone")
        self.root = kept


if __name__ == "__main__":
    unittest.main()
