import json
import os
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from scripts.drive_check import get_token, WORKFLOW, STS, IAM, SCOPES
from scripts.prepare import Blocked

ENV={'GITHUB_ACTIONS':'true','GITHUB_REPOSITORY_ID':'1493072900','GITHUB_REPOSITORY_OWNER_ID':'367923940','GITHUB_REF':'refs/heads/main','GITHUB_EVENT_NAME':'workflow_dispatch','GITHUB_WORKFLOW_REF':WORKFLOW,'LGH_GOOGLE_PROVIDER':'projects/123456/locations/global/workloadIdentityPools/lgh-pool/providers/github','LGH_GOOGLE_SERVICE_EMAIL':'lgh-lecture@lgh-fictive.iam.gserviceaccount.com','ACTIONS_ID_TOKEN_REQUEST_URL':'https://pipelines.actions.githubusercontent.com/example?api-version=2.0','ACTIONS_ID_TOKEN_REQUEST_TOKEN':'fake-runner-token'}

class FederationTest(unittest.TestCase):
    def test_exchange(self):
        with patch.dict(os.environ,ENV,clear=True),patch('scripts.drive_check.request',side_effect=[b'{"value":"fake-jwt"}',b'{"access_token":"fake-federated"}',b'{"accessToken":"fake-google"}']) as r:
            self.assertEqual(get_token(),'fake-google')
            a,b,c=r.call_args_list
            self.assertEqual(parse_qs(urlsplit(a.args[0]).query)['audience'],['https://iam.googleapis.com/'+ENV['LGH_GOOGLE_PROVIDER']])
            self.assertEqual(a.args[1],'fake-runner-token')
            self.assertEqual(b.args[0],STS)
            self.assertEqual(parse_qs(b.kwargs['data'].decode())['subject_token'],['fake-jwt'])
            self.assertTrue(c.args[0].startswith(IAM+'/projects/-/serviceAccounts/'))
            self.assertEqual(c.args[1],'fake-federated')
            self.assertEqual(json.loads(c.kwargs['data']),{'scope':SCOPES.split(),'lifetime':'600s'})
    def test_wrong_repo_branch_workflow(self):
        for k,v in [('GITHUB_REPOSITORY_ID','1'),('GITHUB_REPOSITORY_OWNER_ID','2'),('GITHUB_REF','refs/heads/other'),('GITHUB_WORKFLOW_REF','other'),('GITHUB_EVENT_NAME','push')]:
            with self.subTest(k=k),patch.dict(os.environ,{**ENV,k:v},clear=True),patch('scripts.drive_check.request') as r:
                with self.assertRaises(Blocked):get_token()
                r.assert_not_called()
    def test_wrong_oidc_host(self):
        for url in ['https://evil.example/','https://actions.githubusercontent.com.evil.example/','http://pipelines.actions.githubusercontent.com/','https://user@pipelines.actions.githubusercontent.com/']:
            with self.subTest(url=url),patch.dict(os.environ,{**ENV,'ACTIONS_ID_TOKEN_REQUEST_URL':url},clear=True),patch('scripts.drive_check.request') as r:
                with self.assertRaises(Blocked):get_token()
                r.assert_not_called()
    def test_invalid_provider_and_service(self):
        for k,v in [('LGH_GOOGLE_PROVIDER','https://evil.example/'),('LGH_GOOGLE_SERVICE_EMAIL','personal@example.com')]:
            with patch.dict(os.environ,{**ENV,k:v},clear=True),patch('scripts.drive_check.request') as r:
                with self.assertRaises(Blocked):get_token()
                r.assert_not_called()
    def test_missing_credentials(self):
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaises(Blocked):get_token()
