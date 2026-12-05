'use strict';
'require view';
'require ui';
'require fs';
'require form';
'require rpc';
'require tools.widgets as widgets';

const startupConf = [
	[form.Flag, 'stdout', _('Log stdout')],
	[form.Flag, 'stderr', _('Log stderr')],
	[widgets.UserSelect, 'user', _('Run daemon as user')],
	[widgets.GroupSelect, 'group', _('Run daemon as group')],
	[form.Flag, 'respawn', _('Respawn when crashed')],
	[form.DynamicList, 'env', _('Environment variable'), _('OS environments pass to frp for config file template, see %s.'.format('<a href="https://github.com/fatedier/frp#configuration-file-template">frp README</a>')), { placeholder: 'ENV_NAME=value' }],
	[form.DynamicList, 'conf_inc', _('Additional configs'), _('Config files included in the temporary config file'), { placeholder: '/etc/frp/frps.d/frps_legacy_full.ini' }]
];

const commonConf = [
	[form.Value, 'bind_addr', _('Bind address'), _('BindAddr specifies the address that the server binds to.<br />By default, this value is "0.0.0.0".'), { datatype: 'ipaddr', placeholder: '0.0.0.0' }],
	[form.Value, 'bind_port', _('Bind port'), _('BindPort specifies the port that the server listens on for client connections.<br />By default, this value is 7000.'), { datatype: 'port', placeholder: '7000', rmempty: false }],
	[form.Value, 'kcp_bind_port', _('KCP bind port'), _('KCPBindPort specifies the port that the server listens on for KCP connections. Leave empty to disable.'), { datatype: 'port' }],
	[form.Value, 'vhost_http_port', _('Vhost HTTP port'), _('VhostHTTPPort specifies the port that the server listens on for HTTP requests. Leave empty to disable.'), { datatype: 'port' }],
	[form.Value, 'vhost_https_port', _('Vhost HTTPS port'), _('VhostHTTPSPort specifies the port that the server listens on for HTTPS requests. Leave empty to disable.'), { datatype: 'port' }],
	[form.Value, 'subdomain_host', _('Subdomain host'), _('SubDomainHost specifies the domain that will be attached to the proxy name to form the hostname used by HTTP/HTTPS proxies.<br />By default, this value is "".')],
	[form.Value, 'dashboard_addr', _('Dashboard address'), _('DashboardAddr specifies the address that the dashboard binds to.<br />By default, this value is "0.0.0.0".'), { datatype: 'ipaddr', placeholder: '0.0.0.0' }],
	[form.Value, 'dashboard_port', _('Dashboard port'), _('DashboardPort specifies the port that the dashboard listens on. Leave empty to disable the dashboard.'), { datatype: 'port', placeholder: '7500' }],
	[form.Value, 'dashboard_user', _('Dashboard user'), _('DashboardUser specifies the username used to log in to the dashboard.<br />By default, this value is "admin".')],
	[form.Value, 'dashboard_pwd', _('Dashboard password'), _('DashboardPwd specifies the password used to log in to the dashboard.<br />By default, this value is "admin".'), { password: true }],
	[form.ListValue, 'authentication_method', _('Authentication method'), _('AuthenticationMethod specifies how authentication is performed. Valid values are "token" and "oidc".<br />By default, this value is "token".'), { values: ['token', 'oidc'] }],
	[form.Value, 'token', _('Token'), _('Token specifies the authorization token used to authenticate clients. Clients must have a matching token.<br />By default, this value is "".'), { password: true }],
	[form.Value, 'allow_ports', _('Allowed ports'), _('AllowPorts specifies ranges of ports that clients are allowed to bind. Format: 2000-3000,3001,4000-50000.<br />By default, this value is "".'), { placeholder: '2000-3000,3001,4000-50000' }],
	[form.Value, 'max_pool_count', _('Max pool count'), _('MaxPoolCount specifies the maximum pool size per client.<br />By default, this value is 5.'), { datatype: 'uinteger', placeholder: '5' }],
	[form.Value, 'max_ports_per_client', _('Max ports per client'), _('MaxPortsPerClient specifies the maximum number of ports a single client may bind. 0 means no limit.<br />By default, this value is 0.'), { datatype: 'uinteger', placeholder: '0' }],
	[form.Flag, 'tls_only', _('TLS only'), _('TLSOnly enforces TLS on all client connections.'), { datatype: 'bool', default: 'false' }],
	[form.Flag, 'detailed_errors_to_client', _('Detailed errors to client'), _('DetailedErrorsToClient specifies whether the detailed error is sent back to the client.'), { datatype: 'bool', default: 'true' }],
	[form.Flag, 'enable_prometheus', _('Enable Prometheus'), _('EnablePrometheus enables the Prometheus metrics endpoint on the dashboard port.'), { datatype: 'bool', default: 'false' }],
	[form.Value, 'udp_packet_size', _('UDP packet size'), _('UDPPacketSize specifies the UDP packet size.<br />By default, this value is 1500.'), { datatype: 'uinteger', placeholder: '1500' }],
	[form.Value, 'log_file', _('Log file'), _('LogFile specifies the file where logs are written. Leave empty to log to console.<br />By default, this value is "console".'), { datatype: 'file' }],
	[form.ListValue, 'log_level', _('Log level'), _('LogLevel specifies the minimum log level. Valid values are "trace", "debug", "info", "warn" and "error".<br />By default, this value is "info".'), { values: ['trace', 'debug', 'info', 'warn', 'error'] }],
	[form.Value, 'log_max_days', _('Log max days'), _('LogMaxDays specifies the maximum number of days to keep log information before deletion.<br />By default, this value is 3.'), { datatype: 'uinteger', placeholder: '3' }],
	[form.Flag, 'disable_log_color', _('Disable log color'), _('DisableLogColor disables log colors when LogFile is "console".'), { datatype: 'bool', default: 'false' }],
	[form.DynamicList, '_', _('Additional settings'), _('This list can be used to specify additional parameters which are not included in this LuCI. Each entry is written verbatim into the [common] section.'), { placeholder: 'Key-A=Value-A' }]
];

function setParams(o, params) {
	if (!params)
		return;

	for (let key in params) {
		let val = params[key];

		if (key === 'values') {
			for (let v of val) {
				let args = v;

				if (!Array.isArray(args))
					args = [args];

				o.value.apply(o, args);
			}
		}
		else if (key === 'depends') {
			if (!Array.isArray(val))
				val = [val];

			const deps = [];

			for (let v of val) {
				const d = {};

				for (let vkey in v)
					d[vkey] = v[vkey];

				for (let od of o.deps) {
					for (let dkey in od) {
						d[dkey] = od[dkey];
					}
				}

				deps.push(d);
			}

			o.deps = deps;
		}
		else {
			o[key] = params[key];
		}
	}

	if (params['datatype'] === 'bool') {
		o.enabled = 'true';
		o.disabled = 'false';
	}
}

function defTabOpts(s, t, opts, params) {
	for (let opt of opts) {
		const o = s.taboption(t, opt[0], opt[1], opt[2], opt[3]);

		setParams(o, opt[4]);
		setParams(o, params);
	}
}

function defOpts(s, opts, params) {
	for (let opt of opts) {
		const o = s.option(opt[0], opt[1], opt[2], opt[3]);

		setParams(o, opt[4]);
		setParams(o, params);
	}
}

const callServiceList = rpc.declare({
	object: 'service',
	method: 'list',
	params: ['name'],
	expect: { '': {} }
});

function getServiceStatus() {
	return L.resolveDefault(callServiceList('frps'), {}).then(function (res) {
		let isRunning = false;

		try {
			isRunning = res['frps']['instances']['instance1']['running'];
		}
		catch (e) { }

		return isRunning;
	});
}

function renderStatus(isRunning) {
	const spanTemp = '<em><span style="color:%s"><strong>%s %s</strong></span></em>';

	return String.format(spanTemp, isRunning ? 'green' : 'red',
		_('frp Server'), isRunning ? _('RUNNING') : _('NOT RUNNING'));
}

return view.extend({
	render() {
		let m, s, o;

		m = new form.Map('frps', _('frp Server'),
			_('Configuration of the frps server daemon. The options below are written directly into the [common] section of the generated configuration file.'));

		s = m.section(form.NamedSection, '_status');
		s.anonymous = true;
		s.render = function () {
			L.Poll.add(function () {
				return L.resolveDefault(getServiceStatus()).then(function (res) {
					const view = document.getElementById('service_status');

					if (view)
						view.innerHTML = renderStatus(res);
				});
			});

			function restartService() {
				return fs.exec('/etc/init.d/frps', ['enable']).then(function () {
					return fs.exec('/etc/init.d/frps', ['restart']);
				}).then(function (res) {
					ui.addNotification(null, E('p', _('frps service restarted (exit code %d).').format(res.code)));
				}).catch(function (e) {
					ui.addNotification(null, E('p', _('Failed to restart frps: %s').format(e)), 'error');
				});
			}

			return E('div', {}, E('fieldset', { class: 'cbi-section' }, [
				E('p', { id: 'service_status' }, _('Collecting data ...')),
				E('button', {
					class: 'btn cbi-button cbi-button-action',
					click: ui.createHandlerFn(this, restartService)
				}, _('Enable and restart the frps service'))
			]));
		};

		s = m.section(form.NamedSection, 'common', 'conf');
		s.dynamic = true;

		s.tab('common', _('Common Settings'));
		s.tab('init', _('Startup Settings'));

		defTabOpts(s, 'common', commonConf, { optional: true });

		o = s.taboption('init', form.SectionValue, 'init', form.TypedSection, 'init', _('Startup Settings'));
		s = o.subsection;
		s.anonymous = true;
		s.dynamic = true;

		defOpts(s, startupConf);

		return m.render();
	}
});
