"""Positive selection from MinimaxFlora: no upstream hooks, init, helpers or file RPC."""
import json
import shutil
import sys
from pathlib import Path

def adapt(src, dst):
    dst.mkdir()
    mk = (src/'Makefile').read_text()
    assert 'PKG_RELEASE:=1' in mk
    mk = mk.replace('PKG_RELEASE:=1','PKG_RELEASE:=2')
    assert 'PKG_VERSION:=1.1.3' in mk and 'rm -rf /etc/AdGuardHome/' in mk
    mk = mk.split('define Package/')[0].replace('+ca-bundle +curl', '+adguardhome +luci-base')
    (dst/'Makefile').write_text(mk+'include $(TOPDIR)/feeds/luci/luci.mk\n# call BuildPackage - OpenWrt buildroot signature\n')
    shutil.copytree(src/'po/zh_Hans',dst/'po/zh_Hans')
    def put(path, value):
        f = dst/path
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_text(value if isinstance(value,str) else json.dumps(value,indent=2)+'\n')
    path='htdocs/luci-static/resources/view/AdGuardHome/base.js'
    js=(src/path).read_text()
    def section(start,end):
        a=js.index(start)
        return js[a:js.index(end,a)]
    form=section('render: function(info)', 'function buildStatus').replace("form.Map('AdGuardHome'", "form.Map('adguardhome'")
    form=form.replace("_('Free and open source, powerful network-wide ads & trackers blocking DNS server.')",
                      "'使用系统原生服务和配置目录。此页面不接管 DNS，也不下载核心。'")
    form+=section('var sStatus =', "s.tab('core'").replace("'AdGuardHome', 'AdGuardHome'", "'config', 'adguardhome'")
    form+=section("o = s.taboption('basic', form.Flag, 'enabled'", "o = s.taboption('basic', form.Flag, 'waitonboot'")
    js="""'use strict';
'require view';
'require form';
'require rpc';
'require poll';
'require dom';
var service = rpc.declare({object:'service', method:'list', params:['name'], expect:{'':{}}});
return view.extend({
""" + form + """
        var refresh = function() {
            return service('adguardhome').then(function(data) {
                var instances = (data.adguardhome || {}).instances || {};
                var up = Object.keys(instances).some(function(k) { return instances[k].running; });
                dom.content(statusP, E('strong', {style: up ? 'color:green' : 'color:red'},
                    up ? _('RUNNING') : _('NOT RUNNING')));
            }).catch(function() { dom.content(statusP, _('Unknown')); });
        };
        poll.add(refresh, 5);
        o = s.taboption('basic', form.Flag, 'verbose', '详细日志');
        o.rmempty = false;
        var labels={config_file:'配置文件',work_dir:'工作目录',user:'运行用户',group:'用户组'};
        Object.keys(labels).forEach(function(k) {
            s.taboption('basic', form.DummyValue, k, labels[k]);
        });
        return m.render().then(function(node) { refresh(); return node; });
    }
});
"""
    assert js.count("'config', 'adguardhome'")==2
    put(path,js)
    key='luci-app-adguardhome'
    put('root/usr/share/rpcd/acl.d/'+key+'.json',{key:{'description':'Official adguardhome service',
        'read':{'ubus':{'service':['list']},'uci':['adguardhome']}, 'write':{'uci':['adguardhome']}}})
    put('root/usr/share/luci/menu.d/'+key+'.json',{'admin/services/adguardhome':{
        'title':'AdGuard Home','order':11,'action':{'type':'view','path':'AdGuardHome/base'},
        'depends':{'acl':[key],'uci':{'adguardhome':True}}}})
if __name__=='__main__':
    adapt(Path(sys.argv[1]),Path(sys.argv[2]))
