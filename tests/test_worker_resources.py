"""Worker ceilings must stop local jobs before they can exhaust a small host."""
import os
import socket
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from studio.api import app
from studio.store import database, enqueue
from studio.worker import claim, supervise, work
from studio.__main__ import port_free


class WorkerResourceTests(unittest.TestCase):
    @unittest.skipIf(os.name=="nt","POSIX socket reuse contract")
    def test_port_probe_rejects_listeners_and_accepts_a_closed_connection(self):
        with socket.socket() as server:
            server.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            server.bind(("127.0.0.1",0))
            port = server.getsockname()[1]
            server.listen()
            self.assertFalse(port_free(port))
            with socket.create_connection(("127.0.0.1",port)) as client:
                connection,_ = server.accept()
                connection.close()
                self.assertEqual(client.recv(1),b"")
        self.assertTrue(port_free(port))

    def test_export_is_refused_before_launch_when_disk_or_memory_is_exhausted(self):
        for setting, value, detail in (("CLIPR_LOCAL_MIN_FREE_BYTES",str(2**62),"free disk"),
                                       ("CLIPR_LOCAL_MAX_MEMORY_BYTES","1","memory")):
            with self.subTest(setting=setting), tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
                    "CLIPR_STUDIO_DIR":str(Path(tmp)/"studio"), "CLIPR_STATE_DIR":str(Path(tmp)/"state"),
                    setting:value}), TestClient(app) as client:
                project = client.post("/api/projects",json={"duration":60,"title":"Resource control","local":True}).json()
                with database() as db:
                    key = enqueue(db,project["id"],"export",{})
                with patch("studio.worker.subprocess.Popen") as launch:
                    work(once=True)
                    launch.assert_not_called()
                with database() as db:
                    row = db.execute("SELECT state,detail FROM jobs WHERE id=?",(key,)).fetchone()
                self.assertEqual(row["state"],"failed")
                self.assertIn(detail,row["detail"])

    def test_running_stage_is_reaped_on_memory_limit(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
                "CLIPR_STUDIO_DIR":str(Path(tmp)/"studio"),"CLIPR_STATE_DIR":str(Path(tmp)/"state"),
                "CLIPR_LOCAL_MAX_MEMORY_BYTES":"1"}), TestClient(app) as client:
            project = client.post("/api/projects",json={"duration":60,"title":"Memory control","local":True}).json()
            with database() as db:
                key = enqueue(db,project["id"],"transcript-highlights",{})
            claim()
            real = subprocess.Popen
            children = []
            def launch(*args,**kwargs):
                child = real(*args,**kwargs)
                children.append(child)
                return child
            log = Path(tmp)/"stage.log"
            with patch("studio.worker.subprocess.Popen",side_effect=launch):
                code = supervise(key,[sys.executable,"-c","import time; time.sleep(60)"],log,"building-transcript",lambda: "")
            self.assertEqual(code,1)
            self.assertIsNotNone(children[0].poll())
            self.assertIn("over the limit",log.read_text())

    def test_worker_sigterm_releases_its_lock_and_heartbeat(self):
        if os.name=="nt":
            self.skipTest("POSIX signal contract; Windows launcher uses a Job Object")
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ,CLIPR_STUDIO_DIR=str(Path(tmp)/"studio"),CLIPR_STATE_DIR=str(Path(tmp)/"state"))
            beat = Path(tmp)/"studio/worker.heartbeat"
            for _ in range(2):
                child = subprocess.Popen([sys.executable,"-m","studio.worker"],env=env,
                                         stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
                try:
                    deadline = time.monotonic()+15
                    while not beat.exists() and child.poll() is None and time.monotonic()<deadline:
                        time.sleep(.05)
                    self.assertTrue(beat.exists())
                    waiter = subprocess.Popen([sys.executable,"-m","studio.worker"],env=env,
                                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    try:
                        time.sleep(.6)
                        waiter.terminate()
                        waiter.wait(timeout=10)
                        self.assertTrue(beat.exists(),"A waiting worker must not clear the owner's heartbeat")
                    finally:
                        if waiter.poll() is None:
                            waiter.kill()
                            waiter.wait()
                    child.terminate()
                    self.assertEqual(child.wait(timeout=10),0)
                    self.assertFalse(beat.exists())
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.wait()
                    child.stderr.close()
