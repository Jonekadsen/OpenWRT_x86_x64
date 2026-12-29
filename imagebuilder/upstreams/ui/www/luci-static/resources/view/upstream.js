'use strict';
'require view';
'require rpc';
'require ui';

const call = method => rpc.declare({ object: 'upstream', method: method });
const status = call('status'), refresh = call('refresh'), install = call('install'), rollback = call('rollback');
const gh = 'https://github.com/';
const rows = [
 ['OpenList','openlist','openlist',gh+'OpenListTeam/OpenList/releases','核心与 Web'],
 ['OpenList LuCI','luci-app-openlist','bundle',gh+'OpenListTeam/OpenList-OpenWRT/releases','中文包随套件'],
 ['Lucky','lucky','lucky','https://release.66666.host/','Beta 优先 · 禁止降级'],
 ['OpenClash','luci-app-openclash','openclash',gh+'vernesong/OpenClash/commits/dev','仅 Dev'],
 ['Mihomo','core','alpha',gh+'MetaCubeX/mihomo/commits/Alpha','仅 Alpha · amd64-v3'],
 ['AdGuard Home LuCI','luci-app-adguardhome','agh',gh+'MinimaxFlora/luci-app-adguardhome/releases','增强版与中文包'],
 ['AdGuard Home','adguardhome','adguardhome','https://downloads.immortalwrt.org/releases/25.12.2/','原生 APK'],
 ['Netdata','netdata','netdata',gh+'immortalwrt/packages/tree/openwrt-25.12/admin/netdata','保留关机修复']
];
function request(fn, text) {
    const run = () => fn().then(result => {
        ui.hideModal();
        ui.addNotification(null,E('p',{},result.result));
    });
    if (!text) return run();
    ui.showModal('确认本地事务', [
        E('p',{},text+'？仅处理本机已审核的界面包。请确认已完成快照及备份。'),
        E('div',{class:'right'},[
            E('button',{class:'btn','click':ui.hideModal},'取消'),
            E('button',{class:'btn cbi-button-action','click':run},'确认执行')
        ])
    ]);
}
return view.extend({
    load: function() { return status(); },
    render: function(data) {
        const table=E('table',{class:'table'},E('tr',{class:'tr table-titles'},
            ['软件','本机版本','渠道参考','维护策略','兼容性','上游记录'].map(t=>E('th',{class:'th'},t))));
        rows.forEach(([label,key,channel,url,policy])=>{
            let installed=data['upstream-'+key] || data[key] || '未识别';
            if (key==='core') installed=(installed.match(/alpha-g?[0-9a-f]+/)||[installed])[0];
            const target=data['latest_'+channel] || '待检查';
            let gate='待复核';
            if (key==='netdata') gate='需关机验收';
            else if (key==='core') gate=installed===target?'同版本':'需验证 CPU';
            else if (key==='adguardhome') gate='原生管理';
            else if (channel==='agh' && data.approved) gate='本地审核包';
            else if (installed.split('-r')[0]===target.replace(/^v/,'').replace(/beta[0-9]*$/,'')) gate='同版本';
            const cells=[label,installed,target,policy,gate,E('a',{href:url,target:'_blank',rel:'noopener noreferrer'},'查看记录 ↗')];
            table.appendChild(E('tr',{class:'tr'},cells.map(v=>E('td',{class:'td'},v))));
        });
        const btn=(title,fn,off)=>E('button',{class:'btn cbi-button-action',disabled:off||null,click:fn},title);
        return E('div',{},[
            E('h2',{},'官方更新'),E('p',{},'上游版本仅供参考，安装和回滚只开放本机审核过的 AdGuard Home 界面包。'),
            E('p',{class:'cbi-section-descr'},'本机版本读取自 APK 与核心文件。渠道参考来自最近一次检查或构建记录。版本变化不代表可安装。'),
            table,
            E('div',{class:'cbi-page-actions'},[
                btn('检查上游',()=>request(refresh)),btn('刷新状态',()=>window.location.reload()),
                btn('安装增强版',()=>request(install,'安装 AdGuard Home 增强版 LuCI'),!data.approved||!!data['upstream-set-adguardhome']),
                btn('回滚界面',()=>request(rollback,'恢复原有 AdGuard Home LuCI'),!data.approved||!data['upstream-set-adguardhome'])
            ]),
            E('h3',{},'操作记录'),E('pre',{},(data.log || '暂无操作').replace(/install/g,'安装').replace(/rollback/g,'回滚').replace(/refresh/g,'检查'))
        ]);
    },
    handleSaveApply:null,handleSave:null,handleReset:null
});
