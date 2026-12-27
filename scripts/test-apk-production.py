"""Offline bootstrap tests. Mock GitHub only, generate disposable real keys."""
import os, runpy, subprocess, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

bootstrap=runpy.run_path(str(Path(__file__).with_name('setup-apk-production.py')))
class Setup(unittest.TestCase):
    def test_setup(self):
        with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'CI':'','GITHUB_ACTIONS':''}):
            folder=Path(t)/'keys'
            env={'deployment_branch_policy':{'custom_branch_policies':True}}
            rules={'total_count':1,'branch_policies':[{'name':'main','type':'tag'}]}
            secrets=[]
            variables=[]
            def api(path,**params):
                return {'OpenWRT_x86_x64':{'default_branch':'main','permissions':{'admin':True},'has_pages':True},
                    'main':{'protected':True},'pages':{'build_type':'workflow'},
                    'environments?per_page=100':{'total_count':1,'environments':[{'name':'apk-production'}]},
                    'apk-production':env,'deployment-branch-policies':rules,
                    'secrets?per_page=100':{'total_count':len(secrets),'secrets':secrets},
                    'variables?per_page=100':{'total_count':len(variables),'variables':variables}}[path.split('/')[-1]]
            run=subprocess.run
            def mock(args,**kw):
                if args[0]!='gh':
                    return run(args,**kw)
                if args[1]=='variable':
                    variables.append({'name':args[3],'value':args[-1]})
                else:
                    self.assertEqual(args[1:3],['secret','set'])
                    self.assertTrue(kw['stdin'].read().startswith(b'-----BEGIN EC PRIVATE KEY'))
                    secrets.append({'name':args[3]})
            setup=bootstrap['setup']
            with patch.dict(setup.__globals__,api=api),patch.object(subprocess,'run',mock):
                with self.assertRaisesRegex(SystemExit,'Branch main'):
                    setup(folder)
                self.assertFalse(folder.exists())
                rules['branch_policies'][0]['type']='branch'
                setup(folder)
                self.assertEqual((folder/'private.pem').stat().st_mode&0o777,0o600)
                with self.assertRaisesRegex(SystemExit,'拒绝覆盖'):
                    setup(folder)
                secrets.clear()
                variables[0]['value']='wrong'
                with self.assertRaisesRegex(SystemExit,'指纹不匹配'):
                    setup(folder)
                self.assertFalse(secrets)
if __name__=='__main__':
    unittest.main()
