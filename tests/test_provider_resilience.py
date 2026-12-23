"""Provider failures are simulated; every database and media file is isolated."""
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine import highlights
from engine.provider_health import snapshot
from engine.routing import ProviderPaused, Router
from studio.api import app
from studio.worker import close_reader, explain
from fastapi.testclient import TestClient


class ResilienceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(close_reader)          # runs before the folder is removed: Windows cannot delete an open database
        self.path = Path(self.tmp.name)
        env = patch.dict(os.environ,dict(CLIPR_STATE_DIR=str(self.path/'ai'),
            CLIPR_STUDIO_DIR=str(self.path/'studio'),GEMINI_API_KEY='',CLIPR_STUDIO_HIGHLIGHT_ANSWERS=''))
        env.start();self.addCleanup(env.stop)

    def router(self, verified=True):
        os.environ.update(GEMINI_API_KEY="fixture",CLIPR_GEMINI_FREE_PROJECT="1")
        r = Router();self.addCleanup(r.db.close)
        r.catalogue([SimpleNamespace(name='models/test',display_name='Gemini 3.1 Flash Lite',supported_actions=[])])
        if verified:r.record('models/test','json',True,{})
        return r

    def test_readiness_distinguishes_catalogue_capability_and_outage_without_writes(self):
        state = snapshot()
        self.assertEqual(state['state'],'configuration-error')
        self.assertIn('discovery catalogue',state['detail'])
        self.assertFalse((self.path/'ai').exists())
        r = self.router(verified=False)
        self.assertEqual(snapshot()['state'],'configured')
        self.assertTrue(snapshot('transcript')['ready'])  # Native caption route is distinct from highlight probes.
        self.assertIn('capability check',snapshot('highlights')['detail'])
        policy=json.loads(Path('engine/router.json').read_text())
        policy['youtube_routes']={'low':[]}
        config=self.path/'router.json';config.write_text(json.dumps(policy))
        with patch.dict(os.environ,{'CLIPR_ROUTER_CONFIG':str(config)}):
            self.assertEqual(snapshot()['state'],'configuration-error')
        r.provider_failed('models/test',{'code':503})
        self.assertEqual(snapshot()['state'],'cooldown')
        self.assertEqual(r.db.execute('SELECT count(*) FROM calls').fetchone()[0],0)
        self.assertIn('unavailable',explain({'code':503}))
        self.assertIn('configuration',explain({'category':'configuration'}))
        self.assertNotIn('Retry in a minute',explain({'code':503}))
        self.assertIn('configured model',explain({'code':404}))

    def test_durable_backoff_blocks_reservation_and_success_resets_streak(self):
        r = self.router()
        now = time.time()
        with patch('engine.routing.time.time',return_value=now):
            first = r.provider_failed('models/test',{'code':503})
            self.assertEqual(first,now+60)
        with self.assertRaises(ProviderPaused):r.reserve('models/test',512,100)
        reopened = Router();self.addCleanup(reopened.db.close)
        with self.assertRaises(ProviderPaused):reopened.reserve('models/test',512,100)
        with patch('engine.routing.time.time',return_value=now+61):
            second = reopened.provider_failed('models/test',{'code':503})
        self.assertEqual(second,now+181)
        with self.assertRaises(ProviderPaused):r.reserve('models/test',512,100)
        self.assertEqual(r.db.execute('SELECT count(*) FROM calls').fetchone()[0],0)
        self.assertEqual(r.db.execute('SELECT count(*) FROM youtube_usage').fetchone()[0],0)
        r.provider_succeeded('models/test')
        self.assertIsNone(r.db.execute('SELECT * FROM provider_failures').fetchone())
        with patch('engine.routing.time.time',return_value=now+200):
            self.assertEqual(r.provider_failed('models/test',{'code':503}),now+260)

    def test_model_not_found_blocks_further_reservations_until_deliberate_metadata_refresh(self):
        from engine.provider_health import ConfigurationError
        r = self.router()
        r.provider_failed('models/test',{'code':404})
        with self.assertRaisesRegex(ConfigurationError,'HTTP 404'):r.reserve('models/test',512,100)
        self.assertEqual(snapshot()['state'],'configuration-error')
        self.assertIn('404',snapshot()['detail'])
        self.assertEqual(r.db.execute('SELECT count(*) FROM calls').fetchone()[0],0)
        r.catalogue([SimpleNamespace(name='models/test',display_name='Gemini 3.1 Flash Lite',supported_actions=[])])
        self.assertEqual(snapshot()['state'],'configured')

    def test_native_worker_reports_outage_without_scheduling_another_attempt(self):
        from studio.worker import work
        self.router()
        with TestClient(app) as client:
            project=client.post('/api/projects',json=dict(url='https://youtu.be/OHOpb2fS-cM',duration=60)).json()
            route='/api/projects/'+project['id']
            client.post(route+'/analysis',json={'consent':True}).raise_for_status()
            def process(command,**kwargs):
                Path(command[command.index('--output')+1]).write_text(json.dumps(dict(
                    status='failed',requests=1,attempts=[dict(failure={'code':503})],
                    retryAt=time.time()+60,automaticRetry=False)))
                return SimpleNamespace(poll=lambda:1,returncode=1)
            with patch('studio.worker.subprocess.Popen',side_effect=process):work(once=True)
            detail=client.get(route).json()
            self.assertEqual(len(detail['jobs']),1)
            job=detail['jobs'][0]
            self.assertEqual(job['state'],'failed')
            self.assertIsNone(job['retryAt'])
            self.assertIn('No automatic retry',job['detail'])

    def test_transcript_provider_outage_stops_other_windows_and_keeps_local_transcript(self):
        r = self.router()
        document = dict(version='transcript-v1',source=dict(durationSeconds=2000),origin=dict(kind='fixture'),
                        segments=[dict(start=i*10,end=i*10+9,text=f'Sentence {i} ends here.') for i in range(200)])
        path = self.path/'transcript.json';path.write_text(json.dumps(document))
        class Unavailable(Exception):code=503
        with patch('engine.routing.client') as client:
            api = client.return_value.__enter__.return_value
            api.models.generate_content.side_effect=Unavailable()
            result = highlights.build(document,highlights.provider(),model_id='fixture',max_requests=8)
        self.assertGreater(len(result['windows']),1)
        self.assertEqual(api.models.generate_content.call_count,1)
        self.assertEqual(result['requests']['made'],1)
        self.assertFalse(result['automaticRetry'])
        self.assertEqual(result['providerFailure']['code'],503)
        self.assertGreater(result['requests']['waiting'],0)
        self.assertEqual(json.loads(path.read_text()),document)
        self.assertEqual(r.db.execute('SELECT count(*) FROM calls').fetchone()[0],1)

    def test_cooldown_refuses_new_and_retried_provider_jobs_but_allows_local_work(self):
        from studio.store import database,enqueue,transition
        r = self.router()
        with TestClient(app) as client:
            project = client.post('/api/projects',json=dict(url='https://youtu.be/OHOpb2fS-cM',duration=60)).json()
            route = '/api/projects/'+project['id']
            with database() as db:
                job = enqueue(db,project['id'],'analysis',dict(config={'mode':'auto'}))
                transition(db,job,'failed','failed','Fixture provider outage')
            r.provider_failed('models/test',{'code':503})
            for endpoint in (route+'/analysis','/api/jobs/'+job+'/retry'):
                response=client.post(endpoint,json={'consent':True})
                self.assertEqual(response.status_code,503,response.text)
                self.assertIn('cooldown',response.json()['detail'])
            client.post(route+'/assets',data=dict(kind='subtitles',rights='true'),
                        files={'file':('x.srt','1\n00:00:01,000 --> 00:00:04,000\nOffline sentence.\n')}).raise_for_status()
            local=client.post(route+'/transcript-highlights',json=dict(consent=True,localOnly=True))
            self.assertEqual(local.status_code,202,local.text)
            self.assertEqual(client.post(route+'/manual-clips',json=dict(title='Chosen locally',startSeconds=1,endSeconds=5)).status_code,201)
            clip = client.get(route).json()['clips'][0]
            self.assertEqual(clip['candidate']['generationOrigin'],'manual')
            self.assertNotIn('editorialScore',clip['candidate'])
            self.assertEqual(client.patch('/api/clips/'+clip['id'],json=dict(revision=clip['revision'],timeline=clip['timeline'],decision='approved')).status_code,200)
            self.assertEqual(client.post(route+'/manual-clips',json=dict(title='Bad',startSeconds=50,endSeconds=80)).status_code,422)
            self.assertEqual(client.post(route+'/manual-clips',json=dict(title='Bad',startSeconds=5,endSeconds=1)).status_code,422)
            self.assertEqual(len(client.get(route).json()['jobs']),2)
            self.assertEqual(r.db.execute('SELECT count(*) FROM calls').fetchone()[0],0)

    def test_status_distinguishes_native_setup_from_saved_transcript_fixtures(self):
        with patch.dict(os.environ,{'CLIPR_STUDIO_HIGHLIGHT_ANSWERS':'fixture.json'}),TestClient(app) as client:
            status=client.get('/api/status').json()['gemini']
        self.assertFalse(status['ready'])
        self.assertTrue(status['transcriptReady'])
        self.assertEqual(status['state'],'configuration-error')
        self.assertFalse((self.path/'ai').exists())

    def test_missing_discovery_writes_a_configuration_report_without_generation(self):
        from argparse import ArgumentParser
        from contextlib import redirect_stdout
        from io import StringIO
        from engine.youtube import arguments,execute
        parser=ArgumentParser();arguments(parser)
        target=self.path/'report.json'
        args=parser.parse_args(['https://youtu.be/OHOpb2fS-cM','--duration','60','--mode','low',
                               '--confirm-analysis','--output',str(target)])
        with patch('engine.youtube.client') as client,redirect_stdout(StringIO()):
            self.assertEqual(execute(args),1)
        report=json.loads(target.read_text())
        self.assertEqual(report['failure']['category'],'configuration')
        self.assertEqual(report['requests'],0)
        self.assertEqual(report['attempts'],[])
        client.assert_not_called()

    def test_missing_credentials_consume_no_generation_or_video_reservation(self):
        from argparse import ArgumentParser
        from contextlib import redirect_stdout
        from io import StringIO
        from engine.youtube import arguments,execute
        r=self.router()
        parser=ArgumentParser();arguments(parser)
        target=self.path/'missing-key.json'
        args=parser.parse_args(['https://youtu.be/OHOpb2fS-cM','--duration','60','--mode','low',
                               '--confirm-analysis','--output',str(target)])
        with patch.dict(os.environ,{'GEMINI_API_KEY':''}),redirect_stdout(StringIO()):
            self.assertEqual(execute(args),1)
        report=json.loads(target.read_text())
        self.assertEqual(report['failure']['category'],'configuration')
        self.assertIn('GEMINI_API_KEY',report['reason'])
        self.assertEqual(r.db.execute('SELECT count(*) FROM calls').fetchone()[0],0)
        self.assertEqual(r.db.execute('SELECT count(*) FROM youtube_usage').fetchone()[0],0)
        with patch.dict(os.environ,{'GEMINI_API_KEY':''}),TestClient(app) as api:
            project=api.post('/api/projects',json=dict(url='https://youtu.be/OHOpb2fS-cM',duration=60)).json()
            route='/api/projects/'+project['id']
            response=api.post(route+'/analysis',json={'consent':True})
            self.assertEqual(response.status_code,409)
            self.assertIn('GEMINI_API_KEY',response.json()['detail'])
            self.assertEqual(api.get(route).json()['jobs'],[])
        with patch.dict(os.environ,{'CLIPR_GEMINI_FREE_PROJECT':''}),redirect_stdout(StringIO()):
            self.assertEqual(execute(args),1)
        self.assertEqual(r.db.execute('SELECT count(*) FROM calls').fetchone()[0],0)

    def test_missing_discovery_does_not_queue_analysis(self):
        with TestClient(app) as client:
            project = client.post('/api/projects',json=dict(url='https://youtu.be/OHOpb2fS-cM',duration=60)).json()
            route='/api/projects/'+project['id']
            response=client.post(route+'/analysis',json={'consent':True})
            self.assertEqual(response.status_code,409,response.text)
            self.assertIn('configuration',response.json()['detail'])
            self.assertEqual(client.get(route).json()['jobs'],[])
            self.assertFalse((self.path/'ai').exists())
