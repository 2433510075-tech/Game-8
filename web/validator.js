/* Bản JS của game/validator.py: dùng cho trang quản trị (admin.html). Cùng quy tắc với bản Python. */
(function (root) {
  var SCENES = ["lobby", "office", "pantry", "meeting", "title"];
  var MOODS = ["neutral", "smile", "angry", "worried"];
  var POS = ["left", "center", "right"];
  var GRADES = ["A", "B", "C", "D"];
  var OPS = [">=", "<=", ">", "<", "=="];
  var MAX_TEXT = 200, MAX_OPTIONS = 4, MAX_STATES = 200000;
  var TYPES = ["line", "choice", "branch", "end"];

  function isInt(v) { return typeof v === "number" && isFinite(v) && Math.floor(v) === v; }
  function isObj(v) { return v !== null && typeof v === "object" && !Array.isArray(v); }
  function has(o, k) { return Object.prototype.hasOwnProperty.call(o, k); }
  function keys(o) { return Object.keys(o || {}); }

  function nextIds(n) {
    if (n.type === "line") return n.next ? [n.next] : [];
    if (n.type === "choice") return (n.options || []).filter(isObj).map(function (o) { return o.next; });
    if (n.type === "branch") return (n.rules || []).filter(isObj).map(function (r) { return r.to; }).concat([n.default]);
    return [];
  }

  function condOk(cond, stats, flags) {
    var f = cond.flags || {}, s = cond.stats || {}, k;
    for (k in f) if (has(f, k) && !!flags[k] !== !!f[k]) return false;
    for (k in s) {
      if (!has(s, k)) continue;
      var op = s[k][0], v = s[k][1], a = stats[k];
      if (!((op === ">=" && a >= v) || (op === "<=" && a <= v) || (op === ">" && a > v) ||
            (op === "<" && a < v) || (op === "==" && a === v))) return false;
    }
    return true;
  }

  /* data: object đọc từ JSON thô (nodes là mảng). Trả về {ok, errors, warnings, info}. */
  function validate(data) {
    var errors = [], warnings = [], info = {};
    function err(m) { errors.push(m); }
    function warn(m) { warnings.push(m); }
    function done() { return { ok: errors.length === 0, errors: errors, warnings: warnings, info: info }; }
    if (!isObj(data)) { err("Kịch bản phải là một object JSON"); return done(); }

    var stats = data.stats === undefined ? { empathy: "Đồng cảm", professionalism: "Chuyên nghiệp", trust: "Tin tưởng" } : data.stats;
    var statStart = data.stat_start === undefined ? 50 : data.stat_start;
    var chars = data.characters || {};
    var list = Array.isArray(data.nodes) ? data.nodes : [];
    ["id", "title", "start"].forEach(function (k) { if (!data[k]) err("Thiếu trường '" + k + "'"); });
    if (!isObj(stats) || !keys(stats).length) { err("'stats' phải là object có ít nhất một chỉ số"); stats = {}; }
    if (!isInt(statStart)) err("'stat_start' phải là số nguyên");
    if (!isObj(chars)) { err("'characters' phải là object"); chars = {}; }
    keys(chars).forEach(function (cid) {
      var c = chars[cid] || {};
      if (!c.name) err("Nhân vật '" + cid + "' thiếu 'name'");
      var col = c.color;
      if (!(Array.isArray(col) && col.length === 3 && col.every(function (x) { return isInt(x) && x >= 0 && x <= 255; })))
        err("Nhân vật '" + cid + "': color phải là [R, G, B] trong 0..255");
    });
    if (!list.length) { err("Kịch bản không có node nào"); return done(); }

    var nodes = {}, order = [];
    list.forEach(function (n) {
      if (!isObj(n) || !n.id) { err("Có node không có 'id'"); return; }
      if (has(nodes, n.id)) { err("Có id node bị trùng"); return; }
      if (typeof n.id !== "string" || !/^[A-Za-z0-9_.:-]{1,64}$/.test(n.id))
        err("id node '" + n.id + "' không hợp lệ: chỉ dùng chữ không dấu, số và _ . : - (tối đa 64 ký tự, không dấu cách)");
      nodes[n.id] = n; order.push(n.id);
    });
    if (data.start && !has(nodes, data.start)) err("Node bắt đầu '" + data.start + "' không tồn tại");
    var statKeys = keys(stats);

    function checkCond(where, cond) {
      if (!isObj(cond)) { err(where + ": điều kiện phải là object"); return; }
      keys(cond).forEach(function (k) { if (k !== "flags" && k !== "stats") err(where + ": điều kiện chỉ nhận 'flags' và 'stats', thấy '" + k + "'"); });
      keys(cond.flags).forEach(function (n) { if (typeof cond.flags[n] !== "boolean") err(where + ": flag '" + n + "' phải là true/false"); });
      keys(cond.stats).forEach(function (n) {
        var v = cond.stats[n];
        if (statKeys.indexOf(n) < 0) err(where + ": chỉ số '" + n + "' không tồn tại");
        else if (!(Array.isArray(v) && v.length === 2 && OPS.indexOf(v[0]) >= 0 && typeof v[1] === "number"))
          err(where + ": điều kiện chỉ số '" + n + "' phải là [toán tử, số], toán tử trong " + OPS.join(" "));
      });
    }
    function checkEffects(where, eff) {
      if (!isObj(eff)) { err(where + ": effects phải là object"); return; }
      keys(eff).forEach(function (k) {
        if (statKeys.indexOf(k) < 0) err(where + ": effects có chỉ số lạ '" + k + "'");
        else if (!isInt(eff[k])) err(where + ": effects['" + k + "'] phải là số nguyên");
        else if (Math.abs(eff[k]) > 30) warn(where + ": effects['" + k + "']=" + eff[k] + " quá lớn (>30)");
      });
    }
    function checkFlags(where, fl) {
      if (!isObj(fl)) { err(where + ": flags phải là object"); return; }
      keys(fl).forEach(function (k) { if (typeof fl[k] !== "boolean") err(where + ": flag '" + k + "' phải là true/false"); });
    }

    order.forEach(function (nid) {
      var n = nodes[nid], t = n.type, w = "node '" + nid + "'";
      if (TYPES.indexOf(t) < 0) { err(w + ": type '" + t + "' không hợp lệ (line/choice/branch/end)"); return; }
      if (t !== "branch") {
        if (n.scene !== undefined && n.scene !== null && SCENES.indexOf(n.scene) < 0)
          warn(w + ": cảnh '" + n.scene + "' lạ (dùng " + SCENES.join("/") + "), sẽ vẽ nền mặc định");
        var nc = n.chars || {};
        keys(nc).forEach(function (cid) {
          if (!has(chars, cid)) err(w + ": nhân vật '" + cid + "' chưa khai báo");
          if (POS.indexOf(nc[cid]) < 0) err(w + ": vị trí '" + nc[cid] + "' không hợp lệ (left/center/right)");
        });
      }
      if (t === "line") {
        if (typeof n.text !== "string" || !n.text.trim()) err(w + ": thiếu 'text'");
        else if (n.text.length > 3 * MAX_TEXT) warn(w + ": thoại " + n.text.length + " ký tự, quá dài cho hộp thoại");
        var sp = n.speaker;
        if (sp !== undefined && sp !== null && sp !== "minh" && !has(chars, sp)) err(w + ": người nói '" + sp + "' chưa khai báo");
        if (n.mood !== undefined && MOODS.indexOf(n.mood) < 0) warn(w + ": mood '" + n.mood + "' lạ (dùng " + MOODS.join("/") + ")");
        if (!n.next) err(w + ": node thoại không có 'next' (node chết)");
        checkEffects(w, n.effects || {}); checkFlags(w, n.flags || {});
      } else if (t === "choice") {
        var opts = n.options;
        if (!n.prompt) warn(w + ": thiếu 'prompt'");
        if (!Array.isArray(opts) || opts.length < 2) { err(w + ": lựa chọn cần ít nhất 2 phương án"); opts = []; }
        else if (opts.length > MAX_OPTIONS) err(w + ": tối đa " + MAX_OPTIONS + " phương án");
        opts.forEach(function (o, i) {
          var ww = w + ", lựa chọn " + (i + 1);
          if (!isObj(o)) { err(ww + ": phải là object"); return; }
          if (typeof o.text !== "string" || !o.text.trim()) err(ww + ": thiếu 'text'");
          else if (o.text.length > MAX_TEXT) warn(ww + ": text dài " + o.text.length + " ký tự (> " + MAX_TEXT + ") có thể tràn khung hiển thị");
          if (!o.feedback) warn(ww + ": thiếu 'feedback' (màn tổng kết sẽ trống)");
          if (!o.next) err(ww + ": thiếu 'next'");
          checkEffects(ww, o.effects || {}); checkFlags(ww, o.flags || {});
        });
      } else if (t === "branch") {
        var rules = n.rules;
        if (!Array.isArray(rules)) { err(w + ": 'rules' phải là danh sách"); rules = []; }
        rules.forEach(function (r, i) {
          if (!isObj(r) || r["if"] === undefined || r.to === undefined) err(w + ", rule " + (i + 1) + ": cần có 'if' và 'to'");
          else checkCond(w + ", rule " + (i + 1), r["if"]);
        });
        if (!n.default) err(w + ": branch thiếu 'default'");
      } else if (t === "end") {
        if (GRADES.indexOf(n.grade) < 0) err(w + ": grade phải là một trong " + GRADES.join("/"));
        if (!n.title) err(w + ": kết thúc thiếu 'title'");
        if (!n.summary) warn(w + ": kết thúc thiếu 'summary'");
      }
    });

    order.forEach(function (nid) {
      if (TYPES.indexOf(nodes[nid].type) < 0) return;
      nextIds(nodes[nid]).forEach(function (t) {
        if (t && !has(nodes, t)) err("node '" + nid + "': trỏ tới '" + t + "' không tồn tại");
      });
    });
    if (errors.length) return done();

    var seen = {}, stack = [data.start];
    while (stack.length) {
      var i = stack.pop();
      if (seen[i]) continue;
      seen[i] = true;
      nextIds(nodes[i]).forEach(function (t) { if (t) stack.push(t); });
    }
    order.forEach(function (nid) { if (!seen[nid]) err("node '" + nid + "' không thể tới được từ node bắt đầu (node chết)"); });
    var rev = {};
    order.forEach(function (nid) { nextIds(nodes[nid]).forEach(function (t) { if (t) (rev[t] = rev[t] || []).push(nid); }); });
    var alive = {};
    stack = order.filter(function (nid) { return nodes[nid].type === "end"; });
    stack.forEach(function (nid) { alive[nid] = true; });
    while (stack.length) {
      var j = stack.pop();
      (rev[j] || []).forEach(function (p) { if (!alive[p]) { alive[p] = true; stack.push(p); } });
    }
    order.forEach(function (nid) { if (seen[nid] && !alive[nid]) err("node '" + nid + "' không dẫn được tới kết thúc nào (ngõ cụt / vòng lặp)"); });
    if (errors.length) return done();

    simulate(data, nodes, order, statKeys, statStart, err, warn, info);
    info.nodes = order.length;
    return done();
  }

  function simulate(data, nodes, order, statKeys, statStart, err, warn, info) {
    var memo = {}, onStack = {}, ruleHits = {}, count = 0, cycle = false;
    function clamp(v) { return Math.max(0, Math.min(100, v)); }
    function enter(nid, st, fl) {
      var n = nodes[nid];
      if (n.type !== "line") return [st, fl];
      var s2 = st.slice(), f2 = Object.assign({}, fl), e = n.effects || {};
      statKeys.forEach(function (k, i) { if (has(e, k)) s2[i] = clamp(s2[i] + e[k]); });
      Object.assign(f2, n.flags || {});
      return [s2, f2];
    }
    function dict(st) { var d = {}; statKeys.forEach(function (k, i) { d[k] = st[i]; }); return d; }
    function settle(nid, st, fl) {
      var guard = 0;
      while (nodes[nid].type === "branch") {
        if (++guard > 50) return null;
        var n = nodes[nid], target = n.default, sd = dict(st);
        for (var i = 0; i < n.rules.length; i++) {
          if (condOk(n.rules[i]["if"], sd, fl)) { ruleHits[nid + "#" + i] = true; target = n.rules[i].to; break; }
        }
        nid = target;
        var r = enter(nid, st, fl); st = r[0]; fl = r[1];
      }
      return [nid, st, fl];
    }
    function walk(nid, st, fl) {
      var s = settle(nid, st, fl);
      if (!s) { cycle = true; return {}; }
      nid = s[0]; st = s[1]; fl = s[2];
      var key = nid + "|" + st.join(",") + "|" + keys(fl).filter(function (k) { return fl[k]; }).sort().join(",");
      if (has(memo, key)) return memo[key];
      if (onStack[key]) { cycle = true; return {}; }
      if (++count > MAX_STATES) throw new Error("overflow");
      onStack[key] = true;
      var n = nodes[nid], res = {};
      if (n.type === "end") res[n.grade] = 1;
      else if (n.type === "line") { var r = enter(n.next, st, fl); res = walk(n.next, r[0], r[1]); }
      else n.options.forEach(function (o) {
        var s2 = st.slice(), f2 = Object.assign({}, fl), e = o.effects || {};
        statKeys.forEach(function (k, i) { if (has(e, k)) s2[i] = clamp(s2[i] + e[k]); });
        Object.assign(f2, o.flags || {});
        var r = enter(o.next, s2, f2), sub = walk(o.next, r[0], r[1]);
        keys(sub).forEach(function (g) { res[g] = (res[g] || 0) + sub[g]; });
      });
      delete onStack[key];
      memo[key] = res;
      return res;
    }
    var st0 = statKeys.map(function () { return statStart; });
    var r0 = enter(data.start, st0, {}), grades;
    try { grades = walk(data.start, r0[0], r0[1]); }
    catch (e) { warn("Kịch bản quá lớn để mô phỏng hết các đường đi"); return; }
    if (cycle) err("Có vòng lặp: người chơi có thể quay lại node đã đi qua mà không thoát được");
    info.grades = grades;
    info.paths = keys(grades).reduce(function (a, g) { return a + grades[g]; }, 0);
    if (keys(grades).length < 2) err("Mỗi tuyến cần ít nhất 2 kết cục khác nhau, hiện đạt được " + keys(grades).length);
    GRADES.forEach(function (g) { if (!has(grades, g)) warn("Không có đường chơi nào đạt kết cục hạng " + g); });
    order.forEach(function (nid) {
      var n = nodes[nid];
      if (n.type === "branch") n.rules.forEach(function (_r, i) {
        if (!ruleHits[nid + "#" + i]) warn("node '" + nid + "': rule " + (i + 1) + " không bao giờ được kích hoạt");
      });
    });
  }

  var api = { validate: validate };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Game8Validator = api;
})(typeof window !== "undefined" ? window : this);
