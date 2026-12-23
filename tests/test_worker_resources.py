"""Worker ceilings must stop local jobs before they can exhaust a small host."""
import os
import psutil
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
from studio.worker import claim, end_orphans, supervise, work
from studio.__main__ import port_free
from tests.studio_support import temporary_studio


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
            with self.subTest(setting=setting), temporary_studio() as tmp, patch.dict(os.environ, {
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

    @unittest.skipIf(sys.platform=="win32","POSIX process contract: the orphan is made with /bin/sh and recognised by "
                     "re-parenting to PID 1; on Windows the launcher's Job Object ends stage processes with the worker")
    def test_restart_ends_a_stage_process_left_by_a_killed_worker_and_only_that_one(self):
        # INF-014: a worker killed outright leaves its stage command running; the next worker ends it.
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"CLIPR_STUDIO_DIR":str(Path(tmp)/"studio"),
                "CLIPR_STATE_DIR":str(Path(tmp)/"state")}), TestClient(app) as client:
            project = client.post("/api/projects",json={"duration":60,"title":"Orphan","local":True}).json()["id"]
            with database() as db:
                job = enqueue(db,project,"render",{})
            other = "0"*32   # a job folder this restart is not recovering
            claim()
            from studio.store import root
            folder = root()/"jobs"/job   # stage commands name the resolved root (macOS: /private/var/…)
            folder.mkdir(parents=True)
            # A stage command is `python -m engine …`; a stub package named engine that only sleeps stands in for it.
            stub = Path(tmp)/"stub"/"engine"
            stub.mkdir(parents=True)
            (stub/"__main__.py").write_text("import time; time.sleep(60)\n")
            stage = [sys.executable,"-m","engine"]
            env = dict(os.environ, PYTHONPATH=str(stub.parent))
            pidfile = Path(tmp)/"orphan.pid"
            # Started through a shell that exits at once, so the stage command is re-parented to PID 1 exactly as
            # when the worker that started it is killed.
            subprocess.run(["/bin/sh","-c",'"$@" >/dev/null 2>&1 & echo $! > "$0"',str(pidfile),*stage,
                            str(folder/"clip-01.mp4")],env=env,check=True)
            orphan = psutil.Process(int(pidfile.read_text()))
            bystander = subprocess.Popen([*stage,str(root()/"jobs"/other/"clip-01.mp4")],env=env)
            # Not orphaned (a live child of this test) and not a stage command: both mention the folder, both survive.
            child = subprocess.Popen([*stage,str(folder/"clip-01.mp4")],env=env)
            viewer = subprocess.Popen(["/bin/sh","-c",f"sleep 60 # {folder}"],stdout=subprocess.DEVNULL)
            try:
                for _ in range(50):
                    if orphan.ppid()==1:
                        break
                    time.sleep(0.1)
                self.assertEqual(orphan.ppid(),1)
                with patch("studio.worker.queued",return_value=False):
                    work(once=True)
                orphan.wait(timeout=5)
                self.assertFalse(orphan.is_running(),"the killed worker's stage process was ended")
                self.assertIsNone(bystander.poll(),"a process for a job not being recovered is left alone")
                self.assertIsNone(child.poll(),"a stage command whose parent is alive is left alone")
                self.assertIsNone(viewer.poll(),"a process that only mentions the folder is left alone")
                self.assertEqual(end_orphans(job),0)
                with database() as db:
                    self.assertEqual(db.execute("SELECT state FROM jobs WHERE id=?",(job,)).fetchone()[0],"failed")
            finally:
                if orphan.is_running():
                    orphan.kill()
                for process in (bystander,child,viewer):
                    if process.poll() is None:
                        process.kill()
                        process.wait()

    def test_render_first_is_opt_in_and_only_changes_which_queued_job_is_claimed(self):
        # INF-013/INF-015: by default jobs are claimed in creation order; with the flag a queued render goes first.
        for flag, expected in (("", "transcript-highlights"), ("1", "render")):
            with self.subTest(flag=flag), tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
                    "CLIPR_STUDIO_DIR":str(Path(tmp)/"studio"), "CLIPR_STATE_DIR":str(Path(tmp)/"state"),
                    "CLIPR_STUDIO_RENDER_FIRST":flag}), TestClient(app) as client:
                project = client.post("/api/projects",json={"duration":60,"title":"Order","local":True}).json()["id"]
                with database() as db:
                    first = enqueue(db,project,"transcript-highlights",{})
                    db.execute("UPDATE jobs SET created=created-10 WHERE id=?",(first,))
                    enqueue(db,project,"render",{})
                self.assertEqual(claim()["kind"],expected)
                self.assertIsNotNone(claim(),"the other job is still claimed next")
                self.assertIsNone(claim())

