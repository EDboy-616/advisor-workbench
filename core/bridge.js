(function () {
  if (window.Workbench) return;
  var pending = {};
  var seq = 0;
  var themeListeners = [];
  function applyVars(vars) {
    if (!vars || typeof vars !== 'object') return;
    Object.keys(vars).forEach(function (k) {
      try { document.documentElement.style.setProperty(k, vars[k]); } catch (e) {}
    });
  }
  window.Workbench = {
    call: function (action, payload) {
      return new Promise(function (resolve) {
        var reqId = 'r' + (++seq);
        pending[reqId] = resolve;
        try {
          parent.postMessage({ type: 'wb-call', action: action, payload: payload || {}, reqId: reqId }, '*');
        } catch (e) {
          delete pending[reqId];
          resolve({ ok: false, error: '暂时连不上工作台' });
        }
      });
    },
    onThemeChange: function (cb) {
      if (typeof cb === 'function') themeListeners.push(cb);
    }
  };
  window.addEventListener('message', function (e) {
    var d = e.data || {};
    if (d.type === 'wb-result' && pending[d.reqId]) {
      var fn = pending[d.reqId];
      delete pending[d.reqId];
      fn(d.res || { ok: false, error: '暂时取不到数据' });
    } else if (d.type === 'wb-theme') {
      applyVars(d.vars || {});
      themeListeners.forEach(function (cb) { try { cb(d.theme || ''); } catch (err) {} });
    }
  });
  document.addEventListener('DOMContentLoaded', function () {
    try { parent.postMessage({ type: 'wb-ready' }, '*'); } catch (e) {}
  });
})();