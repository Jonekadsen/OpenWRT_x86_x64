import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import weekly


class WeeklyTests(unittest.TestCase):
    def test_no_update_and_combined_update(self):
        today = weekly.datetime.now(weekly.timezone.utc).strftime('%Y年%m月%d日')
        for change, prior, rehearsal in ((False,'old',False),(True,'old',False),(True,today,False),(True,today,True),(False,today,True)):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                def detect(cmd, check):
                    self.assertTrue(check)
                    if change:
                        if cmd[-1] == "release":
                            import gzip
                            inventory = weekly.ROOT / weekly.LOCKS[2]
                            (out / inventory.name).write_bytes(gzip.compress(gzip.decompress(inventory.read_bytes()) + b" "))
                        lock = cmd[-1] + '-lock.json'
                        data = weekly.read(weekly.ROOT / lock)
                        data['test'] = True
                        (out / ('candidate-' + lock)).write_text(json.dumps(data))
                with patch.dict(os.environ, OUTPUT=tmp, GITHUB_OUTPUT=str(out/'result'),
                                GITHUB_STEP_SUMMARY=str(out/'summary')), \
                        patch.object(weekly, 'restore', return_value=prior), patch.object(weekly.subprocess, 'run', detect):
                    weekly.discover('owner/repo',rehearsal=rehearsal)
                self.assertEqual((out/'result').read_text().strip(), 'changed=yes' if change and (prior != today or rehearsal) else 'changed=no')
                for lock in weekly.LOCKS[:2]:
                    self.assertEqual('test' in weekly.read(out/lock), change)

    def test_publish_rejects_failed_checks_or_other_image(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
                GITHUB_REF='refs/heads/main', GITHUB_RUN_ID='1', GITHUB_SHA='commit'):
            old = os.getcwd()
            self.addCleanup(os.chdir, old)
            os.chdir(tmp)
            folder = Path('firmware-output')
            folder.mkdir()
            image = folder/'immortalwrt-25.12.2-x86-64-generic-squashfs-combined-efi.img.gz'
            image.write_bytes(b'test')
            sha = weekly.digest(image)
            for status, target, message in [('fail',sha,'reference-upgrade'), ('pass','wrong','different image')]:
                for name, value in {
                    'build-info':dict(commit='commit',release='25.12.2'),
                    'provenance':dict(run='1',images=dict(raw_image=sha),firmware_commit='commit'),
                    'qemu-results':dict(checks=dict(boot='pass')),
                    'reference-upgrade':dict(checks=dict(upgrade=status),target_sha256=target)
                }.items():
                    (folder/(name+'.json')).write_text(json.dumps(value))
                with patch.object(weekly,'gh') as api, self.assertRaisesRegex(ValueError,message):
                    weekly.publish('owner/repo')
                api.assert_not_called()

    def test_release_layout(self):
        title, notes = weekly.release_notes(
            dict(revision='r38135-0c4cd0f9920a',kernel_abi='6.12.103~abi-r1'),
            '2026-12-20T10:29:31Z')
        self.assertEqual(title,'2026年12月20日')
        for field in ('📥 固件下载','源码提交','0c4cd0f','6.12.103','2026-12-20 10:29 UTC'):
            self.assertIn(field,notes)

    def test_missing_kvm_or_wrong_disk(self):
        for sha in ['correct','wrong']:
            with self.assertRaises(ValueError):
                weekly.verify_reboot(dict(qcow2_sha256=sha, checks={}), 'correct')

    def test_specific_beta_only(self):
        import copy
        lock=json.loads((weekly.ROOT/'plugins-lock.json').read_text())['lucky']
        if 'beta/' not in lock['release_url']:
            self.assertFalse(weekly.lucky_policy(lock,[],{}))
            return
        records=[dict(name=k,provenance=lock['release_url']+path,sha256=sha,
                      version=Path(path).name.removeprefix(k+'-').removesuffix('.apk'),
                      arch='x86_64' if k=='lucky' else 'noarch')
                 for k,(path,sha) in lock['apks'].items()]
        static=dict(lucky_binary=lock['binary_sha256'])
        self.assertTrue(weekly.lucky_policy(lock,records,static))
        for key in ['key','binary','source']:
            changed=copy.deepcopy(lock)
            changed[key][1]='0'*64
            with self.assertRaises(ValueError):
                weekly.lucky_policy(changed,records,static)
        for url in ['v3.8.1/','v3.10.1beta/','v3.10.0/']:
            with self.assertRaises(ValueError):
                weekly.lucky_policy(dict(lock,release_url='https://release.66666.host/'+url),records,static)
        for key in ['version','provenance','sha256','arch']:
            altered=copy.deepcopy(records)
            altered[0][key]='wrong'
            with self.assertRaises(ValueError):
                weekly.lucky_policy(lock,altered,static)
        with self.assertRaises(ValueError):
            weekly.lucky_policy(lock,records,dict(lucky_binary='bad'))

    def test_release_bundle(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
                GITHUB_REF='refs/heads/main', GITHUB_RUN_ID='1', GITHUB_SHA='commit'):
            old = os.getcwd()
            self.addCleanup(os.chdir, old)
            os.chdir(tmp)
            folder = Path('firmware-output')
            folder.mkdir()
            stem = 'immortalwrt-25.12.2-x86-64-generic-squashfs-combined-efi'
            images = [folder/(stem+ext) for ext in ('.img.gz','.qcow2')]
            for p in images:
                p.write_text(p.name)
            sha, disk = map(weekly.digest, images)
            extras = [folder/'firmware.manifest']+[folder/k for k in weekly.REQUIRED_REPORTS]
            for p in extras:
                p.write_text('fixture')
            for name, value in {
                'build-info':dict(commit='commit',release='25.12.2',revision='r1-abcdef0',
                                  kernel_abi='6.12.103~abc',qemu_image=images[1].name),
                'provenance':dict(run='1',images=dict(raw_image=sha,qemu_image=disk),firmware_commit='commit'),
                'qemu-results':dict(checks=dict(boot='pass')),
                'reference-upgrade':dict(checks=dict(upgrade='pass'),target_sha256=sha),
                'rolling':dict(target=sha,cases={str(i):{'upgrade' if i else 'SQLite':'pass'} for i in (1,8,24,32,58,60,128,256,0)}),
                'history':dict(target=sha,sources={'release':[42,'old']},cases={'release-new':{'restored':'pass'}}),
                'openclash-ui':dict(image=sha,files=['status.htm'],native=True),
                'luci-zh':dict(qcow2=disk,checks={'Chinese views':'pass'}),
                'plugins':[],'lucky-inputs':[],
                'plugins-lock':dict(lucky=dict(release_url='https://release.66666.host/v3.10.0/')),
                'reboot':dict(qcow2_sha256=disk,checks={'kvm-0':{'cold':'pass','warm 1':'pass',
                    'warm 2':'pass','warm 3':'pass'},'kvm-1':{'cold':'pass'},'kvm-2':{'cold':'pass'}}),
                'pve-static':dict(img_sha256=sha,uncovered=[],efi_bytes=512<<20,efi_free_bytes=490<<20),
                'pve-diff':dict(added=sorted(__import__('firmware_plugins').EXTRAS),missing=[],returned=[]),
                'migration-diff':dict(missing_required=[],unexpected_explicit_removals=[],downgraded={})
            }.items():
                if name=='rolling':
                    for key in ('1','58'):
                        value['cases'][key]['LuCI SHA256 and keep']='pass'
                (folder/(name+'.json')).write_text(json.dumps(value))
            (folder/'build-completed-at.txt').write_text('2026-12-20T10:29:31Z')
            uploaded = []
            def api(*args):
                if args[:2] == ('api','repos/owner/repo/releases/latest'):
                    return json.dumps({'assets':[dict(id=42,digest='sha256:old')]})
                if args[:2] == ('release','create'):
                    self.assertEqual(args[2], '2026年12月20日')
                    self.assertEqual(args[args.index('--title') + 1], args[2])
                if args[:2] == ('release','upload'):
                    uploaded.append(args[3])
                return json.dumps(dict(apiUrl='test',html_url='test',name='2026年12月20日',tag_name='2026年12月20日',assets=[
                    dict(name=p.name,digest='sha256:'+weekly.digest(p)) for p in uploaded]))
            with patch.object(weekly,'gh',api), patch.object(weekly,'validate_inventory'), \
                    patch.object(weekly,'tag_inputs'), patch.object(weekly,'summary'):
                weekly.publish('owner/repo',validate_only=True)
                self.assertEqual(uploaded,[])
                weekly.publish('owner/repo')
            self.assertEqual(uploaded, images)
            (folder/'SHA256SUMS').unlink()
            with patch.object(weekly,'gh',api), patch.object(weekly,'validate_inventory'), \
                    self.assertRaisesRegex(ValueError, 'Actions archive incomplete'):
                weekly.publish('owner/repo')
            self.assertEqual(uploaded, images)
