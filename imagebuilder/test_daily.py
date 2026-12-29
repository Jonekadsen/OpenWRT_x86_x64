import copy
import json
import unittest
from unittest.mock import patch
from build import PLUGINS
import daily
import plugin_candidates as candidates


class Daily(unittest.TestCase):
    def test_feed_filter(self):
        for n in ['unrelated','upstream-openlist','openlist','lucky','luci-app-adguardhome','netdata']:
            self.assertFalse(daily.relevant({'base':{n:['升级','1','2']}}))
        self.assertEqual(daily.relevant({'base':{'adguardhome':['升级','1','2']}}),{'adguardhome':['1','2']})
        with self.assertRaises(ValueError):
            daily.relevant({'base':{'dnsmasq-full':['降级','2','1']}})

    def test_lucky(self):
        current=copy.deepcopy(PLUGINS['lucky'])
        report={'Lucky':{'all':['v3.12.0beta','v3.8.1']}}
        candidates.lucky(report,current,None)
        self.assertEqual(PLUGINS['lucky'],current)
        self.assertEqual(report['Lucky']['selected'],'v3.12.0beta')
        self.assertIn('beta_policy',report['Lucky'])

    def test_same_version_dev(self):
        dev=dict(sha='a'*40,version='0.48.027')
        def fetch(url):
            return json.dumps(dict(tree=[dict(path='luci-app-openclash',type='tree',sha=url[-40:])]))
        with patch('core_history.check') as proof:
            self.assertTrue(daily.dev_changed('b'*40,dev,dev['version'],fetch))
            proof.assert_called_once()
            self.assertFalse(daily.dev_changed(dev['sha'],dev,dev['version'],fetch))
            self.assertFalse(daily.dev_changed('b'*40,dev,'0.48.028',fetch))

    def test_agh(self):
        repo='MinimaxFlora/luci-app-adguardhome'
        def fetch(url):
            return 'PKG_VERSION:=1.2.0' if url.endswith('Makefile') else json.dumps({'sha':'a'*40})
        candidate={}
        with patch('daily.source',return_value=['url','hash']) as source:
            for tag in ['v1.1.3','v1.2.0','v1.2.0','v1.1.4']:
                daily.adguard({repo:{'stable':{'tag':tag}}},candidate,fetch)
            source.assert_called_once_with(repo,'a'*40)
            self.assertEqual(candidate['adguardhome']['version'],'1.2.0')

    def test_openlist_release_recipe(self):
        current=copy.deepcopy(PLUGINS['openlist'])
        report={key:{'stable':{'tag':'v4.2.11'}} for key in ('OpenListTeam/OpenList','OpenListTeam/OpenList-OpenWRT')}
        def fetch(url):
            if 'commits/' in url:
                return json.dumps({'sha':'c'*40})
            if '/luci-app-openlist/' in url:
                return 'PKG_VERSION:=4.2.5\nPKG_RELEASE:=2'
            return 'PKG_VERSION:=4.2.11\nPKG_WEB_VERSION:=4.2.11\nPKG_RELEASE:=1\nPKG_HASH:='+'a'*64+'\n HASH:='+'b'*64
        with patch('plugin_candidates.source',return_value=['url','hash']) as source:
            candidates.openlist(report,current,fetch)
            candidates.openlist(report,current,fetch)
            source.assert_called_once()
            self.assertEqual(current['minimum'],{'openlist':'4.2.11-r1','luci-app-openlist':'4.2.5-r2'})
