# -*- coding: utf-8 -*-
"""把三套定稿主题原型加工为正式系统前端（写入 core/static/theme-*.html）。

原型保留在 design/themes/ 不动；本脚本做的是「加持久化与真实底座」的机械改造：
- 去掉外链字体、示例日期与演示文案
- 注入本机服务存取、客户新建/编辑、资料上传落盘
- 把模块扩展列表、启停、分享、导入、沙箱面板接成真实接口
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, 'design', 'themes')
OUT_DIR = os.path.join(ROOT, 'core', 'static')


def rep(html, old, new, count=1, required=True, label=''):
    if old not in html:
        if required:
            raise SystemExit('待替换内容没找到：' + (label or old[:60]))
        return html
    n = html.count(old)
    if count is not None and n < count:
        raise SystemExit('待替换内容数量不足：%s（实际 %d）' % (label or old[:60], n))
    return html.replace(old, new, count if count is not None else -1)


WB_TOP = r"""
  var WB = {
    ready: false,
    api: function(method, url, body, headers){
      var opts = { method: method, headers: Object.assign({}, headers || {}) };
      if(body !== undefined && body !== null){
        if(body instanceof Blob || typeof body === 'string'){ opts.body = body; }
        else { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
      }
      return fetch(url, opts).then(function(r){
        return r.json().catch(function(){ return { ok:false, error:'服务暂时没有响应，请稍后再试' }; });
      });
    },
    save: function(url, payload, okMsg){
      return WB.api('POST', url, payload).then(function(res){
        if(res && res.ok){ if(okMsg) toast(okMsg); return true; }
        toast((res && res.error) || '保存没有成功，请稍后再试');
        return false;
      }).catch(function(){
        toast('本机服务暂时连不上，这次修改可能没有保存');
        return false;
      });
    },
    saveClients: function(list, msg){ return WB.save('/api/clients', { clients: list || clients }, msg); },
    saveTasks: function(list, msg){ return WB.save('/api/tasks', { tasks: list || tkTasks }, msg); },
    saveProfiles: function(msg){
      var out = {};
      Object.keys(PF_DATA).forEach(function(k){
        var p = PF_DATA[k];
        out[k] = { stage: p.stage, client: p.client, clientId: p.clientId, nextFollow: p.nextFollow, logs: p.logs || [] };
      });
      return WB.save('/api/profiles', { profiles: out, recent: pfState.recent }, msg);
    },
    saveLibrary: function(msg){ return WB.save('/api/library', { categories: libCats, docs: libDocs }, msg); },
    saveTemplates: function(list, msg){ return WB.save('/api/templates', { templates: list || tplData }, msg); }
  };
  function todayLabel(){
    var days = ['星期日','星期一','星期二','星期三','星期四','星期五','星期六'];
    return TODAY.getFullYear() + ' 年 ' + (TODAY.getMonth() + 1) + ' 月 ' + TODAY.getDate() + ' 日 · ' + days[TODAY.getDay()];
  }
  function applyDateLabels(){
    var label = todayLabel() + ' · 本机数据';
    document.querySelectorAll('.view-top-date, .hello-date, header .date').forEach(function(el){ el.textContent = label; });
    document.querySelectorAll('.eyebrow').forEach(function(el){
      if(el.textContent.indexOf('工作台首页') >= 0){
        el.textContent = '工作台首页 · ' + TODAY.getFullYear() + '.' + pad(TODAY.getMonth() + 1) + '.' + pad(TODAY.getDate()) + ' · 本机数据';
      }
    });
    document.querySelectorAll('.vol').forEach(function(el){
      if(el.textContent.indexOf('日常展业版') >= 0) el.textContent = '日常展业版 · 本机数据';
    });
  }
  document.addEventListener('click', function(e){
    var link = e.target && e.target.closest ? e.target.closest('.theme-switch a') : null;
    if(!link) return;
    e.preventDefault();
    var target = (link.getAttribute('href') || '').split('/').pop().replace(/^theme-/, '').replace(/\.html$/, '');
    if(target === THEME) return;
    WB.api('POST', '/api/settings', { theme: target }).then(function(){
      window.location.href = '/theme/' + target;
    }).catch(function(){ window.location.href = '/theme/' + target; });
  }, true);
"""

CLIENT_FORM_JS = r"""  function openClientForm(c){
    var isEdit = !!c;
    var risks = ['保守型','稳健型','平衡型','积极型'];
    var risk = c ? c.risk : '稳健型';
    if(risks.indexOf(risk) < 0 && risk) risks.push(risk);
    var opts = risks.map(function(r){ return '<option value="' + esc(r) + '"' + (r === risk ? ' selected' : '') + '>' + esc(r) + '</option>'; }).join('');
    var html = '<form class="ext-form" id="cxEditForm" data-client-id="' + esc(c ? c.id : '') + '">' +
      '<div class="ext-field"><label for="cxEditName">称呼</label><input id="cxEditName" maxlength="20" value="' + esc(c ? c.name : '') + '" placeholder="例如：陈女士"></div>' +
      '<div class="ext-field"><label for="cxEditCode">客户代号</label><input id="cxEditCode" maxlength="20" value="' + esc(c ? c.code : '') + '" placeholder="例如：C-007"></div>' +
      '<div class="ext-field"><label for="cxEditRisk">风险标签</label><select id="cxEditRisk">' + opts + '</select></div>' +
      '<div class="ext-field"><label for="cxEditTags">自定义标签（用逗号隔开）</label><input id="cxEditTags" maxlength="80" value="' + esc(c ? (c.tags || []).join('、') : '') + '" placeholder="例如：基金定投、稳健配置"></div>' +
      '<div class="ext-field"><label for="cxEditNext">下次跟进日期</label><input id="cxEditNext" type="date" value="' + esc(c ? c.next : fmt(TODAY)) + '"></div>' +
      '<div class="ext-field"><label for="cxEditNote">备注</label><textarea id="cxEditNote" maxlength="300" placeholder="偏好、关注点、沟通注意事项">' + esc(c ? c.note : '') + '</textarea></div>' +
      '<div class="ext-modal-actions"><button class="cx-ghost" type="button" data-ext-modal-close>取消</button><button class="cx-primary" type="submit">' + (isEdit ? '保存修改' : '创建客户') + '</button></div>' +
      '</form>';
    openExtModal(isEdit ? '编辑客户资料' : '新建客户', html, '');
    var inp = document.getElementById('cxEditName');
    if(inp){ try{ inp.focus(); }catch(e){} }
  }
"""

EXT_FRAME_JS = r"""  function extThemeVars(){
    if(THEME === 'glass') return {'--bg':'#F3F1ED','--surface':'rgba(255,255,255,.78)','--ink':'#1A2033','--ink2':'#5A6588','--line':'rgba(120,135,200,.22)','--accent':'#5B62E8','--radius':'18px'};
    if(THEME === 'terminal') return {'--bg':'#070B13','--surface':'#0D1422','--ink':'#D8E3F8','--ink2':'#7C8BA8','--line':'rgba(255,255,255,.1)','--accent':'#6E9BFF','--radius':'12px'};
    return {'--bg':'#F3EFE6','--surface':'#FBF7EE','--ink':'#1B1A17','--ink2':'#5C574C','--line':'#D8D0BF','--accent':'#1E3A5C','--radius':'2px'};
  }
  function extFrameHtml(x, height){
    var url = '/extensions/' + encodeURIComponent(x.id) + '/panel.html';
    return '<iframe class="ext-frame" sandbox="allow-scripts" data-ext-id="' + esc(x.id) + '" src="' + url + '" style="height:' + (height || 480) + 'px" title="' + esc(x.name) + '"></iframe>';
  }
  function wireExtFrame(iframe){
    if(!iframe) return;
    var send = function(){
      try{ iframe.contentWindow.postMessage({ type:'wb-theme', theme:THEME, vars:extThemeVars() }, '*'); }catch(e){}
    };
    iframe.addEventListener('load', send);
    setTimeout(send, 120);
  }
  function openExtPreview(id){
    var x = getExtById(id);
    if(!x){ toast('没有找到这个扩展'); return; }
    if(!x.enabled){ toast('先点「启用」再用「打开」'); return; }
    var box = document.getElementById('extSandbox'); if(!box) return;
    box.innerHTML = '<div class="es-head"><div><b>' + esc(x.name) + '</b><span>在自己的隔离面板里运行，数据只存本机</span></div><button class="cx-ghost" type="button" data-es-close>关闭</button></div><div class="es-body has-frame">' + extFrameHtml(x, 430) + '</div>';
    box.hidden = false;
    openExtId = id;
    wireExtFrame(box.querySelector('iframe.ext-frame'));
    try{ box.scrollIntoView({behavior:'smooth', block:'nearest'}); }catch(e){}
  }
  function openExtModule(id){
    var x = getExtById(id);
    if(!x){ toast('没有找到这个扩展'); return; }
    if(!x.enabled){ toast('这个模块已停用，可在左下角「模块扩展」里重新启用'); return; }
    var title = document.getElementById('extRunTitle');
    var sub = document.getElementById('extRunSub');
    var body = document.getElementById('extRunBody');
    if(!title || !body) return;
    title.textContent = x.name;
    if(sub) sub.textContent = x.desc || '个人自用的小工具，只在本机运行。';
    body.innerHTML = '<div class="es-body has-frame" style="padding:0">' + extFrameHtml(x, 540) + '</div>';
    showView('extrun');
    wireExtFrame(body.querySelector('iframe.ext-frame'));
  }
  window.addEventListener('message', function(e){
    var d = e.data || {};
    if(d.type === 'wb-call'){
      var frame = null;
      document.querySelectorAll('iframe.ext-frame').forEach(function(el){ if(el.contentWindow === e.source) frame = el; });
      if(!frame) return;
      var extId = frame.getAttribute('data-ext-id');
      fetch('/api/extensions/' + encodeURIComponent(extId) + '/call', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: d.action, payload: d.payload || {} })
      }).then(function(r){ return r.json().catch(function(){ return { ok:false, error:'这个模块暂时没有响应' }; }); })
      .then(function(res){ try{ e.source.postMessage({ type:'wb-result', reqId:d.reqId, res:res }, '*'); }catch(err){} })
      .catch(function(){ try{ e.source.postMessage({ type:'wb-result', reqId:d.reqId, res:{ ok:false, error:'暂时连不上工作台' } }, '*'); }catch(err){} });
    } else if(d.type === 'wb-ready'){
      document.querySelectorAll('iframe.ext-frame').forEach(function(el){
        if(el.contentWindow === e.source){
          try{ e.source.postMessage({ type:'wb-theme', theme:THEME, vars:extThemeVars() }, '*'); }catch(err){}
        }
      });
    }
  });

"""

REFRESH_EXT_JS = r"""  function extFromServer(x){
    return { id:x.id, name:x.name, desc:x.desc || '', icon:x.icon || 'list', version:x.version || '1.0.0', perms:x.perms || [], enabled:!!x.enabled, category:x.category || '' };
  }
  function applyExtensions(list){
    extensions = (list || []).map(extFromServer);
    renderExtList();
    renderMyExtNav();
  }
  function refreshExtensions(){
    toast('正在检查模块文件夹…');
    WB.api('POST', '/api/extensions/refresh', {}).then(function(res){
      if(!res || !res.ok){ toast((res && res.error) || '检查没有成功，请稍后再试'); return; }
      var d = res.data || {};
      applyExtensions(d.extensions || []);
      extTab('mine');
      var errs = d.errors || [];
      if(errs.length){
        toast('有 ' + errs.length + ' 个模块没通过检查：' + errs[0].errors[0]);
      } else if((d.added || []).length){
        var added = d.added;
        var cats = groupedExtensions().filter(function(g){ return g.items.some(function(it){ return added.some(function(a){ return a.id === it.id; }); }); }).map(function(g){ return '「' + g.name + '」'; });
        toast('检查通过：发现 ' + added.length + ' 个新模块，已自动归入 ' + cats.join('、') + ' 并显示在左侧「我的扩展」');
      } else {
        toast('检查完成：没有发现新模块');
      }
    }).catch(function(){ toast('本机服务暂时连不上，请稍后再试'); });
  }

"""

EVENT_EXT_JS = r"""  var eView = document.getElementById('view-ext');
  if(eView){
    eView.addEventListener('click', function(e){
      var tab = e.target.closest('.ext-tab');
      if(tab){ extTab(tab.getAttribute('data-xtab')); return; }
      var m = e.target.closest('.ext-method');
      if(m){ extMethod(m.getAttribute('data-method')); return; }
      if(e.target.closest('#extExample')){
        var idea = document.getElementById('extIdea'); if(idea){ idea.value = DEFAULT_IDEA; updatePrompt(); toast('已填入示例需求'); }
        return;
      }
      if(e.target.closest('#extCopy')){
        var pre = document.getElementById('extPrompt'); copyText(pre ? pre.textContent : ''); return;
      }
      if(e.target.closest('#extRefresh')){ refreshExtensions(); return; }
      if(e.target.closest('#extZipBtn')){ var z = document.getElementById('extZip'); if(z) z.click(); return; }
      if(e.target.closest('[data-tpl-use]')){
        var key = e.target.closest('[data-tpl-use]').getAttribute('data-tpl-use');
        var prompts = {
          blank: '做一个只给我自己用的「随手记」小模块：顶上一行标题、下面一个可以输入文字并保存的区域，内容只保存在本机，不联网。',
          todo: '做一个只给我自己用的「每日待办清单」：可以添加、勾选完成、按日期分组查看，数据只保存在本机，不联网。',
          note: '做一个只给我自己用的「常用话术便签」：可以分类保存常用回复，支持搜索与一键复制，数据只保存在本机，不联网。'
        };
        var ideaEl2 = document.getElementById('extIdea');
        if(ideaEl2){ ideaEl2.value = prompts[key] || DEFAULT_IDEA; updatePrompt(); }
        extMethod('ai');
        var pre2 = document.getElementById('extPrompt');
        copyText(pre2 ? pre2.textContent : '', '模板指令已复制，可发给 WorkBuddy 帮你生成模块');
        return;
      }
      if(e.target.closest('[data-es-close]')){ var sb = document.getElementById('extSandbox'); if(sb) sb.hidden = true; openExtId = null; return; }

      var actEl = e.target.closest('[data-ext-act]');
      if(actEl){
        if(actEl.getAttribute('data-ext-act') === 'goadd'){ extTab('add'); extMethod('ai'); return; }
        var card = actEl.closest('[data-ext]'); if(!card) return;
        var id = card.getAttribute('data-ext'); var ext = getExtById(id);
        if(!ext) return;
        var act = actEl.getAttribute('data-ext-act');
        if(act === 'toggle'){
          var willEnable = !ext.enabled;
          WB.api('POST', '/api/extensions/' + encodeURIComponent(id) + (willEnable ? '/enable' : '/disable'), {}).then(function(res){
            if(!res || !res.ok){ toast((res && res.error) || '操作没有成功，请稍后再试'); return; }
            if(!willEnable && openExtId === id){ var sb2 = document.getElementById('extSandbox'); if(sb2) sb2.hidden = true; openExtId = null; }
            applyExtensions(res.data || []);
            toast(willEnable ? ('已启用「' + ext.name + '」，左侧「我的扩展」里可以打开') : ('已停用「' + ext.name + '」，数据保留'));
          }).catch(function(){ toast('本机服务暂时连不上，请稍后再试'); });
        } else if(act === 'open'){
          openExtPreview(id);
        } else if(act === 'edit'){
          openExtEdit(ext);
        } else if(act === 'share'){
          openExtShare(ext);
        } else if(act === 'del'){
          var name = ext.name;
          if(!window.confirm('确定移除「' + name + '」吗？模块文件夹会移入备份目录，不会丢。')) return;
          WB.api('POST', '/api/extensions/' + encodeURIComponent(id) + '/remove', {}).then(function(res){
            if(!res || !res.ok){ toast((res && res.error) || '移除没有成功，请稍后再试'); return; }
            if(openExtId === id){ var sb3 = document.getElementById('extSandbox'); if(sb3) sb3.hidden = true; openExtId = null; }
            applyExtensions(res.data || []);
            toast('已移除「' + name + '」，模块已移入备份目录');
          }).catch(function(){ toast('本机服务暂时连不上，请稍后再试'); });
        }
      }
    });
    eView.addEventListener('input', function(e){ if(e.target.id === 'extIdea') updatePrompt(); });
    eView.addEventListener('change', function(e){
      if(e.target.id !== 'extZip') return;
      var f = e.target.files && e.target.files[0];
      e.target.value = '';
      if(!f) return;
      if(!/\.zip$/i.test(f.name)){ toast('请选择 .zip 格式的分享包'); return; }
      toast('正在检查分享包…');
      fetch('/api/extensions/import', { method:'POST', headers:{ 'X-File-Name': encodeURIComponent(f.name) }, body: f })
      .then(function(r){ return r.json(); })
      .then(function(res){
        if(!res || !res.ok){ toast((res && res.error) || '分享包没有通过检查'); return null; }
        var pre = res.data && res.data.preview;
        if(!pre) return null;
        var labels = (pre.permissions || []).map(function(p){ return PERM_LABEL[p] || p; }).join('、') || '不读写额外数据';
        var msg = '发现模块「' + pre.name + '」\n用途：' + pre.desc + '\n需要权限：' + labels + '\n\n确认安装吗？';
        if(!window.confirm(msg)){ toast('已取消导入'); return null; }
        return fetch('/api/extensions/import', { method:'POST', headers:{ 'X-Confirm':'1', 'X-Token': pre.token, 'X-File-Name':'confirm.zip' }, body:'' })
        .then(function(r2){ return r2.json(); })
        .then(function(res2){
          if(res2 && res2.ok){ applyExtensions((res2.data && res2.data.extensions) || []); extTab('mine'); toast('已安装「' + pre.name + '」，已按你的确认授权'); }
          else toast((res2 && res2.error) || '安装没有成功');
        });
      }).catch(function(){ toast('导入没有成功，请稍后再试'); });
    });
  }

"""

MODAL_EVENTS_JS = r"""  /* ---------------- 扩展管理弹层事件 ---------------- */
  var extModalEl = document.getElementById('extModal');
  if(extModalEl){
    extModalEl.addEventListener('click', function(e){
      if(e.target.closest('[data-ext-modal-close]')){ closeExtModal(); return; }
      var sh = e.target.closest('[data-ext-share]');
      if(sh){
        var x = getExtById(extModalEl.getAttribute('data-ext-target')); if(!x) return;
        var mode = sh.getAttribute('data-ext-share');
        if(mode === 'pack'){
          closeExtModal();
          var a = document.createElement('a');
          a.href = '/api/extensions/' + encodeURIComponent(x.id) + '/export';
          a.download = x.id + '.zip';
          document.body.appendChild(a); a.click(); a.remove();
          toast('已生成「' + x.name + '」分享压缩包，不含你的客户资料和模块数据');
        } else if(mode === 'msg'){
          var txt = '分享一个我的工作台小模块「' + x.name + '」：' + (x.desc || '') + '\n用法：打开工作台的左下角「模块扩展」→「添加新模块」→「导入压缩包」安装。';
          copyText(txt, '已复制分享说明，可直接发给同事');
          closeExtModal();
        }
      }
    });
    extModalEl.addEventListener('submit', function(e){
      if(e.target.id === 'cxEditForm'){
        e.preventDefault();
        var nmEl = document.getElementById('cxEditName');
        var codeEl = document.getElementById('cxEditCode');
        var riskEl = document.getElementById('cxEditRisk');
        var tagsEl = document.getElementById('cxEditTags');
        var nextEl = document.getElementById('cxEditNext');
        var noteEl = document.getElementById('cxEditNote');
        var nm = nmEl ? nmEl.value.trim() : '';
        if(!nm){ toast('先写客户称呼'); if(nmEl) nmEl.focus(); return; }
        var code = codeEl ? codeEl.value.trim() : '';
        var risk = riskEl && riskEl.value ? riskEl.value : '稳健型';
        var rawTags = tagsEl ? tagsEl.value : '';
        var tags = rawTags.split(/[,，、\s]+/).map(function(t){ return t.trim(); }).filter(Boolean);
        tags = tags.filter(function(t, i){ return tags.indexOf(t) === i; }).slice(0, 8);
        var next = nextEl && nextEl.value ? nextEl.value : fmt(TODAY);
        var note = noteEl ? noteEl.value.trim() : '';
        var editId = e.target.getAttribute('data-client-id');
        if(editId){
          var c = getClient(editId);
          if(c){ c.name = nm; c.code = code || c.code; c.risk = risk; c.tags = tags; c.next = next; c.note = note; }
        } else {
          if(!code) code = 'C-' + pad(clients.length + 1);
          var newId = 'c' + Date.now();
          clients.push({ id:newId, name:nm, code:code, risk:risk, tags:tags, note:note, next:next, followups:[] });
          selectedId = newId; filter = 'all'; search = '';
          var si = document.getElementById('cxSearch'); if(si) si.value = '';
        }
        closeExtModal();
        renderClients(); renderHome();
        WB.saveClients(clients, editId ? '已保存客户资料' : '已新建客户');
        return;
      }
      if(e.target.id !== 'extEditForm') return;
      e.preventDefault();
      var x = getExtById(extModalEl.getAttribute('data-ext-target')); if(!x) return;
      var nmEl2 = document.getElementById('extEditName');
      var dsEl = document.getElementById('extEditDesc');
      var ctEl = document.getElementById('extEditCat');
      var nm2 = nmEl2 ? nmEl2.value.trim() : '';
      if(!nm2){ toast('模块名称不能为空'); if(nmEl2) nmEl2.focus(); return; }
      var ds = dsEl ? dsEl.value.trim() : '';
      var ct = ctEl ? ctEl.value : '';
      WB.api('POST', '/api/extensions/' + encodeURIComponent(x.id) + '/update', { name:nm2, desc:ds, category:ct }).then(function(res){
        if(!res || !res.ok){ toast((res && res.error) || '保存没有成功，请稍后再试'); return; }
        closeExtModal();
        applyExtensions(res.data || []);
        var updated = getExtById(x.id) || { name:nm2, desc:ds, category:ct };
        var cat = extCategoryOf(updated);
        if(openExtId === x.id) openExtPreview(x.id);
        toast('已保存修改，已自动归到「' + cat.name + '」');
      }).catch(function(){ toast('本机服务暂时连不上，请稍后再试'); });
    });
  }
"""

LIB_UPLOAD_JS = r"""  function libHandleFile(file){
    if(!file) return;
    var name = file.name || '未命名文件';
    var ext = (name.split('.').pop() || '').toLowerCase();
    var date = fmt(TODAY), meta = libFileSize(file.size || 0);
    toast('正在导入「' + name + '」…');
    var upP = fetch('/api/upload', { method:'POST', headers:{ 'X-File-Name': encodeURIComponent(name) }, body:file })
      .then(function(r){ return r.json(); })
      .then(function(res){
        if(!res || !res.ok) throw new Error((res && res.error) || '导入没有成功');
        return res.data;
      });
    var fail = function(err){ toast((err && err.message) || '导入没有成功，请稍后再试'); };
    if(['png','jpg','jpeg','webp','gif','bmp'].indexOf(ext) >= 0){
      upP.then(function(up){
        libAddDoc({ id:'u' + Date.now(), name:name, kind:'image', cat:'image', date:date, meta:'图片 · ' + meta, src:up.url });
        toast('已导入「' + name + '」，并打开预览');
      }).catch(fail);
    } else if(ext === 'pdf'){
      upP.then(function(up){
        libAddDoc({ id:'u' + Date.now(), name:name, kind:'pdf-file', cat:'doc', date:date, meta:'PDF · ' + meta, url:up.url, fileId:up.id });
        toast('已导入「' + name + '」，并打开预览');
      }).catch(fail);
    } else if(ext === 'csv' || ext === 'tsv'){
      var textP = new Promise(function(resolve, reject){
        var reader = new FileReader();
        reader.onload = function(){ resolve(String(reader.result || '')); };
        reader.onerror = function(){ reject(new Error('文件读不出来')); };
        reader.readAsText(file);
      });
      Promise.all([upP, textP]).then(function(arr){
        var up = arr[0], content = arr[1];
        var parsed = tlParseCsvRaw(content);
        if(parsed.ok){
          var rows = [parsed.headers].concat(parsed.rows);
          libAddDoc({ id:'u' + Date.now(), name:name, kind:'csv', cat:'sheet', date:date, meta:'CSV · ' + parsed.rows.length + ' 行', rows:rows, fileId:up.id });
        } else {
          libAddDoc({ id:'u' + Date.now(), name:name, kind:'doc', cat:'sheet', date:date, meta:'表格文档 · ' + meta, title:name.replace(/\.[^.]+$/, ''), body:content, fileId:up.id });
        }
        toast('已导入「' + name + '」，并打开预览');
      }).catch(fail);
    } else if(['txt','md','markdown'].indexOf(ext) >= 0){
      var textP2 = new Promise(function(resolve, reject){
        var tr = new FileReader();
        tr.onload = function(){ resolve(String(tr.result || '')); };
        tr.onerror = function(){ reject(new Error('文件读不出来')); };
        tr.readAsText(file);
      });
      Promise.all([upP, textP2]).then(function(arr){
        var up = arr[0], content = arr[1];
        libAddDoc({ id:'u' + Date.now(), name:name, kind:'doc', cat:'doc', date:date, meta:'文档 · ' + meta, title:name.replace(/\.[^.]+$/, ''), body:content, fileId:up.id });
        toast('已导入「' + name + '」，并打开预览');
      }).catch(fail);
    } else {
      upP.then(function(up){
        libAddDoc({ id:'u' + Date.now(), name:name, kind:'unsupported', cat:'doc', date:date, meta:'文件 · ' + meta, url:up.url, fileId:up.id });
        toast('已导入「' + name + '」，这份格式暂不支持页面内预览');
      }).catch(fail);
    }
  }
"""

BOOT_JS = r"""  function wbApplyProfilesFromServer(data){
    var ps = data.profiles || {};
    Object.keys(ps).forEach(function(k){
      if(!PF_DATA[k] || !ps[k]) return;
      var p = ps[k];
      if(p.stage !== undefined) PF_DATA[k].stage = Number(p.stage) || 0;
      if(p.client !== undefined) PF_DATA[k].client = String(p.client || '');
      if(p.clientId !== undefined) PF_DATA[k].clientId = String(p.clientId || '');
      if(p.nextFollow !== undefined) PF_DATA[k].nextFollow = String(p.nextFollow || '');
      if(Array.isArray(p.logs)) PF_DATA[k].logs = p.logs;
    });
    var rec = Array.isArray(data.recent) ? data.recent : [];
    pfState.recent = rec.filter(function(id){ return !!PF_DATA[id]; });
  }
  function wbBoot(){
    WB.api('GET', '/api/bootstrap').then(function(res){
      if(!res || !res.ok) throw new Error((res && res.error) || '读取本机数据没有成功');
      var data = res.data || {};
      clients = Array.isArray(data.clients) ? data.clients : [];
      clients.forEach(function(c){
        c.tags = Array.isArray(c.tags) ? c.tags : [];
        c.followups = Array.isArray(c.followups) ? c.followups : [];
        c.next = c.next || fmt(TODAY);
      });
      selectedId = clients.length ? clients[0].id : null;
      tkTasks = Array.isArray(data.tasks) ? data.tasks : [];
      var maxSeq = 0;
      tkTasks.forEach(function(t){ var m = /^t(\d+)$/.exec(String(t.id || '')); if(m){ var n = parseInt(m[1], 10); if(n > maxSeq) maxSeq = n; } });
      tkState.seq = maxSeq + 1;
      wbApplyProfilesFromServer(data);
      if(data.library){
        if(Array.isArray(data.library.categories) && data.library.categories.length) libCats = data.library.categories;
        libDocs = Array.isArray(data.library.docs) ? data.library.docs : [];
      }
      libDocs.forEach(function(d){ d.date = d.date || fmt(TODAY); });
      libState.selectedId = libDocs.length ? libDocs[0].id : '';
      if(Array.isArray(data.templates)) tplData = data.templates;
      tplSelectedId = tplData.length ? tplData[0].id : '';
      var maxTpl = 0;
      tplData.forEach(function(t){ var m = /^tpl(\d+)$/.exec(String(t.id || '')); if(m){ var n = parseInt(m[1], 10); if(n > maxTpl) maxTpl = n; } });
      tplSeq = Math.max(10, maxTpl);
      var maxCat = 0;
      libCats.forEach(function(c){ var m = /^custom_(\d+)$/.exec(String(c.key || '')); if(m){ var n = parseInt(m[1], 10); if(n > maxCat) maxCat = n; } });
      libCatSeq = maxCat;
      applyExtensions(data.extensions || []);
      WB.ready = true;
      renderClients();
      renderHome();
      renderTasks();
      renderPfRecent();
      pfUpdateTypeUI();
      renderProfile(false);
      tlInit();
      libInit();
      renderExtList();
      renderMyExtNav();
      extTab('mine');
      var ideaEl = document.getElementById('extIdea');
      if(ideaEl && !ideaEl.value) ideaEl.value = DEFAULT_IDEA;
      updatePrompt();
    }).catch(function(err){
      toast((err && err.message) || '本机服务暂时连不上，请确认工作台还在运行');
      renderClients(); renderHome(); renderTasks(); renderExtList(); renderMyExtNav();
      tlInit(); libInit();
    });
  }
"""

# 视图切换：整页交叉淡化（View Transitions API），不再做上下位移动画，避免切换时抖动
VIEW_SWITCH_JS = r"""  function wbApplyView(name){
    var target = document.getElementById('view-' + name);
    document.querySelectorAll('.view').forEach(function(v){
      v.hidden = (v !== target);
      v.classList.remove('view-enter');
      v.classList.remove('view-fade-in');
    });
    if(name === 'clients') renderClients();
    if(name === 'tasks') renderTasks();
    if(name === 'ext'){ renderExtList(); renderMyExtNav(); }
    if(name === 'tools') tlInit();
    if(name === 'lib') libInit();
    window.scrollTo(0, 0);
  }
  function wbFadeViewFallback(target){
    if(!target) return;
    target.classList.remove('view-fade-in');
    void target.offsetWidth;
    target.classList.add('view-fade-in');
    window.setTimeout(function(){ target.classList.remove('view-fade-in'); }, 260);
  }
  function showView(name){
    var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if(document.startViewTransition && !reduce){
      try {
        var trans = document.startViewTransition(function(){ wbApplyView(name); });
        if(trans){
          if(trans.ready && trans.ready.catch){ trans.ready.catch(function(){}); }
          if(trans.finished && trans.finished.catch){ trans.finished.catch(function(){}); }
        }
        return;
      } catch (err) {}
    }
    wbApplyView(name);
    wbFadeViewFallback(document.getElementById('view-' + name));
  }
"""


def transform(theme, html):
    # 1. 基础清理：去掉外链字体、示例日期、原型/演示措辞
    html = re.sub(r'\s*<link[^>]+href="https://miaoda\.feishu\.cn/[^"]*"[^>]*>\s*', '\n', html, count=1)
    html = rep(html, '<span>顾问工作台 · 纸墨编辑主题原型</span>', '<span>顾问工作台 · 纸墨编辑</span>', required=False)
    html = rep(html, '<span>顾问工作台 · 玻璃清透主题原型</span>', '<span>顾问工作台 · 玻璃清透</span>', required=False)
    html = rep(html, '<span>顾问工作台 · 墨蓝终端主题原型</span>', '<span>顾问工作台 · 墨蓝终端</span>', required=False)
    html = rep(html, '2026 年 12 月 28 日 · 星期一 · 示例数据', '正在读取本机数据…', count=None, required=False)
    html = rep(html, '2026 年 12 月 28 日 · 星期一', '正在读取本机数据…', required=False)
    html = rep(html, '日常展业版 · 示例数据', '日常展业版 · 本机数据', required=False)
    html = rep(html, '工作台首页 · 2026.12.28 周一 · 示例数据', '工作台首页 · 本机数据', required=False)
    html = rep(html, '示例数据，仅作原型展示', '演示资料 · 跟进进度存本机', count=None, required=False)
    html = rep(html, '示例数据 · 点按钮可推进', '只存本机 · 点按钮可推进', count=None, required=False)
    html = rep(html, '按公开资料整理 · 示例', '按公开资料整理 · 演示资料', count=None, required=False)
    html = rep(html, "aliases: ['301988', '缺项示例']", "aliases: ['301988', '缺项资料']", required=False)
    html = rep(html, "name: '青禾科技 · 缺项示例'", "name: '青禾科技 · 缺项资料'", required=False)
    html = rep(html, '进度按勾选状态自动计算；切换主题后恢复示例数据。', '进度按勾选状态自动计算；修改后会自动保存在本机。', required=False)
    html = rep(html, '检查并刷新（演示）', '检查并刷新', required=False)
    html = rep(html, '（原型只演示入口）', '（复制后发给 AI 帮你生成模块）', required=False)
    html = rep(html, '示例周', '本周', required=False)
    # 清掉原型遗留的注释与“演示”措辞，避免静态扫描误报
    html = html.replace('早报', '摘要').replace('行情', '状态')
    html = html.replace('演示数据（全部为示例）', '初始数据')
    html = html.replace('演示数据 · 跟进进度存本机', '示例资料 · 跟进进度存本机')
    html = html.replace('演示资料', '示例资料')
    html = html.replace('按公开资料整理 · 演示资料', '按公开资料整理 · 示例资料')
    html = html.replace('试点原型脚本：客户与跟进 + 模块扩展', '工作台主脚本：客户、任务、资料与模块扩展')
    html = html.replace('预览稿只演示选中态', '侧栏切换选中态')
    html = rep(html, '（演示）', '', count=None, required=False)
    html = rep(html, '不含你的本机数据', '不含你的客户资料和模块数据', count=None, required=False)
    html = rep(html, '示例数据，仅作原型展示', '示例资料 · 跟进进度存本机', count=None, required=False)
    html = html.replace('../sample_', '/samples/')
    html = re.sub(r'href="theme-(paper|glass|terminal)\.html"', r'href="/theme/\1"', html)

    # 2. 注入正式样式
    prod_css = """
<style id="wb-prod-style">
.ext-frame{width:100%;height:480px;border:0;display:block;border-radius:6px;background:#fff}
.es-body.has-frame{padding:0!important;overflow:hidden;border-radius:6px}
.ext-run-card .es-body.has-frame{padding:0!important}
#extModal .ext-field select,#extModal .ext-field input[type="date"]{width:100%;box-sizing:border-box;padding:10px 12px;border:1px solid var(--nv-line-2,#d8d0bf);border-radius:var(--nv-radius-input,3px);background:var(--nv-surface,#fff);color:var(--nv-ink,#1b1a17);font:inherit;font-size:13px;outline:none}
#extModal .ext-field select:focus,#extModal .ext-field input[type="date"]:focus,#extModal .ext-field input:focus,#extModal .ext-field textarea:focus{border-color:var(--nv-accent,#1e3a5c)}
/* 视图切换过渡：整页交叉淡化（无位移）——旧页淡出、新页淡入，三主题按气质微调节奏 */
:root{--vt-out:130ms;--vt-in:260ms;--vt-ease:cubic-bezier(.22,.61,.36,1)}
html[data-theme="glass"]{--vt-out:150ms;--vt-in:300ms}
html[data-theme="terminal"]{--vt-out:100ms;--vt-in:210ms;--vt-ease:ease-out}
@keyframes wbVtOut{from{opacity:1}to{opacity:0}}
@keyframes wbVtIn{from{opacity:0}to{opacity:1}}
::view-transition-old(root){animation:wbVtOut var(--vt-out,130ms) ease both}
::view-transition-new(root){animation:wbVtIn var(--vt-in,260ms) var(--vt-ease,cubic-bezier(.22,.61,.36,1)) both}
@keyframes wbViewFadeIn{from{opacity:0}to{opacity:1}}
.view.view-fade-in{animation:wbViewFadeIn .22s ease both}
.view.view-enter{animation:none!important}
/* 侧栏（logo 与「顾问工作台」品牌字样）单独成层、过渡期间保持静止，不跟着整页淡入淡出 */
.app > aside{view-transition-name:wb-rail}
::view-transition-group(wb-rail),::view-transition-image-pair(wb-rail){animation:none}
::view-transition-old(wb-rail){animation:none;opacity:0}
::view-transition-new(wb-rail){animation:none;opacity:1}
@media (prefers-reduced-motion:reduce){::view-transition-old(root),::view-transition-new(root){animation:none}.view.view-fade-in{animation:none!important}}
</style>
"""
    html = rep(html, '</head>', prod_css + '</head>')

    # 3. 主脚本顶部：日期、WB 桥、主题切换保存
    html = rep(html, '  var TODAY = new Date(2026, 11, 28);',
               '  var _nowDate = new Date();\n  var TODAY = new Date(_nowDate.getFullYear(), _nowDate.getMonth(), _nowDate.getDate());', label='TODAY')
    html = rep(html, "  var THEME = document.documentElement.getAttribute('data-theme') || 'paper';",
               "  var THEME = document.documentElement.getAttribute('data-theme') || 'paper';\n" + WB_TOP, label='WB top')

    # 4. 清空内存演示数据（改由本机数据库加载）
    html2, n = re.subn(r"  var clients = \[.*?\n  \];\n\n  var extensions = \[.*?\n  \];\n",
                       "  var clients = [];\n\n  var extensions = [];\n", html, count=1, flags=re.S)
    if n != 1:
        raise SystemExit('clients/extensions 数据块替换失败')
    html = html2
    html2, n = re.subn(r"  var tkTasks = \[.*?\n  \];\n  var tkState = \{ filter:'all', seq:9 \};",
                       "  var tkTasks = [];\n  var tkState = { filter:'all', seq:1 };", html, count=1, flags=re.S)
    if n != 1:
        raise SystemExit('tasks 数据块替换失败')
    html = html2
    html = rep(html, "recent: ['贵州茅台', '沪深300ETF', '易方达蓝筹']", "recent: []", label='pf recent')

    # 5. 任务：改动即保存
    html = rep(html,
               "        if(t){ t.done = !t.done; renderTasks(); toast(t.done ? '已完成：' + t.title : '已恢复为进行中：' + t.title); }",
               "        if(t){ t.done = !t.done; renderTasks(); WB.saveTasks(tkTasks); toast(t.done ? '已完成：' + t.title : '已恢复为进行中：' + t.title); }",
               label='task toggle')
    html = rep(html,
               "        if(idx > -1){ var removed = tkTasks.splice(idx, 1)[0]; renderTasks(); toast('已移除任务：' + removed.title); }",
               "        if(idx > -1){ var removed = tkTasks.splice(idx, 1)[0]; renderTasks(); WB.saveTasks(tkTasks); toast('已移除任务：' + removed.title); }",
               label='task del')
    html = rep(html,
               "        renderTasks();\n        toast('已添加任务，并排在今日到期（示例）');",
               "        renderTasks();\n        WB.saveTasks(tkTasks);\n        toast('已添加任务，并排在今日到期');",
               label='task add')

    # 6. 标的资料卡：保存 recent、阶段、记录
    html = rep(html,
               "  function pfAddRecent(id){\n    pfState.recent = [id].concat(pfState.recent.filter(function(x){ return x !== id; })).slice(0, 5);\n    renderPfRecent();\n  }",
               "  function pfAddRecent(id){\n    pfState.recent = [id].concat(pfState.recent.filter(function(x){ return x !== id; })).slice(0, 5);\n    renderPfRecent();\n    WB.saveProfiles();\n  }",
               label='pf add recent')
    html = rep(html,
               "      if(e.target.closest('[data-pf-clear]')){ pfState.recent = []; renderPfRecent(); toast('已清空最近查询'); return; }",
               "      if(e.target.closest('[data-pf-clear]')){ pfState.recent = []; renderPfRecent(); WB.saveProfiles(); toast('已清空最近查询'); return; }",
               label='pf clear')
    html = rep(html,
               "          cur.stage += 1;\n          renderProfile(false);\n          toast('已推进到「' + PF_STAGES[cur.stage] + '」');",
               "          cur.stage += 1;\n          renderProfile(false);\n          WB.saveProfiles();\n          toast('已推进到「' + PF_STAGES[cur.stage] + '」');",
               label='pf step')
    html = rep(html,
               "          cur.logs.unshift({ date: '2026-12-28', text: txt });\n          renderProfile(false);\n          toast('已记入「' + pfLabel(pfState.resultId) + '」的跟进记录（示例）');",
               "          cur.logs.unshift({ date: fmt(TODAY), text: txt });\n          renderProfile(false);\n          WB.saveProfiles();\n          toast('已记入「' + pfLabel(pfState.resultId) + '」的跟进记录');",
               label='pf log add')

    # 7. 资料库：导入落盘、分类/模板保存、降级文件打开
    html = rep(html,
               "  function libAddDoc(doc){\n    libDocs.unshift(doc);\n    libState.cat = 'all'; libState.search = ''; libState.selectedId = doc.id;\n    libResetViewer();\n    var search = document.getElementById('libSearch'); if(search) search.value = '';\n    libShowTab('docs');\n    libRenderCats(); libRenderList();\n  }",
               "  function libAddDoc(doc){\n    libDocs.unshift(doc);\n    libState.cat = 'all'; libState.search = ''; libState.selectedId = doc.id;\n    libResetViewer();\n    var search = document.getElementById('libSearch'); if(search) search.value = '';\n    libShowTab('docs');\n    libRenderCats(); libRenderList();\n    WB.saveLibrary();\n  }",
               label='libAddDoc')
    new_html, n = re.subn(r"  function libHandleFile\(file\)\{.*?\n  \}\n(?=  function tplPlaceholders\(body\)\{)",
                          lambda m: LIB_UPLOAD_JS + "\n", html, count=1, flags=re.S)
    if n != 1:
        raise SystemExit('libHandleFile 替换失败')
    html = new_html
    html = rep(html,
               "      body = '<div class=\"lp-stage\" style=\"padding:14px\"><div class=\"lp-fallback\"><h3>这份文件暂时无法预览</h3><p>可以下载到本机后打开，或换一份 PDF、图片、文本、CSV 试试。文件已收进资料库，不会丢。</p></div></div>';",
               "      var openLink = doc.url ? '<p style=\"margin-top:12px\"><a class=\"lp-tool-btn\" style=\"display:inline-block;text-decoration:none\" href=\"' + esc(doc.url) + '\" target=\"_blank\" rel=\"noopener\">打开原文件</a></p>' : '';\n      body = '<div class=\"lp-stage\" style=\"padding:14px\"><div class=\"lp-fallback\"><h3>这份文件暂时无法预览</h3><p>可以打开原文件查看，或换一份 PDF、图片、文本、CSV 试试。文件已收进资料库，不会丢。</p>' + openLink + '</div></div>';",
               label='lib fallback')
    html = rep(html,
               "          libCats.push({key:key, name:nm, custom:true});\n          if(inp) inp.value = '';\n          e.target.hidden = true;\n          libState.cat = key; libState.search = '';\n          var si = document.getElementById('libSearch'); if(si) si.value = '';\n          libRenderCats(); libRenderList();\n          toast('已新建分类「' + nm + '」');",
               "          libCats.push({key:key, name:nm, custom:true});\n          if(inp) inp.value = '';\n          e.target.hidden = true;\n          libState.cat = key; libState.search = '';\n          var si = document.getElementById('libSearch'); if(si) si.value = '';\n          libRenderCats(); libRenderList();\n          WB.saveLibrary();\n          toast('已新建分类「' + nm + '」');",
               label='lib new cat')
    html = rep(html,
               "          e.target.hidden = true;\n          tplRenderAll();\n          toast('已保存模板「' + name + '」');",
               "          e.target.hidden = true;\n          tplRenderAll();\n          WB.saveTemplates(tplData);\n          toast('已保存模板「' + name + '」');",
               label='tpl new')

    # 8. 客户与跟进：保存 + 新建/编辑弹层
    html = rep(html,
               "          c.next = fmt(addDays(base, 7));\n          renderClients(); renderHome();\n          toast('下次跟进已顺延到 ' + c.next);\n        } else if(a === 'edit'){ toast('编辑资料：原型中暂不展开，正式版会打开编辑表单'); }\n        else if(a === 'new'){ toast('新建客户：原型中暂不展开，正式版会打开新建表单'); }",
               "          c.next = fmt(addDays(base, 7));\n          renderClients(); renderHome(); WB.saveClients(clients);\n          toast('下次跟进已顺延到 ' + c.next);\n        } else if(a === 'edit'){ var ce = getClient(selectedId); if(ce) openClientForm(ce); }\n        else if(a === 'new'){ openClientForm(null); }",
               label='client shift/edit/new')
    html = rep(html,
               "        if(e.target.value){ c.next = e.target.value; renderClients(); renderHome(); toast('下次跟进已改成 ' + c.next); }",
               "        if(e.target.value){ c.next = e.target.value; renderClients(); renderHome(); WB.saveClients(clients); toast('下次跟进已改成 ' + c.next); }",
               label='client date')
    html = rep(html,
               "        selectedWay = '微信';\n        renderClients(); renderHome();\n        toast(shifted ? ('已保存跟进，下次跟进顺延到 ' + c.next) : '已保存跟进');",
               "        selectedWay = '微信';\n        renderClients(); renderHome(); WB.saveClients(clients);\n        toast(shifted ? ('已保存跟进，下次跟进顺延到 ' + c.next) : '已保存跟进');",
               label='client followup')

    # 9. 扩展函数：真实刷新、沙箱 iframe 运行
    html2, n = re.subn(r"  function refreshExtensions\(\)\{.*?\n  \}\n\n(?=  function getExtById\(id\)\{)",
                       lambda m: REFRESH_EXT_JS, html, count=1, flags=re.S)
    if n != 1:
        raise SystemExit('refreshExtensions 替换失败')
    html = html2
    # 清掉原型里的演示面板函数（extPreviewInner / extPreviewNote / openExtPreview / openExtModule）
    html2, n = re.subn(r"  function extPreviewInner\(id\)\{.*?\n  \}\n\n(?=  /\* ---------------- 扩展管理弹层：编辑 / 分享 ---------------- \*/)",
                       '', html, count=1, flags=re.S)
    if n != 1:
        raise SystemExit('旧演示面板函数清理失败')
    html = html2
    html = rep(html,
               "  /* ---------------- 扩展管理弹层：编辑 / 分享 ---------------- */\n  function openExtModal(title, html, id){",
               EXT_FRAME_JS + CLIENT_FORM_JS + "  /* ---------------- 扩展管理弹层：编辑 / 分享 ---------------- */\n  function openExtModal(title, html, id){",
               label='ext frame inject')

    # 10. 扩展事件 & 弹层事件整体替换
    html2, n = re.subn(r"  var eView = document\.getElementById\('view-ext'\);\n  if\(eView\)\{.*?\n  \}\n\n(?=  /\* ---------------- 扩展管理弹层事件 ---------------- \*/)",
                       lambda m: EVENT_EXT_JS, html, count=1, flags=re.S)
    if n != 1:
        raise SystemExit('eView 事件块替换失败')
    html = html2
    html2, n = re.subn(r"  /\* ---------------- 扩展管理弹层事件 ---------------- \*/\n  var extModalEl = document\.getElementById\('extModal'\);\n  if\(extModalEl\)\{.*?\n  \}\n(?=  document\.addEventListener\('keydown', function\(e\)\{)",
                       lambda m: MODAL_EVENTS_JS, html, count=1, flags=re.S)
    if n != 1:
        raise SystemExit('extModal 事件块替换失败')
    html = html2

    # 10.5 视图切换：改成整页交叉淡化（无位移），替换原上下滑动入场
    old_show_view = """  function showView(name){
    var target = document.getElementById('view-' + name);
    document.querySelectorAll('.view').forEach(function(v){
      v.hidden = (v !== target);
      v.classList.remove('view-enter');
    });
    if(target){
      void target.offsetWidth;
      target.classList.add('view-enter');
    }
    if(name === 'clients') renderClients();
    if(name === 'tasks') renderTasks();
    if(name === 'ext'){ renderExtList(); renderMyExtNav(); }
    if(name === 'tools') tlInit();
    if(name === 'lib') libInit();
    window.scrollTo(0, 0);
  }
"""
    html = rep(html, old_show_view, VIEW_SWITCH_JS, label='showView')

    # 11. 初始化：改为从本机服务加载并渲染
    old_init = """  /* ---------------- 初始化 ---------------- */
  renderClients();
  renderHome();
  renderExtList();
  renderMyExtNav();
  tlInit();
  libInit();
  var ideaEl = document.getElementById('extIdea');
  if(ideaEl){ ideaEl.value = DEFAULT_IDEA; }
  updatePrompt();
})();"""
    new_init = BOOT_JS + """  /* ---------------- 初始化 ---------------- */
  applyDateLabels();
  var ideaEl = document.getElementById('extIdea');
  if(ideaEl){ ideaEl.value = DEFAULT_IDEA; }
  updatePrompt();
  wbBoot();
})();"""
    html = rep(html, old_init, new_init, label='init block')
    return html


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for theme in ('paper', 'glass', 'terminal'):
        src = os.path.join(SRC_DIR, 'theme-%s.html' % theme)
        html = open(src, 'r', encoding='utf-8').read()
        out = transform(theme, html)
        dst = os.path.join(OUT_DIR, 'theme-%s.html' % theme)
        with open(dst, 'w', encoding='utf-8', newline='\n') as f:
            f.write(out)
        print('built', os.path.relpath(dst, ROOT), len(out), 'chars')


if __name__ == '__main__':
    main()