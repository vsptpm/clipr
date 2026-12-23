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

    @unittest.skipUnless(sys.platform=="win32","Windows process contract: a dead parent's children keep its number, "
                         "so the worker records each stage process it starts (INF-024)")
    def test_restart_ends_a_recorded_stage_process_left_by_a_killed_worker_on_windows_and_only_that_one(self):
        # INF-024: the Windows equivalent of the test above. A stand-in worker starts a long-sleeping process, records
        # it exactly as the worker does (`record_stage`) and is then killed outright.
        import json
        from studio.store import root
        from studio.worker import STAGE_RECORD
        code_root = Path(__file__).resolve().parents[1]
        sleeper = [sys.executable,"-c","import time; time.sleep(120)"]
        stand_in = ("import subprocess,sys,time\n"
                    "from studio.worker import record_stage\n"
                    "child = subprocess.Popen([sys.executable,'-c','import time; time.sleep(120)'])\n"
                    "print(child.pid if record_stage(sys.argv[1],child) else 0,flush=True)\n"
                    "time.sleep(120)\n")
        started, watched = [], []
        with temporary_studio() as tmp, patch.dict(os.environ,{"CLIPR_STUDIO_DIR":str(Path(tmp)/"studio"),
                "CLIPR_STATE_DIR":str(Path(tmp)/"state")}), TestClient(app) as client:
            project = client.post("/api/projects",json={"duration":60,"title":"Orphan","local":True}).json()["id"]
            with database() as db:
                job = enqueue(db,project,"render",{})
            claim()
            folder = root()/"jobs"/job
            folder.mkdir(parents=True,exist_ok=True)
            def worker_with_stage():
                parent = subprocess.Popen([sys.executable,"-c",stand_in,job],stdout=subprocess.PIPE,text=True,
                                          cwd=code_root,env=dict(os.environ))
                started.append(parent)
                pid = int(parent.stdout.readline() or 0)
                self.assertTrue(pid,"the stand-in worker recorded its stage process")
                stage = psutil.Process(pid)
                watched.append(stage)
                note = json.loads((folder/STAGE_RECORD.replace("*",str(pid))).read_text(encoding="utf-8"))
                return parent, stage, note
            try:
                killed, orphan, note = worker_with_stage()
                living, kept, kept_note = worker_with_stage()
                bystander = subprocess.Popen(sleeper)   # started by nobody's worker, recorded nowhere
                started.append(bystander)
                reused = subprocess.Popen(sleeper)      # its number is in a note, but for a process created earlier
                started.append(reused)
                (folder/STAGE_RECORD.replace("*",str(reused.pid))).write_text(json.dumps({
                    "pid":reused.pid,"created":psutil.Process(reused.pid).create_time()-5,
                    "worker":note["worker"],"workerCreated":note["workerCreated"]}),encoding="utf-8")
                time.sleep(1)                           # the venv launcher starts the real interpreter as a child
                watched.extend(orphan.children(recursive=True))
                family = [orphan,*orphan.children(recursive=True)]
                killed.kill()
                killed.wait()
                for _ in range(100):
                    if not psutil.pid_exists(note["worker"]):
                        break
                    time.sleep(0.1)
                self.assertFalse(psutil.pid_exists(note["worker"]),"the stand-in worker is gone")
                self.assertTrue(orphan.is_running(),"its stage process outlived it: the defect being covered")
                self.assertNotEqual(orphan.ppid(),1)
                with patch("studio.worker.queued",return_value=False):
                    work(once=True)
                psutil.wait_procs(family,timeout=5)
                self.assertFalse(any(process.is_running() for process in family),
                                 "the killed worker's stage process and its children were ended")
                self.assertTrue(kept.is_running(),"a stage process whose worker is alive is left alone")
                self.assertIsNone(living.poll())
                self.assertIsNone(bystander.poll(),"a process no worker recorded is left alone")
                self.assertIsNone(reused.poll(),"a process with a recorded number but another creation time is left alone")
                self.assertEqual([path.name for path in folder.glob(STAGE_RECORD)],
                                 [STAGE_RECORD.replace("*",str(kept.pid))],"only the live worker's note remains")
                self.assertEqual(end_orphans(job),0)
                self.assertTrue(kept.is_running())
                with database() as db:
                    self.assertEqual(db.execute("SELECT state FROM jobs WHERE id=?",(job,)).fetchone()[0],"failed")
            finally:
                for process in watched:
                    try:
                        watched.extend(process.children(recursive=True))
                    except psutil.Error:
                        pass
                for process in started:
                    if process.poll() is None:
                        process.kill()
                    process.wait()
                    if process.stdout:
                        process.stdout.close()
                for process in watched:
                    try:
                        process.kill()
                    except psutil.Error:
                        pass
                psutil.wait_procs(watched,timeout=5)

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

