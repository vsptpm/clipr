"""Generated-fixture acquisition controls; never contacts YouTube."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import sys
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from engine import download
from studio.api import app
from studio.store import database
from studio.worker import claim, execute, work
from tests.studio_support import temporary_studio

VIDEO='OHOpb2fS-cM'


class DownloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture=tempfile.TemporaryDirectory()
        cls.source=Path(cls.fixture.name)/'fixture.mp4'
        subprocess.run(['ffmpeg','-v','error','-nostdin','-f','lavfi','-i','color=c=blue:s=160x90:r=30',
                        '-f','lavfi','-i','sine=frequency=420','-t','3','-c:v','libx264','-c:a','aac',str(cls.source)],check=True)
    @classmethod
    def tearDownClass(cls): cls.fixture.cleanup()

    def factory(self, mutate=None, media=None):
        source=media or self.source
        test=self
        class Fake:
            def __init__(self,options):
                self.options=options
                test.options=options
                test.calls=[]
            def __enter__(self): return self
            def __exit__(self,*_): pass
            def extract_info(self,url,download=False):
                test.calls.append((url,download))
                info=dict(id=VIDEO,duration=3,is_live=False)
                if mutate: info.update(mutate)
                if download:
                    shutil.copyfile(source,Path(self.options['outtmpl']).with_name('source.mp4'))
                    for hook in self.options['progress_hooks']: hook({})
                return info
        return Fake

    def test_download_validates_stages_and_publishes_generated_media(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'copy.mp4'
            result=download.acquire('https://youtu.be/'+VIDEO+'?list=ignored',target,3,rights=True,factory=self.factory())
            self.assertEqual(target.read_bytes(),self.source.read_bytes())
            self.assertEqual(result['videoId'],VIDEO)
            self.assertEqual(result['languageEvidence'],dict(source='youtube-metadata',declared=None,manualSubtitles=[],automaticOriginal=[]))
            self.assertEqual([p.name for p in Path(tmp).iterdir()],['copy.mp4'])
            self.assertEqual(self.calls,[('https://www.youtube.com/watch?v='+VIDEO,False),('https://www.youtube.com/watch?v='+VIDEO,True)])
            self.assertTrue(self.options['noplaylist'])
            self.assertEqual(self.options['remote_components'],set())
            self.assertFalse(self.options['cachedir'])

    def test_most_replayed_is_kept_from_the_same_metadata_with_no_extra_request(self):
        width=0.3
        heat=[dict(start_time=round(i*width,3),end_time=round((i+1)*width,3),value=1.0 if i==5 else 0.2) for i in range(10)]
        with tempfile.TemporaryDirectory() as tmp:
            result=download.acquire('https://youtu.be/'+VIDEO,Path(tmp)/'a.mp4',3,rights=True,factory=self.factory(dict(heatmap=heat)))
            self.assertEqual(len(self.calls),2)                          # the download's own two calls, nothing more
            found=result['replayHeatmap']
            self.assertTrue(found['available'])
            self.assertEqual((found['source'],found['videoId'],len(found['markers'])),('youtube-most-replayed',VIDEO,10))
            self.assertAlmostEqual(found['sourceDurationSeconds'],3.0,delta=0.1)
        with tempfile.TemporaryDirectory() as tmp:
            result=download.acquire('https://youtu.be/'+VIDEO,Path(tmp)/'b.mp4',3,rights=True,factory=self.factory())
            self.assertFalse(result['replayHeatmap']['available'])     # missing is normal; the download still succeeds
            self.assertEqual(len(self.calls),2)

    def test_no_permission_invalid_url_heldout_and_existing_destination_never_construct_client(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'copy.mp4'
            for url,rights in [('https://youtu.be/'+VIDEO,False),('https://example.com/'+VIDEO,True),
                               ('https://youtu.be/'+download.HELD_OUT_VIDEO,True)]:
                with self.subTest(url=url), self.assertRaises(ValueError):
                    download.acquire(url,target,3,rights=rights,factory=lambda _: self.fail('network client reached'))
            with patch.dict(os.environ,{'CLIPR_YOUTUBE_TIMEOUT_SECONDS':'0'}),self.assertRaises(ValueError):
                download.acquire('https://youtu.be/'+VIDEO,target,3,rights=True,factory=lambda _: self.fail('client reached'))
            target.write_bytes(b'keep')
            with self.assertRaises(ValueError):
                download.acquire('https://youtu.be/'+VIDEO,target,3,rights=True,factory=lambda _:self.fail('client reached'))
            self.assertEqual(target.read_bytes(),b'keep')

    def test_metadata_mismatch_live_and_drm_stop_before_media_transfer(self):
        for data in ({'id':'another-id'},{'duration':90},{'is_live':True},{'has_drm':True},{'_type':'playlist'}):
            with self.subTest(data=data), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(ValueError):
                    download.acquire('https://youtu.be/'+VIDEO,Path(tmp)/'out.mp4',3,rights=True,factory=self.factory(data))
                self.assertEqual(len(self.calls),1)
                self.assertEqual(list(Path(tmp).iterdir()),[])

    def test_actual_bytes_and_probe_failure_clean_staging_without_publishing(self):
        for data in ('oversize','corrupt'):
            with self.subTest(data=data), tempfile.TemporaryDirectory() as tmp:
                source=self.source
                if data=='corrupt':
                    source=Path(tmp)/'invalid.bin';source.write_bytes(b'not a movie')
                env={'CLIPR_YOUTUBE_MAX_BYTES':'1'} if data=='oversize' else {}
                with patch.dict(os.environ,env),self.assertRaises(ValueError):
                    download.acquire('https://youtu.be/'+VIDEO,Path(tmp)/'out.mp4',3,rights=True,factory=self.factory(media=source))
                self.assertFalse((Path(tmp)/'out.mp4').exists())
                self.assertFalse(list(Path(tmp).glob('clipr-*')))

    def breaking(self, breaks, sizes=None):
        """A downloader whose connection breaks `breaks` times, leaving half the file as a part, then finishes it."""
        source=self.source;test=self;data=source.read_bytes();half=len(data)//2
        test.resumed=[];test.attempts=0
        class DownloadError(Exception): pass
        class Fake:
            def __init__(self,options): self.options=options;test.options=options
            def __enter__(self): return self
            def __exit__(self,*_): pass
            def extract_info(self,url,download=False):
                info=dict(id=VIDEO,duration=3,is_live=False)
                if sizes: info['requested_formats']=[dict(filesize=size) for size in sizes]
                if not download: return info
                folder=Path(self.options['outtmpl']).parent;part=folder/'source.f1.mp4.part'
                test.attempts+=1
                have=part.stat().st_size if part.is_file() else 0
                test.resumed.append(have)
                if not self.options['continuedl']: have=0
                if test.attempts<=breaks:
                    part.write_bytes(data[:max(have,half)])
                    raise DownloadError('https://signed.example/secret broke')
                part.write_bytes(data[:have]+data[have:])
                part.replace(folder/'source.mp4')
                return info
        return Fake

    def test_broken_connection_continues_in_the_same_run_and_keeps_bytes_for_the_next(self):
        with tempfile.TemporaryDirectory() as tmp:
            staging=Path(tmp)/'staging';waits=[]
            result=download.acquire('https://youtu.be/'+VIDEO,Path(tmp)/'out.mp4',3,rights=True,factory=self.breaking(2),
                                    staging=staging,pause=waits.append)
            self.assertEqual(self.attempts,3)
            self.assertEqual(self.resumed[0],0)
            self.assertGreater(self.resumed[1],0)                 # the second try found the first try's bytes
            self.assertEqual(len(waits),2)
            self.assertTrue(self.options['continuedl'])
            self.assertTrue(self.options['format'].startswith('bv[ext=mp4][vcodec^=avc1][height<=720]+ba[ext=m4a][acodec^=mp4a]/'))   # SRC-008
            self.assertEqual(result['bytes'],self.source.stat().st_size)
            self.assertFalse(staging.exists())                    # nothing is kept after a finished download
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'CLIPR_YOUTUBE_RESUME_ATTEMPTS':'2'}):
            staging=Path(tmp)/'staging'
            with self.assertRaises(download.Interrupted) as raised:
                download.acquire('https://youtu.be/'+VIDEO,Path(tmp)/'out.mp4',3,rights=True,factory=self.breaking(5),
                                 staging=staging,pause=lambda _:None)
            self.assertNotIn('signed.example',str(raised.exception))
            kept=download.staged_record(staging)
            self.assertEqual((kept['video'],kept['height']),(VIDEO,720))
            self.assertGreater(kept['bytes'],0)
            self.assertFalse((Path(tmp)/'out.mp4').exists())
            # A later run at the same resolution continues; another resolution starts clean.
            download.acquire('https://youtu.be/'+VIDEO,Path(tmp)/'out.mp4',3,rights=True,factory=self.breaking(0),staging=staging)
            self.assertEqual(self.resumed,[kept['bytes']])
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'CLIPR_YOUTUBE_RESUME_ATTEMPTS':'1'}):
            staging=Path(tmp)/'staging'
            with self.assertRaises(download.Interrupted):
                download.acquire('https://youtu.be/'+VIDEO,Path(tmp)/'a.mp4',3,rights=True,factory=self.breaking(1),staging=staging,pause=lambda _:None)
            download.acquire('https://youtu.be/'+VIDEO,Path(tmp)/'b.mp4',3,height=1080,rights=True,factory=self.breaking(0),staging=staging)
            self.assertEqual(self.resumed,[0])

    def test_without_staging_nothing_is_kept_and_nothing_is_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(Exception):
                download.acquire('https://youtu.be/'+VIDEO,Path(tmp)/'out.mp4',3,rights=True,factory=self.breaking(1))
            self.assertEqual(self.attempts,1)
            self.assertFalse(self.options['continuedl'])
            self.assertEqual(list(Path(tmp).iterdir()),[])

    def test_a_video_over_the_size_limit_is_refused_before_any_media_with_both_sizes(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'CLIPR_YOUTUBE_MAX_BYTES':str(100*10**6)}):
            with self.assertRaises(ValueError) as raised:
                download.acquire('https://youtu.be/'+VIDEO,Path(tmp)/'out.mp4',3,height=1080,rights=True,
                                 factory=self.breaking(0,sizes=[900*10**6,50*10**6]),staging=Path(tmp)/'staging')
            self.assertEqual(self.attempts,0)
            self.assertIn('950 MB',str(raised.exception));self.assertIn('100 MB',str(raised.exception))
        self.assertEqual(download.byte_limit(),2**31)             # the YouTube default now equals the local-file limit
        self.assertGreater(download.staging_cap(2**31),2*2**31)   # room for video, audio and the merged file

    def test_a_finished_file_that_fails_validation_is_not_kept_for_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            staging=Path(tmp)/'staging';bad=Path(tmp)/'bad.bin';bad.write_bytes(b'not a movie')
            with self.assertRaises(ValueError):
                download.acquire('https://youtu.be/'+VIDEO,Path(tmp)/'out.mp4',3,rights=True,factory=self.factory(media=bad),staging=staging)
            self.assertIsNone(download.staged_record(staging))

    def test_pause_keeps_bytes_resume_passes_the_same_staging_and_start_over_clears_it(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'CLIPR_STUDIO_DIR':tmp,'CLIPR_STATE_DIR':tmp}),TestClient(app) as c:
            key=self.project(c);route=f'/api/projects/{key}/download'
            job=c.post(route,json={'rights':True,'height':1080}).json()['job']
            seen=[]
            def stopped(identifier,command,log,*args,**kwargs):
                staging=Path(command[command.index('--staging')+1]);seen.append(staging)
                staging.mkdir(parents=True,exist_ok=True)
                (staging/'staging.json').write_text(json.dumps(dict(video=VIDEO,height=1080,totalBytes=4_000_000)))
                (staging/'source.f1.mp4.part').write_bytes(b'x'*1_000_000)
                c.post('/api/jobs/'+job+'/cancel')
                return None
            with patch('studio.worker.supervise',side_effect=stopped): execute(claim())
            detail=c.get('/api/projects/'+key).json()
            self.assertEqual(detail['jobs'][0]['state'],'cancelled')
            self.assertIn('paused',detail['jobs'][0]['detail']);self.assertIn('1 MB of 4 MB',detail['jobs'][0]['detail'])
            self.assertEqual(detail['partialDownload'],dict(height=1080,bytes=1_000_000,totalBytes=4_000_000))
            self.assertEqual(detail['jobs'][0]['height'],1080)
            # Resume: the retried job is given the same folder, with the bytes still in it.
            resumed=c.post('/api/jobs/'+job+'/retry').json()['job']
            def broke(identifier,command,log,*args,**kwargs):
                staging=Path(command[command.index('--staging')+1]);seen.append(staging)
                self.assertEqual((staging/'source.f1.mp4.part').stat().st_size,1_000_000)
                Path(command[command.index('--failure')+1]).write_text(json.dumps(dict(message='The connection to YouTube broke 4 times. What was downloaded is kept; resume continues from there.',kept=True)))
                return 1
            with patch('studio.worker.supervise',side_effect=broke): execute(claim())
            self.assertEqual(seen[0],seen[1])
            failed=c.get('/api/projects/'+key).json()['jobs'][0]
            self.assertEqual(failed['state'],'failed');self.assertIn('broke 4 times',failed['detail'])
            # Discard is refused while a download is active, and frees the bytes otherwise.
            self.assertEqual(c.delete(route).json()['freedBytes'],1_000_000)
            self.assertIsNone(c.get('/api/projects/'+key).json()['partialDownload'])
            # Start over clears kept bytes once, on the first attempt only.
            seen[0].mkdir(parents=True,exist_ok=True)
            (seen[0]/'staging.json').write_text(json.dumps(dict(video=VIDEO,height=1080)));(seen[0]/'old.part').write_bytes(b'y'*10)
            again=c.post(route,json={'rights':True,'height':1080,'fresh':True}).json()['job']
            self.assertEqual(c.delete(route).status_code,409)
            def empty(identifier,command,log,*args,**kwargs):
                self.assertFalse((seen[0]/'old.part').exists());return 1
            with patch('studio.worker.supervise',side_effect=empty): execute(claim())
            with database() as db:
                payload=json.loads(db.execute('SELECT payload FROM jobs WHERE id=?',(c.post('/api/jobs/'+again+'/retry').json()['job'],)).fetchone()[0])
            self.assertNotIn('fresh',payload)

    def test_redownload_replaces_the_source_only_when_validated_and_keeps_it_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'CLIPR_STUDIO_DIR':tmp,'CLIPR_STATE_DIR':tmp}),TestClient(app) as c:
            key=self.project(c);route=f'/api/projects/{key}/download'
            c.post(route,json={'rights':True})
            def saved(identifier,command,log,*args,**kwargs):
                shutil.copyfile(self.source,Path(command[command.index('--output')+1]));return 0
            with patch('studio.worker.supervise',side_effect=saved): execute(claim())
            with database() as db: first=db.execute('SELECT source FROM projects WHERE id=?',(key,)).fetchone()[0]
            self.assertTrue((Path(tmp)/'assets'/key/first).is_file())
            self.assertEqual(c.post(route,json={'rights':True,'height':1080}).status_code,409)      # not without asking
            self.assertEqual(c.post(route,json={'rights':False,'height':1080,'replace':True}).status_code,403)
            # A failed redownload leaves the attached source exactly as it was.
            c.post(route,json={'rights':True,'height':1080,'replace':True}).raise_for_status()
            with patch('studio.worker.supervise',return_value=1): execute(claim())
            with database() as db: self.assertEqual(db.execute('SELECT source FROM projects WHERE id=?',(key,)).fetchone()[0],first)
            self.assertTrue((Path(tmp)/'assets'/key/first).is_file())
            # A validated one takes its place; the earlier file and its record go.
            c.post(route,json={'rights':True,'height':1080,'replace':True}).raise_for_status()
            with patch('studio.worker.supervise',side_effect=saved): execute(claim())
            detail=c.get('/api/projects/'+key).json()
            with database() as db:
                second=db.execute('SELECT source FROM projects WHERE id=?',(key,)).fetchone()[0]
                self.assertEqual([row[0] for row in db.execute('SELECT name FROM asset_metadata WHERE project=?',(key,))],[second])
            self.assertNotEqual(second,first)
            self.assertFalse((Path(tmp)/'assets'/key/first).exists());self.assertTrue((Path(tmp)/'assets'/key/second).is_file())
            self.assertIn('replaced',detail['jobs'][0]['detail']);self.assertTrue(detail['jobs'][0]['replaces'])
            # The source the job meant to replace is gone by the time it finishes: the new one is not attached.
            c.post(route,json={'rights':True,'replace':True}).raise_for_status()
            def swapped(identifier,command,log,*args,**kwargs):
                with database() as db: db.execute('UPDATE projects SET source=? WHERE id=?',('user-copy.mp4',key))
                return saved(identifier,command,log)
            with patch('studio.worker.supervise',side_effect=swapped): execute(claim())
            with database() as db: self.assertEqual(db.execute('SELECT source FROM projects WHERE id=?',(key,)).fetchone()[0],'user-copy.mp4')

    def project(self,client):
        response=client.post('/api/projects',json=dict(url='https://youtu.be/'+VIDEO,duration=3,title='Download control'))
        self.assertEqual(response.status_code,201,response.text)
        return response.json()['id']

    def test_api_consent_duplicate_cancel_retry_and_heldout(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'CLIPR_STUDIO_DIR':tmp,'CLIPR_STATE_DIR':tmp}),TestClient(app) as c:
            key=self.project(c);route=f'/api/projects/{key}/download'
            self.assertEqual(c.post(route,json={}).status_code,422)
            self.assertEqual(c.post(route,json={'rights':False}).status_code,403)
            self.assertEqual(c.post(route,json={'rights':'true'}).status_code,422)
            self.assertEqual(c.post(route,json={'rights':True,'height':2160}).status_code,422)
            job=c.post(route,json={'rights':True}).json()['job']
            self.assertEqual(c.post(route,json={'rights':True}).status_code,409)
            self.assertEqual(c.post('/api/jobs/'+job+'/cancel').status_code,200)
            self.assertEqual(c.post('/api/jobs/'+job+'/retry').status_code,202)
            held=c.post('/api/projects',json={'url':'https://youtu.be/'+download.HELD_OUT_VIDEO,'duration':3}).json()['id']
            self.assertEqual(c.post(f'/api/projects/{held}/download',json={'rights':True}).status_code,422)
            local=c.post('/api/projects',json={'duration':3}).json()['id']
            self.assertEqual(c.post(f'/api/projects/{local}/download',json={'rights':True}).status_code,422)

    def test_worker_attaches_only_verified_source_and_never_invokes_analysis(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'CLIPR_STUDIO_DIR':tmp,'CLIPR_STATE_DIR':tmp}),TestClient(app) as c:
            key=self.project(c)
            job=c.post(f'/api/projects/{key}/download',json={'rights':True}).json()['job']
            def saved(identifier,command,log,*args,**kwargs):
                self.assertIn('download',command)
                dest=Path(command[command.index('--output')+1])
                shutil.copyfile(self.source,dest)
                return 0
            with patch('studio.worker.supervise',side_effect=saved),patch('engine.routing.client',side_effect=AssertionError('provider reached')):
                execute(claim())
            detail=c.get('/api/projects/'+key).json()
            self.assertTrue(detail['hasSource'])
            self.assertEqual(detail['jobs'][0]['state'],'completed')
            self.assertEqual(c.post(f'/api/projects/{key}/download',json={'rights':True}).status_code,409)
            self.assertFalse((Path(tmp)/'jobs'/job/'download.mp4').exists())

    def test_concurrent_upload_wins_and_cancelled_download_is_not_attached(self):
        for outcome in ('uploaded','cancelled','failed'):
            with self.subTest(outcome=outcome),tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'CLIPR_STUDIO_DIR':tmp,'CLIPR_STATE_DIR':tmp}),TestClient(app) as c:
                key=self.project(c)
                job=c.post(f'/api/projects/{key}/download',json={'rights':True}).json()['job']
                def finish(identifier,command,*args,**kwargs):
                    dest=Path(command[command.index('--output')+1]);shutil.copyfile(self.source,dest)
                    if outcome=='uploaded':
                        with database() as db: db.execute('UPDATE projects SET source=? WHERE id=?',('user-copy.mp4',key))
                    if outcome=='cancelled': c.post('/api/jobs/'+job+'/cancel')
                    return 1 if outcome=='failed' else 0
                with patch('studio.worker.supervise',side_effect=finish): execute(claim())
                with database() as db:
                    row=db.execute('SELECT source FROM projects WHERE id=?',(key,)).fetchone()
                    self.assertEqual(row['source'],'user-copy.mp4' if outcome=='uploaded' else None)
                    self.assertEqual(db.execute('SELECT state FROM jobs WHERE id=?',(job,)).fetchone()[0],
                                     'cancelled' if outcome=='cancelled' else 'failed')
                self.assertFalse((Path(tmp)/'jobs'/job/'download.mp4').exists())

    def test_running_download_cancels_and_retry_attaches_a_new_transfer(self):
        from studio.worker import supervise
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'CLIPR_STUDIO_DIR':tmp,'CLIPR_STATE_DIR':tmp}),TestClient(app) as c:
            key=self.project(c)
            job=c.post(f'/api/projects/{key}/download',json={'rights':True}).json()['job']
            def substitute(identifier,command,log,*args,**kwargs):
                return supervise(identifier,[sys.executable,'-c','import time; time.sleep(60)'],log,*args,**kwargs)
            timer=threading.Timer(.5,lambda:c.post('/api/jobs/'+job+'/cancel'))
            timer.start()
            try:
                with patch('studio.worker.supervise',side_effect=substitute): execute(claim())
            finally:
                timer.join()
            self.assertFalse(c.get('/api/projects/'+key).json()['hasSource'])
            self.assertEqual(c.get('/api/projects/'+key).json()['jobs'][0]['state'],'cancelled')
            c.post('/api/jobs/'+job+'/retry').raise_for_status()
            def transfer(identifier,command,log,*args,**kwargs):
                destination=command[command.index('--output')+1]
                fake=[sys.executable,'-c','import shutil,sys;shutil.copyfile(sys.argv[1],sys.argv[2])',str(self.source),destination]
                return supervise(identifier,fake,log,*args,**kwargs)
            with patch('studio.worker.supervise',side_effect=transfer): execute(claim())
            detail=c.get('/api/projects/'+key).json()
            self.assertTrue(detail['hasSource'])
            self.assertEqual(detail['jobs'][0]['state'],'completed')

    def test_interrupted_worker_removes_unattached_validated_media_on_recovery(self):
        with temporary_studio() as tmp,patch.dict(os.environ,{'CLIPR_STUDIO_DIR':tmp,'CLIPR_STATE_DIR':tmp}),TestClient(app) as c:
            key=self.project(c)
            job=c.post(f'/api/projects/{key}/download',json={'rights':True}).json()['job']
            claim()
            folder=Path(tmp)/'jobs'/job;folder.mkdir(parents=True)
            shutil.copyfile(self.source,folder/'download.mp4')
            (folder/'download.json').write_text('{}')
            with patch('studio.worker.subprocess.Popen',side_effect=AssertionError('No transfer should be restarted')):
                work(once=True)
            self.assertFalse((folder/'download.mp4').exists())
            self.assertFalse((folder/'download.json').exists())
            self.assertEqual(c.get('/api/projects/'+key).json()['jobs'][0]['state'],'failed')
