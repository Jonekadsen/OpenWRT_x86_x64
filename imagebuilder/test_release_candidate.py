"""Controlled future metadata, never used by the production downloader."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import release_metadata as release


class CandidateTests(unittest.TestCase):
    def test_simulated_patch(self):
        current = copy.deepcopy(release.RELEASE)
        version = '25.12.99'
        target = 'https://downloads.immortalwrt.org/releases/' + version
        profile = dict(target='x86/64',arch_packages='x86_64',version_number=version,
                       version_code='r-test',profiles={'generic':{}},
                       linux_kernel=dict(version='6.12.999',release='3',vermagic='a'*32))
        feed = '6.12.999-3-' + 'a'*32
        paths = [p.replace(current['kernel_feed'],feed) for p in current['repositories']]
        names = [current[k][0].replace(current['version'],version) for k in ('imagebuilder','sdk')]
        names.extend(current['release_metadata'])

        def download(url, path, digest=None):
            self.assertTrue(url.startswith(target + '/'))
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text({'sha256sums':''.join('1'*64+' *'+n+'\n' for n in names),
                             'profiles.json':json.dumps(profile),'version.buildinfo':'r-test'}.get(path.name,''))
            return path

        def unpack(archive, path):
            path.mkdir()
            if path.name=='sdk':
                (path/'feeds.conf.default').write_text('src-git --root=package base https://github.com/immortalwrt/immortalwrt.git^'+'a'*40+'\n')
            else:
                (path/'repositories').write_text(''.join(f'{target}/{p}/packages.adb\n' for p in paths))

        with tempfile.TemporaryDirectory() as tmp, patch.object(release,'download',download), \
                patch.object(release,'unpack',unpack), patch.object(release,'run') as verify:
            candidate = release.signed_metadata(Path(tmp),Path(tmp),version)
            self.assertEqual(verify.call_count,8)
            self.assertEqual(candidate['kernel'],'6.12.999~'+'a'*32+'-r3')
            self.assertEqual(list(candidate['repositories']),paths)
            self.assertEqual(current,release.RELEASE)
            with self.assertRaises(ValueError):
                release.signed_metadata(Path(tmp),Path(tmp),'26.12.0')
