import json, os, unittest, io
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError
from zoneinfo import ZoneInfo
from scripts.prepare import Blocked, HEADERS
from scripts.production import approval_from, publication_values, close_ledger, previous_verified, read_current, write_edition, gate, candidate, served_equals, ROOT
from scripts.drive_check import get_token

SHA='a'*40
DAY='2020-01-01'
APPROVAL={'opening_approved':True,'lgh10_closed':True,'rights_checked':True,'host_name':'Hébergeur fictif','host_address':'Adresse fictive','reply_channel':'Canal fictif'}
NOW=datetime(2026,12,11,21,30,tzinfo=ZoneInfo('Europe/Paris'))
E={'date':DAY,'title':'Fictif','movements':[['mot '*140] for _ in range(3)]}

def raw():
    h=['']*26
    for k,v in HEADERS.items():h[k]=v
    r=['']*26;r[0]=DAY;r[1]='Fictif';r[2]='Validé';r[21]='https://docs.google.com/document/d/fixture/edit';r[24]='Validé'
    return [h,r]

class ProductionTest(unittest.TestCase):
    def test_gate_private(self):
        self.assertRaises(Blocked,approval_from,json.dumps(APPROVAL),'true','false')
    def test_gate_disabled(self):
        self.assertRaises(Blocked,approval_from,json.dumps(APPROVAL),'false','true')
    def test_gate_lgh10_informative(self):
        a={**APPROVAL,'lgh10_closed':False}
        self.assertEqual(approval_from(json.dumps(a),'true','true'),a)
    def test_gate_opening_or_rights(self):
        for k in ('opening_approved','rights_checked'):
            self.assertRaises(Blocked,approval_from,json.dumps({**APPROVAL,k:False}),'true','true')
    def test_gate_lgh10_type(self):
        self.assertRaises(Blocked,approval_from,json.dumps({**APPROVAL,'lgh10_closed':'false'}),'true','true')
    def test_gate_valid(self):
        self.assertEqual(approval_from(json.dumps(APPROVAL),'true','true'),APPROVAL)
    def test_gate_wrong_context(self):
        with patch.dict(os.environ,{},clear=True):self.assertRaises(Blocked,gate)
    def test_close_only_four_cells(self):
        b=publication_values(raw(),DAY,SHA,NOW)
        self.assertEqual([x['range'] for x in b['data']],['Discours!C2','Discours!W2','Discours!X2','Discours!Z2'])
        self.assertEqual(b['data'][1]['values'],[['2026-12-11T21:30:00+01:00']])
    def test_close_denied(self):
        r=raw();r[1][24]='Bloqué';self.assertRaises(Blocked,publication_values,r,DAY,SHA,NOW)
    def test_close_race(self):
        r=raw();s=raw();s[1][1]='Modifié'
        self.assertRaises(Blocked,close_ledger,DAY,SHA,r,lambda:s,lambda body:self.fail('write'),NOW)
    def test_close_and_idempotent(self):
        r=raw();s=raw();writes=[]
        def write(body):
            writes.append(body)
            for i,cell in zip((2,22,23,25),body['data']):s[1][i]=cell['values'][0][0]
        self.assertTrue(close_ledger(DAY,SHA,r,lambda:s,write,NOW));self.assertEqual(len(writes),1)
        self.assertFalse(close_ledger(DAY,SHA,s,lambda:s,write,NOW));self.assertEqual(len(writes),1)
        self.assertRaises(Blocked,publication_values,s,DAY,'b'*40,NOW)
    def test_close_unconfirmed(self):
        r=raw();self.assertRaises(Blocked,close_ledger,DAY,SHA,r,lambda:r,lambda body:None,NOW)
    def test_initial_public_absent(self):
        def missing(p):raise HTTPError('https://celebreagent.github.io/'+p,404,'',{},None)
        previous_verified({},set(),{},APPROVAL,missing)
        self.assertRaises(Blocked,previous_verified,{},set(),{},APPROVAL,lambda p:b'Unexpected')
    def test_staged_content_unchanged(self):
        with TemporaryDirectory(dir=ROOT) as td:
            p=Path(td);self.assertTrue(write_edition(p,E));self.assertFalse(write_edition(p,E));self.assertRaises(Blocked,write_edition,p,{**E,'title':'Modifié'})
    @patch('scripts.build.load_teachings',return_value={DAY:'Une leçon fictive pour tester la publication.'})
    @patch('scripts.release_check.load_teachings',return_value={DAY:'Une leçon fictive pour tester la publication.'})
    def test_previous_and_public_version(self,*mocks):
        with TemporaryDirectory(dir=ROOT) as td:
            p=Path(td);src=p/'input';src.mkdir();write_edition(src,E);out=p/'output';days=candidate(out,src,SHA,APPROVAL)
            fetch=lambda name:(out/name).read_bytes()
            self.assertTrue(served_equals(out,SHA,days,fetch));self.assertFalse(served_equals(out,SHA,days,lambda name:b'other'))
            r=raw()[1];r[2]='Publié';r[25]=SHA
            previous_verified({DAY:E},{DAY},{DAY:r},APPROVAL,fetch)
    @patch('scripts.build.load_teachings',return_value={DAY:'Une leçon fictive pour tester la publication.'})
    @patch('scripts.release_check.load_teachings',return_value={DAY:'Une leçon fictive pour tester la publication.'})
    def test_previous_allows_presentation_only(self,*mocks):
        with TemporaryDirectory(dir=ROOT) as td:
            p=Path(td);src=p/'input';src.mkdir();write_edition(src,E);out=p/'output';candidate(out,src,SHA,APPROVAL)
            r=raw()[1];r[2]='Publié';r[25]=SHA
            def fetch(name):
                b=(out/name).read_bytes()
                return b.replace(b'Zone Informations',b'Informations') if name.endswith('.html') else b
            previous_verified({DAY:E},{DAY},{DAY:r},APPROVAL,fetch)
            self.assertRaises(Blocked,previous_verified,{DAY:E},{DAY},{DAY:r},APPROVAL,lambda name:fetch(name).replace(b'mot ',b'modification ') if name=='index.html' else fetch(name))
    def test_refresh_never_writes_ledger(self):
        from scripts.production import run
        r=raw();r[1][2]='Publié';r[1][25]='b'*40;report={'founder_status':True,'legal':'Validé','eligible':False}
        with TemporaryDirectory(dir=ROOT) as td:
            root=Path(td);source=root/'editions';source.mkdir();write_edition(source,E)
            with patch('scripts.production.ROOT',root),patch('scripts.production.gate',return_value=APPROVAL),patch('scripts.production.head',return_value=SHA),patch('scripts.production.remote_head'),patch('scripts.production.snapshot',return_value=({DAY:r[1]},r,{DAY:(E,report)})),patch('scripts.production.get_token',return_value='read-token') as token,patch('scripts.production.candidate',return_value=[DAY]),patch('scripts.production.require_thumb'),patch('scripts.production.served_equals',return_value=True),patch.dict(os.environ,{'GITHUB_SHA':SHA,'LGH_EXPECTED_SHA':SHA},clear=True):
                with redirect_stdout(io.StringIO()):run('close',DAY)
                token.assert_called_once_with(production=True)
        self.assertEqual(r[1][25],'b'*40)
    def test_read_only_no_write(self):
        self.assertRaises(Blocked,get_token,False,True)
    def test_production_token_scope_and_gate(self):
        from scripts.production import WORKFLOW
        env={'GITHUB_ACTIONS':'true','GITHUB_REPOSITORY_ID':'1493072900','GITHUB_REPOSITORY_OWNER_ID':'367923940','GITHUB_REF':'refs/heads/main','GITHUB_EVENT_NAME':'workflow_dispatch','GITHUB_WORKFLOW_REF':WORKFLOW,'LGH_PUBLICATION_ENABLED':'true','LGH_REPO_PUBLIC':'true','LGH_PROD_PROVIDER':'projects/123456/locations/global/workloadIdentityPools/lgh-publication-pool/providers/github','LGH_PROD_SERVICE_EMAIL':'lgh-publication@lgh-fictive.iam.gserviceaccount.com','ACTIONS_ID_TOKEN_REQUEST_URL':'https://pipelines.actions.githubusercontent.com/example?api-version=2.0','ACTIONS_ID_TOKEN_REQUEST_TOKEN':'fake-runner-token'}
        for write in (False,True):
            with patch.dict(os.environ,env,clear=True),patch('scripts.drive_check.request',side_effect=[b'{"value":"fake-jwt"}',b'{"access_token":"fake-federated"}',b'{"accessToken":"fake-google"}']) as r:
                self.assertEqual(get_token(production=True,write=write),'fake-google')
                scopes=json.loads(r.call_args_list[2].kwargs['data'])['scope']
                self.assertEqual(scopes,['https://www.googleapis.com/auth/spreadsheets'] if write else ['https://www.googleapis.com/auth/drive.readonly','https://www.googleapis.com/auth/spreadsheets.readonly'])
        with patch.dict(os.environ,{**env,'LGH_REPO_PUBLIC':'false'},clear=True),patch('scripts.drive_check.request') as r:
            self.assertRaises(Blocked,get_token,True,True);r.assert_not_called()
    def test_close_never_mints_writer_before_http_proof(self):
        from scripts.production import run
        r=raw();report={'founder_status':True,'legal':'Validé','eligible':True}
        with TemporaryDirectory(dir=ROOT) as td:
            root=Path(td);source=root/'editions';source.mkdir();write_edition(source,E)
            with patch('scripts.production.ROOT',root),patch('scripts.production.gate',return_value=APPROVAL),patch('scripts.production.head',return_value=SHA),patch('scripts.production.remote_head'),patch('scripts.production.snapshot',return_value=({DAY:r[1]},r,{DAY:(E,report)})),patch('scripts.production.get_token',return_value='read-token') as token,patch('scripts.production.candidate',return_value=[DAY]),patch('scripts.production.require_thumb'),patch('scripts.production.served_equals',return_value=False),patch('scripts.production.time.sleep'),patch.dict(os.environ,{'GITHUB_SHA':SHA,'LGH_EXPECTED_SHA':SHA},clear=True):
                self.assertRaises(Blocked,run,'close',DAY)
                token.assert_called_once_with(production=True)
    def test_close_mints_writer_only_after_success_and_recheck(self):
        from scripts.production import run
        r=raw();report={'founder_status':True,'legal':'Validé','eligible':True};events=[];s=raw()
        def token(production=False,write=False):events.append('writer' if write else 'reader');return 'write-token' if write else 'read-token'
        def proof(*args):events.append('http-proof');return True
        def snap(*args):events.append('snapshot');return {DAY:r[1]},r,{DAY:(E,report)}
        def request(*args,**kwargs):
            events.append('write');b=json.loads(kwargs['data'])
            for i,cell in zip((2,22,23,25),b['data']):s[1][i]=cell['values'][0][0]
            return b'{}'
        with TemporaryDirectory(dir=ROOT) as td:
            root=Path(td);source=root/'editions';source.mkdir();write_edition(source,E)
            with patch('scripts.production.ROOT',root),patch('scripts.production.gate',return_value=APPROVAL),patch('scripts.production.head',return_value=SHA),patch('scripts.production.remote_head'),patch('scripts.production.snapshot',side_effect=snap),patch('scripts.production.get_token',side_effect=token),patch('scripts.production.candidate',return_value=[DAY]),patch('scripts.production.require_thumb'),patch('scripts.production.served_equals',side_effect=proof),patch('scripts.production.read_values',side_effect=lambda t:('sheet',s)),patch('scripts.production.request',side_effect=request),patch('scripts.production.resource_id',return_value='fixture'),patch.dict(os.environ,{'GITHUB_SHA':SHA,'LGH_EXPECTED_SHA':SHA},clear=True):
                with redirect_stdout(io.StringIO()):run('close',DAY)
        self.assertEqual(events,['reader','snapshot','http-proof','snapshot','writer','write'])
        self.assertEqual(s[1][2],'Publié');self.assertEqual(s[1][25],SHA)
    def test_new_publication_requires_thumb_before_writing(self):
        from scripts.production import run
        r=raw();report={'founder_status':True,'legal':'Validé','eligible':True}
        with TemporaryDirectory(dir=ROOT) as td:
            root=Path(td);source=root/'editions';source.mkdir()
            with patch('scripts.production.ROOT',root),patch('scripts.production.gate',return_value=APPROVAL),patch('scripts.production.head',return_value=SHA),patch('scripts.production.remote_head'),patch('scripts.production.snapshot',return_value=({DAY:r[1]},r,{DAY:(E,report)})),patch('scripts.production.get_token',return_value='read-token'),patch('scripts.production.previous_verified') as previous,patch.dict(os.environ,{'GITHUB_SHA':SHA,'LGH_EXPECTED_SHA':SHA},clear=True):
                self.assertRaises(Blocked,run,'prepare',DAY)
                previous.assert_not_called()
                self.assertFalse((source/(DAY+'.json')).exists())
                write_edition(source,E)
                self.assertRaises(Blocked,run,'build',DAY)
                self.assertRaises(Blocked,run,'close',DAY)
    def test_unapproved_or_diverging_editions(self):
        with TemporaryDirectory(dir=ROOT) as td:
            p=Path(td);r=raw()[1];report={'founder_status':True,'legal':'Validé','eligible':True}
            self.assertEqual(read_current(p,{DAY:r},{DAY:(E,report)},DAY)[2],E)
            self.assertRaises(Blocked,read_current,p,{DAY:r},{DAY:(E,{**report,'eligible':False})},DAY)
            write_edition(p,E)
            self.assertRaises(Blocked,read_current,p,{DAY:r},{DAY:({**E,'title':'Modifié'},report)},DAY)

if __name__=='__main__':unittest.main()
