#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""报价单生成器 - 本地服务"""
import http.server, socketserver, json, os, sqlite3, time, urllib.parse, html

PORT = 8900
CURRENT_PORT = PORT
DB = "/root/workspace/business/quote.db"

def db():
    c = sqlite3.connect(DB, timeout=20)
    c.execute("""CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, spec TEXT DEFAULT '', unit TEXT DEFAULT '个',
        price REAL DEFAULT 0, note TEXT DEFAULT '', updated TEXT,
        UNIQUE(name, spec))""")
    c.execute("""CREATE TABLE IF NOT EXISTS orders(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        no TEXT, quote_id INTEGER, customer TEXT, amount REAL DEFAULT 0,
        deposit REAL DEFAULT 0, status TEXT DEFAULT '待确认',
        note TEXT, created TEXT, updated TEXT,
        express_co TEXT DEFAULT '', express_no TEXT DEFAULT '', done_at TEXT DEFAULT '')""")
    c.execute("""CREATE TABLE IF NOT EXISTS payments(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER, amount REAL, note TEXT, created TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS unit_mem(
        name TEXT PRIMARY KEY, unit TEXT, used TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS recent(
        kind TEXT, ref TEXT, used TEXT, PRIMARY KEY(kind, ref))""")
    c.execute("""CREATE TABLE IF NOT EXISTS customers(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, contact TEXT, phone TEXT, created TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS quotes(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        no TEXT, customer TEXT, company TEXT, contact TEXT, phone TEXT,
        items TEXT, tax REAL, note TEXT, total REAL, created TEXT)""")
    c.commit(); return c

DEFAULT_UNITS = ['mm', 'cm', 'm', '米', '延米', '平方', 'g', 'kg', '吨', '斤', 'mL', 'L', 'ml', '升', '立方', '个', '件', '套', '台', '张', '只', '组', '批', '包', '箱', '卷', '瓶', '桶', '袋', '次', '项', '天']

TEMPLATES = {"simple":"简约","formal":"正式"}

TITLE_STYLE = {
    "simple": "font-size:20px;font-weight:600;letter-spacing:1px;color:#333",
    "formal": "font-size:22px;letter-spacing:2px;color:#111",

}
META_STYLE = {
    "simple": "border-bottom:1px solid #ccc;color:#888;font-size:12px",
    "formal": "border-bottom:2px solid #222;color:#666;font-size:12px",

}
TOTAL_STYLE = {
    "simple": "color:#333",
    "formal": "color:#c5221f",

}

def lan_ip():
    """优先返回 WiFi 的局域网 IP，其次其它非回环地址"""
    import subprocess, re, socket as _s
    try:
        out = subprocess.run(["ip", "-4", "-o", "addr", "show"], capture_output=True, text=True, timeout=3).stdout
        cands = []
        for line in out.splitlines():
            m = re.search(r"\d+:\s+(\S+)\s+inet\s+([\d.]+)/", line)
            if not m: continue
            iface, ip = m.group(1), m.group(2)
            if ip.startswith("127."): continue
            score = 0
            if iface.startswith("wlan"): score = 3
            elif ip.startswith("192.168."): score = 3
            elif ip.startswith("10."): score = 2
            elif ip.startswith("172."): score = 1
            cands.append((score, ip))
        if cands:
            cands.sort(reverse=True)
            return cands[0][1]
    except Exception:
        pass
    try:
        sk = _s.socket(_s.AF_INET, _s.SOCK_DGRAM)
        sk.connect(("8.8.8.8", 80)); ip = sk.getsockname()[0]; sk.close()
        if ip and not ip.startswith("127."): return ip
    except Exception:
        pass
    return "127.0.0.1"

def public_base():
    """对外地址（预留）"""
    u = (get_setting("public_url", "") or "").strip().rstrip("/")
    if u: return u
    return f"http://{lan_ip()}:{PORT}"

def get_template():
    t = get_setting("template", "formal")
    return t if t in TEMPLATES else "formal"

def get_units():
    raw = get_setting("units", "")
    if raw:
        try:
            u = json.loads(raw)
            if isinstance(u, list) and u: return u
        except Exception: pass
    return DEFAULT_UNITS

def set_units(lst):
    set_setting("units", json.dumps(lst, ensure_ascii=False))

def get_setting(k, d=""):
    c = db()
    r = c.execute("select v from settings where k=?", (k,)).fetchone()
    c.close()
    return r[0] if r else d

def set_setting(k, v):
    c = db()
    c.execute("insert into settings(k,v) values(?,?) on conflict(k) do update set v=excluded.v", (k, v))
    c.commit(); c.close()

BACK_HTML = """<div class='backbar'><a class='back' href='javascript:void(0)'
 onclick="if(history.length>1){history.back()}else{location.href='/'}">← 返回</a></div>"""

CSS = """
.backbar{position:sticky;top:0;z-index:150;background:#f4f6f8;padding:6px 0 8px}
.back{display:inline-block;background:#fff;border:1px solid #e3e6ea;color:#333;border-radius:999px;
padding:7px 15px;font-size:13px;text-decoration:none;font-weight:600}
.back:active{background:#eef5ff;border-color:#1a73e8;color:#1a73e8}
*{box-sizing:border-box}
body{margin:0;font:14px/1.6 -apple-system,system-ui,"PingFang SC",sans-serif;background:#f4f6f8;color:#222}
.wrap{max-width:760px;margin:0 auto;padding:16px}
h1{font-size:20px;margin:0 0 14px}
.card{background:#fff;border-radius:12px;padding:14px;margin-bottom:12px;box-shadow:0 1px 3px rgba(0,0,0,.06)}
label{display:block;font-size:12px;color:#666;margin:8px 0 4px}
input,textarea,select{width:100%;padding:9px 10px;border:1px solid #d7dbe0;border-radius:8px;font-size:14px;background:#fff}
textarea{min-height:60px}
button{border:0;border-radius:9px;padding:11px 16px;font-size:15px;font-weight:600;color:#fff;background:#1a73e8}
button.gray{background:#e8eaed;color:#333}
button.small{padding:7px 11px;font-size:13px}
.row{display:flex;gap:8px}.row>*{flex:1}
.item{border:1px solid #eceef1;border-radius:9px;padding:10px;margin-bottom:8px;background:#fbfcfd}
.del{background:#fce8e6;color:#c5221f}
.total{font-size:20px;font-weight:700;color:#1a73e8;text-align:right}
"""

def _old_form(msg=""):
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>报价单</title>
<style>{CSS}</style></head><body><div class='wrap'>{BACK_HTML}
<h1>新建报价单</h1>
<div id='msg'></div>
{f"<div class='card' style='color:#c5221f'>{msg}</div>" if msg else ""}
<form method='post' action='/create'>
<div class='card'>
<label>客户名称 *</label><input name='customer' required placeholder='XX公司 / 张总'>
<div class='row'><div><label>联系人</label><input name='contact' placeholder='张工'></div>
<div><label>电话</label><input name='phone' placeholder='138xxxx'></div></div>
<label>备注</label><textarea name='note' placeholder='交期、付款方式等'>{note_v}</textarea>
</div>
<div class='card'><div style='font-weight:600;margin-bottom:8px'>报价明细</div>
<datalist id='unitlist'>
<!-- 长度 -->
<option value='mm'><option value='cm'><option value='m'><option value='米'><option value='延米'><option value='平方'>
<!-- 重量 -->
<option value='g'><option value='kg'><option value='吨'><option value='斤'>
<!-- 体积 -->
<option value='mL'><option value='L'><option value='ml'><option value='升'><option value='立方'>
<!-- 通用 -->
<option value='个'><option value='件'><option value='套'><option value='台'><option value='张'><option value='只'><option value='组'><option value='批'><option value='包'><option value='箱'><option value='卷'><option value='瓶'><option value='桶'><option value='袋'><option value='次'><option value='项'><option value='天'>
</datalist>
<div id='items'>
<div class='item'>
<label>产品名称</label><input name='pname' list='prodlist' placeholder='输入或选择，自动带出单价' oninput='fill(this)'>
<datalist id='prodlist'>{''.join(f'<option value="{html.escape(r[0])}">' for r in prods)}</datalist>
<div class='row'><div><label>数量</label><input name='qty' type='number' step='any' value='1'></div>
<div><label>单位</label><input name='unit' list='unitlist' placeholder='个/件/kg/mL' value='个'></div>
<div><label>单价(元)</label><input name='price' type='number' step='0.01' value='0'></div></div>
</div></div>
<button type='button' class='gray small' onclick='addItem()'>+ 加一行</button>
<label>税率(%)</label><input name='tax' type='number' step='0.01' value='0'>
</div>
<button type='submit' onclick='return checkForm()'>生成报价单</button>
</form>
<script>
var PRODS={prod_js};
var UNITS={unit_js};
var unitTarget=null;

function pickUnit(btn){{
  unitTarget=btn.closest('.item');
  document.getElementById('m3').classList.add('on');
  document.getElementById('qu').value='';
  renderU();
}}
function close3(){{document.getElementById('m3').classList.remove('on');}}
function renderU(){{
  var q=(document.getElementById('qu').value||'').trim();
  var list=UNITS.filter(function(u){{return !q || u.indexOf(q)>-1;}});
  var box=document.getElementById('lu');
  var html=list.map(function(u){{
    return "<div class='prow' onclick='chooseU(this)' data-u='"+u+"'><div class='n'>"+u+"</div></div>";
  }}).join('');
  if(q && list.indexOf(q)===-1){{
    html = "<div class='prow' onclick='chooseU(this)' data-u='"+q+"'><div class='n'>使用「"+q+"」</div></div>" + html;
  }}
  box.innerHTML=html || "<div style='padding:30px;text-align:center;color:#999'>去「公司设置」添加常用单位</div>";
}}
function chooseU(el){{
  if(unitTarget) unitTarget.querySelector('input[name=unit]').value=el.getAttribute('data-u');
  close3();
}}
function recallUnit(el){{
  var v=el.value.trim(); if(!v) return;
  var item=el.closest('.item');
  var u=item.querySelector('input[name=unit]');
  if(u.value.trim()) return;
  fetch('/api/unit_for?name='+encodeURIComponent(v)).then(function(r){{return r.json()}}).then(function(d){{
    if(d.unit) u.value=d.unit;
  }});
}}
function fill(el){{
  var v=el.value.trim(); if(!v) return;
  var hit=PRODS.filter(function(p){{return p.n===v;}})[0];
  if(!hit) return;
  var item=el.closest('.item');
  var q=item.querySelector('input[name=qty]');
  var u=item.querySelector('input[name=unit]');
  var pr=item.querySelector('input[name=price]');
  if(u) u.value=hit.u||'个';
  if(pr) pr.value=hit.p;
}}
function addItem(){{
 var box=document.getElementById('items');
 var d=box.children[0].cloneNode(true);
 d.querySelectorAll('input').forEach(function(i){{i.value=i.name==='qty'?1:(i.name==='price'?0:'')}});
 box.appendChild(d);
}}
</script>
<div class='card' style='text-align:center'>
<a href='/list' style='color:#1a73e8;text-decoration:none'>查看历史报价单 →</a></div>
</div></body></html>"""


ORDER_CSS = """
.flow{display:flex;gap:6px;overflow-x:auto;padding:4px 0 12px}
.chip{flex:0 0 auto;padding:9px 15px;border-radius:999px;background:#fff;color:#333;font-size:13px;white-space:nowrap;text-decoration:none;border:1px solid #dfe3e8;font-weight:500}
.chip:active{background:#eef5ff;border-color:#1a73e8;color:#1a73e8}
.big{font-size:26px;font-weight:700;color:#c5221f}
.kv{display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid #f2f3f5;font-size:14px}
.kv:last-child{border:0}
.kv span:first-child{color:#888}
"""

PRODUCT_CSS = """
.tb{width:100%;border-collapse:collapse;background:#fff;border-radius:12px;overflow:hidden;font-size:13px}
.tb th{background:#f7f8fa;color:#666;font-weight:600;padding:10px 8px;text-align:left;white-space:nowrap}
.tb td{padding:10px 8px;border-top:1px solid #f0f1f3}
.pill{display:inline-block;background:#eef5ff;color:#1a73e8;border-radius:999px;padding:2px 9px;font-size:11px}
.empty{text-align:center;color:#999;padding:36px 12px}
.tools{display:flex;gap:8px;margin-bottom:12px}
"""

def page_quote(q, back=True, qid=0, tpl=""):
    tpl = tpl or get_template()
    _c = db()
    _o = _c.execute("select id from orders where quote_id=? order by id limit 1", (qid,)).fetchone()
    _c.close()
    order_link = (f"<a class='primary' href='/order/{_o[0]}'>查看订单</a>" if _o
                  else f"{order_link}")
    rows = ""
    for it in q["items"]:
        sub = float(it["qty"] or 0) * float(it["price"] or 0)
        rows += f"<tr><td>{html.escape(it['name'])}</td><td style='text-align:right'>{it['qty']} {it.get('unit','')}</td><td style='text-align:right'>¥{float(it['price']):.2f}</td><td style='text-align:right'>¥{sub:.2f}</td></tr>"
    subtotal = sum(float(i["qty"] or 0)*float(i["price"] or 0) for i in q["items"])
    tax = subtotal * float(q["tax"] or 0)/100
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>报价单 {q['no']}</title>
<style>
body{{margin:0;font:13px/1.7 -apple-system,system-ui,"PingFang SC",sans-serif;background:#f4f6f8;color:#222}}
.sheet{{max-width:760px;margin:16px auto;background:#fff;padding:26px 22px;box-shadow:0 1px 6px rgba(0,0,0,.08)}}
h1{{font-size:22px;margin:0 0 4px;letter-spacing:2px}}
.meta{{display:flex;justify-content:space-between;color:#666;font-size:12px;border-bottom:2px solid #222;padding-bottom:10px;margin-bottom:16px}}
.box{{margin-bottom:14px;line-height:1.9}}
.box b{{display:inline-block;width:64px;color:#666;font-weight:400}}
table{{width:100%;border-collapse:collapse;margin:14px 0}}
th{{background:#f2f4f7;text-align:left;font-weight:600}}
th,td{{padding:9px 10px;border-bottom:1px solid #e7eaee;font-size:13px}}
.sum{{text-align:right;margin-top:10px;line-height:2}}
.sum .big{{font-size:20px;font-weight:700;color:#c5221f}}
.note{{margin-top:18px;padding-top:12px;border-top:1px dashed #ccc;color:#555;font-size:12px;white-space:pre-wrap}}
.bar{{position:sticky;top:0;z-index:99;max-width:760px;margin:0 auto 12px;display:flex;gap:8px;padding:8px;background:#f4f6f8}}
.bar{{position:sticky;top:0;z-index:99;max-width:760px;margin:0 auto 12px;display:flex;gap:6px;padding:8px;background:#f4f6f8;flex-wrap:wrap}}
.bar a{{flex:1;min-width:72px;text-align:center;padding:11px 8px;border-radius:9px;background:#fff;color:#333;text-decoration:none;font-weight:600;font-size:13px;border:1px solid #e3e6ea}}
.bar a.primary{{background:#188038;color:#fff;border:0;flex:1.4;font-size:14px}}
@media print{{body{{background:#fff}}.sheet{{box-shadow:none;margin:0;padding:0}}.bar{{display:none}}}}
</style></head><body>
<div class='bar'>
<a href='javascript:void(0)' onclick="history.length>1?history.back():location.href='/list'" style='flex:0 0 auto;min-width:64px'>← 返回</a>
{order_link}
<a href='/pdf/{qid}'>下载 PDF</a>
<a href='/img/{qid}'>下载图片</a>
<a href='/q/{qid}?tpl=simple'>简约</a><a href='/q/{qid}?tpl=formal'>正式</a>
{f"<a href='/'>返回</a>" if back else ""}</div>
<div class='sheet' data-tpl='{tpl}'>
{("<div style='text-align:center;margin-bottom:8px'>"+("<img src='/logo' style='max-height:60px;margin-bottom:6px'><br>" if q.get("has_logo") else "")+"<div style='font-size:17px;font-weight:700'>"+html.escape(q["company"])+"</div><div style='font-size:12px;color:#888'>"+html.escape(q.get("company_info",""))+"</div></div>") if q.get("company") else ""}
<h1 style='{TITLE_STYLE[tpl]}'>报 价 单</h1>
<div class='meta' style='{META_STYLE[tpl]}'><span>单号：{q['no']}</span><span>日期：{q['created'][:10]}</span></div>
<div class='box'><b>客户</b>{html.escape(q['customer'])}</div>
{'<div class="box"><b>联系人</b>'+html.escape(q['contact'] or '')+'　'+html.escape(q['phone'] or '')+'</div>' if (q['contact'] or q['phone']) else ''}
<table><tr><th>产品 / 项目</th><th style='text-align:right'>数量</th><th style='text-align:right'>单价</th><th style='text-align:right'>小计</th></tr>
{rows}</table>
<div class='sum'>
<div>小计：¥{subtotal:.2f}</div>
{'<div>税额('+str(q['tax'])+'%)：¥'+format(tax,'.2f')+'</div>' if float(q['tax'] or 0)>0 else ''}
<div class='big' style='{TOTAL_STYLE[tpl]}'>合计：¥{subtotal+tax:.2f}</div>
</div>
{'<div class="note">'+html.escape(q['note'])+'</div>' if q['note'] else ''}
</div></body></html>"""

def page_list(rows):
    items = "".join(
        f"<div class='card' style='display:flex;justify-content:space-between;align-items:center'>"
        f"<div><b>{html.escape(r[0])}</b><br><span style='color:#888;font-size:12px'>{html.escape(r[1])} · {r[2]} · ¥{r[3]:.2f}</span></div>"
        f"<a href='/q/{r[4]}' style='color:#1a73e8;text-decoration:none'>查看</a></div>"
        for r in rows)
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>历史报价</title>
<style>{CSS}</style></head><body><div class='wrap'>{BACK_HTML}
<h1>历史报价单</h1>{items or "<div class='card'>还没有报价单</div>"}
<div class='card' style='text-align:center'><a href='/' style='color:#1a73e8'>+ 新建</a></div>
</div></body></html>"""


ORDER_BACK_HTML = """<div class='backbar'><a class='back' href='javascript:void(0)'
 onclick="if(history.length>1){history.back()}else{location.href='/'}">← 返回</a></div>"""

STATUSES = ["待确认","已确认","生产中","已发货","已完成","已取消"]

STATUS_COLOR = {"待确认":"#f29900","已确认":"#1a73e8","生产中":"#8430ce",
                "已发货":"#0b7285","已完成":"#188038","已取消":"#999"}

def page_order(o, items=None, pays=None, paid_msg=""):
    cur = o["status"]
    c_color = STATUS_COLOR.get(cur, "#666")
    steps = "".join(
        f"<a class='chip' href='/order/status/{o['id']}?s={urllib.parse.quote(x)}'>{('✓ ' if x==cur else '')}{x}</a>"
        for x in STATUSES)

    # 明细
    det = ""
    if items:
        rows = ""
        for it in items:
            sub = float(it.get("qty") or 0) * float(it.get("price") or 0)
            rows += (f"<tr><td>{html.escape(str(it.get('name','')))}</td>"
                     f"<td style='text-align:right'>{it.get('qty','')}{html.escape(str(it.get('unit','') or ''))}</td>"
                     f"<td style='text-align:right'>¥{float(it.get('price') or 0):.2f}</td>"
                     f"<td style='text-align:right'>¥{sub:.2f}</td></tr>")
        det = f"<table style='width:100%;border-collapse:collapse;font-size:13px'><tr style='color:#888'><th style='text-align:left;font-weight:500;padding:6px 0'>产品</th><th style='text-align:right;font-weight:500'>数量</th><th style='text-align:right;font-weight:500'>单价</th><th style='text-align:right;font-weight:500'>小计</th></tr>{rows}</table>"

    # 收款记录
    pay_html = ""
    if pays:
        lst = "".join(f"<div class='kv'><span>{p[0]}</span><span>¥{p[1]:.2f} {('· '+html.escape(p[2])) if p[2] else ''}</span></div>" for p in pays)
        pay_html = (f"<div style='margin-top:16px;background:#fafbfc;border-radius:10px;padding:12px'>"
                    f"<div style='font-size:12px;color:#999;margin-bottom:8px'>收款记录（共 {len(pays)} 笔）</div>{lst}</div>")

    # 物流
    exp = ""
    if cur in ("已发货", "已完成"):
        exp = f"""<div class='card'>
<div style='font-weight:600;margin-bottom:8px'>发货信息</div>
<form method='post' action='/order/express/{o['id']}'>
<div class='row'><div><label>快递公司</label><input name='co' value="{html.escape(o.get('express_co','') or '')}" placeholder='顺丰/中通/自提'></div>
<div><label>单号</label><input name='no' value="{html.escape(o.get('express_no','') or '')}" placeholder='SF1234567890'></div></div>
<button style='margin-top:10px;width:100%'>保存物流</button>
</form></div>"""
    elif cur == "待确认":
        exp = "<div class='card' style='color:#888;font-size:13px'>客户确认后，点上方「已确认」进入生产</div>"
    elif cur in ("已确认", "生产中"):
        exp = "<div class='card' style='color:#888;font-size:13px'>生产完成后点「已发货」，再填物流单号</div>"

    done = ""
    if cur == "已完成" and o.get("done_at"):
        done = f"<div class='kv'><span>完成时间</span><span>{o['done_at']}</span></div>"

    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>订单 {o['no']}</title>
<style>{CSS}{ORDER_CSS}</style></head><body><div class='wrap'>{BACK_HTML}
<h1>订单 {o['no']}</h1>
{f"<div class='card' style='background:#e6f4ea;color:#188038;font-weight:600'>✓ 已记录收款 ¥{float(paid_msg):.2f}</div>" if paid_msg else ""}

<div class='card'>
<div style='text-align:center;margin-bottom:14px'>
  <div style='font-size:12px;color:#999;margin-bottom:6px'>当前状态</div>
  <div style='display:inline-block;background:{c_color};color:#fff;font-size:20px;font-weight:700;padding:10px 26px;border-radius:999px'>{cur}</div>
</div>
<div style='font-size:12px;color:#999;margin:4px 0 8px'>点下面切换状态</div>
<div class='flow'>{steps}</div>
<div class='kv'><span>客户</span><b>{html.escape(o['customer'])}</b></div>
<div class='kv'><span>关联报价</span><span>#{o['quote_id'] or '—'}</span></div>
<div class='kv'><span>创建时间</span><span>{o['created']}</span></div>
{done}
</div>

<div class='card'>
<div style='font-weight:600;margin-bottom:10px'>订单明细</div>
{det or "<div style='color:#999;font-size:13px'>没有明细</div>"}
</div>

<div class='card'>
<div style='display:flex;justify-content:space-between;font-size:12px;color:#999;margin-bottom:6px'>
  <span>收款进度</span><span>¥{float(o['deposit'] or 0):.2f} / ¥{float(o['amount'] or 0):.2f}</span></div>
<div style='height:8px;background:#eef0f3;border-radius:4px;overflow:hidden;margin-bottom:14px'>
  <div style='height:100%;width:{min(100, (float(o['deposit'] or 0)/float(o['amount'] or 1)*100) if float(o['amount'] or 0) else 0):.0f}%;background:#188038'></div>
</div>
<div class='kv'><span>订单金额</span><span>¥{float(o['amount'] or 0):.2f}</span></div>
<div class='kv'><span>已收</span><span style='color:#188038'>¥{float(o['deposit'] or 0):.2f}</span></div>
<div class='kv'><span>还差</span><div class='big'>¥{float(o['amount'] or 0)-float(o['deposit'] or 0):.2f}</div></div>
<form method='post' action='/order/deposit/{o['id']}' style='margin-top:16px'>
<div style='font-size:15px;font-weight:700;margin-bottom:10px'>登记收款</div>
<input name='amount' type='number' step='0.01' inputmode='decimal' placeholder='输入金额，例如 500'
 style='height:54px;font-size:20px;font-weight:700;text-align:center;border:2px solid #d7dbe0'>
<input name='note' placeholder='备注：定金 / 尾款（可不填）'
 style='height:46px;font-size:15px;margin-top:10px'>
<button style='height:54px;font-size:18px;margin-top:12px;width:100%'>记录这笔款</button>
</form>
{pay_html}
</div>

{exp}

<div class='card'>
<div style='font-size:12px;color:#999;margin-bottom:6px'>备注</div>
<div style='font-size:13px;white-space:pre-wrap'>{html.escape(o['note'] or '（无）')}</div>
</div>

<div style='display:flex;gap:8px'>
<a href='/orders' style='flex:1;text-align:center;background:#e8eaed;color:#333;padding:11px;border-radius:9px;text-decoration:none;font-weight:600'>全部订单</a>
<a href='/q/{o['quote_id'] or ''}' style='flex:1;text-align:center;background:#1a73e8;color:#fff;padding:11px;border-radius:9px;text-decoration:none;font-weight:600'>看报价</a>
</div>
</div></body></html>"""

def page_customers():
    c = db()
    rows = c.execute("""
        select q.customer, count(*) as n, sum(q.total) as amt, max(q.created) as last,
               (select contact from quotes where customer=q.customer and contact!='' order by id desc limit 1) as ct,
               (select phone from quotes where customer=q.customer and phone!='' order by id desc limit 1) as ph
        from quotes q group by q.customer order by last desc limit 200""").fetchall()
    c.close()
    cards = ""
    total_amt = sum((r[2] or 0) for r in rows)
    for name, n, amt, last, ct, ph in rows:
        cards += (f"<a href='/customer/{urllib.parse.quote(name)}' style='text-decoration:none;color:inherit'>"
                  f"<div class='card' style='margin-bottom:8px'>"
                  f"<div style='display:flex;justify-content:space-between;align-items:flex-start'>"
                  f"<div style='min-width:0'>"
                  f"<div style='font-weight:700;font-size:15px'>{html.escape(name or '(未填客户)')}</div>"
                  f"<div style='font-size:12px;color:#999;margin-top:3px'>{html.escape(ct or '')} {html.escape(ph or '')}</div>"
                  f"<div style='font-size:12px;color:#999;margin-top:2px'>{(last or '')[:10]} · 报价 {n} 次</div>"
                  f"</div>"
                  f"<div style='text-align:right;white-space:nowrap'>"
                  f"<div style='font-weight:700;color:#1a73e8'>¥{(amt or 0):.2f}</div>"
                  f"<div style='font-size:11px;color:#bbb'>累计</div></div>"
                  f"</div></div></a>")
    if not rows:
        cards = "<div class='card' style='text-align:center;color:#999;padding:40px'>还没有客户<br><span style='font-size:12px'>开一张报价单就会自动记录</span></div>"
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>客户</title>
<style>{CSS}</style></head><body><div class='wrap'>{BACK_HTML}
<h1>客户 <span style='font-size:13px;color:#888;font-weight:400'>共 {len(rows)} 个</span></h1>
<div class='card' style='display:flex;justify-content:space-between;align-items:center'>
<div><div style='font-size:11px;color:#999'>累计报价金额</div>
<div style='font-size:22px;font-weight:700;color:#1a73e8'>¥{total_amt:.2f}</div></div>
<a href='/' style='background:#1a73e8;color:#fff;padding:10px 16px;border-radius:9px;text-decoration:none;font-weight:600;font-size:14px'>+ 新报价</a>
</div>
{cards}
</div></body></html>"""

def page_customer(name):
    c = db()
    rows = c.execute("select id,no,created,total from quotes where customer=? order by id desc limit 100", (name,)).fetchall()
    o = c.execute("select id from orders where customer=? order by id desc limit 20", (name,)).fetchall()
    c.close()
    amt = sum((r[3] or 0) for r in rows)
    lst = "".join(
        f"<a href='/q/{r[0]}' style='text-decoration:none;color:inherit'><div class='card' style='margin-bottom:8px;display:flex;justify-content:space-between'>"
        f"<div><b>{r[1]}</b><div style='font-size:12px;color:#999;margin-top:3px'>{(r[2] or '')[:10]}</div></div>"
        f"<div style='font-weight:700'>¥{(r[3] or 0):.2f}</div></div></a>" for r in rows)
    orders = "".join(f"<a href='/order/{x[0]}' style='color:#1a73e8;text-decoration:none;margin-right:12px'>订单#{x[0]}</a>" for x in o)
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>{html.escape(name)}</title>
<style>{CSS}</style></head><body><div class='wrap'>{BACK_HTML}
<h1 style='font-size:18px'>{html.escape(name)}</h1>
<div class='card' style='display:flex;justify-content:space-between'>
<div><div style='font-size:11px;color:#999'>累计报价</div><div style='font-size:20px;font-weight:700;color:#1a73e8'>¥{amt:.2f}</div></div>
<div style='text-align:right'><div style='font-size:11px;color:#999'>报价单</div><div style='font-size:20px;font-weight:700'>{len(rows)}</div></div>
</div>
{'<div class="card">关联订单：'+orders+'</div>' if orders else ''}
<div style='font-size:12px;color:#999;margin:10px 0 6px'>历史报价</div>
{lst or "<div class='card' style='text-align:center;color:#999'>暂无</div>"}
<div class='card' style='text-align:center'><a href='/' style='color:#1a73e8;text-decoration:none'>+ 给他新建报价</a></div>
</div></body></html>"""

def page_money():
    c = db()
    pays = c.execute("""select p.created,p.amount,p.note,o.no,o.customer,o.id
                        from payments p left join orders o on o.id=p.order_id
                        order by p.id desc limit 200""").fetchall()
    total = c.execute("select coalesce(sum(amount),0) from payments").fetchone()[0]
    today = time.strftime("%Y-%m-%d")
    tdy = c.execute("select coalesce(sum(amount),0) from payments where created like ?", (today+"%",)).fetchone()[0]
    unrecv = c.execute("select coalesce(sum(amount-deposit),0) from orders where status!='已取消'").fetchone()[0]
    c.close()
    rows = ""
    for p_ in pays:
        rows += (f"<tr><td>{p_[0][5:16]}</td><td>{html.escape(p_[3] or '—')}</td>"
                 f"<td>{html.escape(p_[4] or '—')}</td>"
                 f"<td style='text-align:right;font-weight:600;color:#188038'>¥{p_[1]:.2f}</td>"
                 f"<td style='color:#999;font-size:12px'>{html.escape(p_[2] or '')}</td></tr>")
    if not pays:
        rows = "<tr><td colspan='5' style='text-align:center;color:#999;padding:30px'>还没有收款记录<br><span style='font-size:12px'>去订单里点「记录这笔款」</span></td></tr>"
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>收款流水</title>
<style>{CSS}{PRODUCT_CSS}</style></head><body><div class='wrap'>{BACK_HTML}
<h1>收款流水</h1>
<div class='card' style='display:flex;gap:10px;text-align:center'>
<div style='flex:1'><div style='font-size:11px;color:#999'>累计收款</div>
<div style='font-size:20px;font-weight:700;color:#188038'>¥{total:.2f}</div></div>
<div style='flex:1'><div style='font-size:11px;color:#999'>今日收款</div>
<div style='font-size:20px;font-weight:700'>¥{tdy:.2f}</div></div>
<div style='flex:1'><div style='font-size:11px;color:#999'>待收</div>
<div style='font-size:20px;font-weight:700;color:#c5221f'>¥{unrecv:.2f}</div></div>
</div>
<table class='tb'>
<tr><th>时间</th><th>订单</th><th>客户</th><th style='text-align:right'>金额</th><th>备注</th></tr>
{rows}</table>
<div class='card' style='display:flex;justify-content:space-around;margin-top:12px'>
<a href='/orders' style='color:#1a73e8;text-decoration:none'>订单</a>
<a href='/' style='color:#1a73e8;text-decoration:none'>新建报价</a>
</div>
</div></body></html>"""

def page_orders(rows):
    body = ""
    for r in rows:
        oid, no, cust, amt, dep, st, created = r
        color = {"已完成":"#188038","已取消":"#999","已发货":"#1a73e8","生产中":"#f29900"}.get(st, "#666")
        body += (f"<a href='/order/{oid}' style='text-decoration:none;color:inherit'>"
                 f"<div class='card' style='margin-bottom:8px'>"
                 f"<div style='display:flex;justify-content:space-between;align-items:center'>"
                 f"<div><b>{html.escape(cust)}</b><div style='font-size:12px;color:#999;margin-top:3px'>{no} · {created[:10]}</div></div>"
                 f"<div style='text-align:right'><div style='font-weight:700'>¥{amt:.2f}</div>"
                 f"<div style='font-size:12px;color:{color}'>{st}</div></div></div></div></a>")
    if not rows: body = "<div class='card' style='text-align:center;color:#999;padding:40px'>还没有订单<br><span style='font-size:12px'>在报价单页面点「转订单」</span></div>"
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>订单</title>
<style>{CSS}{ORDER_CSS}</style></head><body><div class='wrap'>{BACK_HTML}
<h1>订单</h1>{body}
<div class='card' style='display:flex;justify-content:space-around'>
<a href='/money' style='color:#1a73e8;text-decoration:none'>💰 收款流水</a>
<a href='/' style='color:#1a73e8;text-decoration:none'>新建报价</a>
<a href='/list' style='color:#1a73e8;text-decoration:none'>历史报价</a>
</div></div></body></html>"""

PRODUCT_BACK_HTML = """<div class='backbar'><a class='back' href='javascript:void(0)'
 onclick="if(history.length>1){history.back()}else{location.href='/'}">← 返回</a></div>"""

def import_products(path):
    try:
        import openpyxl
    except Exception as e:
        return 0, 0, 0, "没装 openpyxl：" + str(e)
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as e:
        return 0, 0, 0, "文件打不开：" + str(e)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if not rows: return 0, 0, 0, "表是空的"
    hdr = [str(c or "").strip() for c in rows[0]]
    def find(*keys):
        for i, h in enumerate(hdr):
            for k in keys:
                if k in h: return i
        return -1
    i_name = find("产品", "名称", "品名", "物料")
    i_spec = find("规格", "型号", "尺寸")
    i_unit = find("单位")
    i_price = find("单价", "价格", "含税价")
    i_note = find("备注", "说明")
    if i_name < 0 or i_price < 0:
        return 0, 0, 0, f"表头没认出来。第一行需要含「产品名称」和「单价」，现在是：{hdr[:6]}"
    c = db(); new = upd = skip = 0
    now = time.strftime("%Y-%m-%d %H:%M")
    for r in rows[1:]:
        if not r or i_name >= len(r): continue
        name = str(r[i_name] or "").strip()
        if not name: skip += 1; continue
        spec = str(r[i_spec] or "").strip() if 0 <= i_spec < len(r) else ""
        unit = str(r[i_unit] or "").strip() if 0 <= i_unit < len(r) else ""
        note = str(r[i_note] or "").strip() if 0 <= i_note < len(r) else ""
        try:
            price = float(str(r[i_price] or 0).replace("¥","").replace(",","").strip() or 0)
        except Exception:
            skip += 1; continue
        cur = c.execute("select id from products where name=? and spec=?", (name, spec)).fetchone()
        if cur:
            c.execute("update products set unit=?,price=?,note=?,updated=? where id=?",
                      (unit, price, note, now, cur[0])); upd += 1
        else:
            c.execute("insert into products(name,spec,unit,price,note,updated) values(?,?,?,?,?,?)",
                      (name, spec, unit, price, note, now)); new += 1
    c.commit(); c.close()
    return new, upd, skip, ""

def page_products(msg="", err=""):
    c = db()
    rows = c.execute("select id,name,spec,unit,price,note,updated from products order by id desc limit 500").fetchall()
    total = len(rows)
    c.close()
    body = ""
    for r in rows:
        spec = f"<span class='pill'>{html.escape(r[2])}</span>" if r[2] else ""
        unit = f"<span style='color:#888'>{html.escape(r[3])}</span>" if r[3] else "<span style='color:#ccc'>—</span>"
        body += (f"<tr><td><b>{html.escape(r[1])}</b> {spec}</td>"
                 f"<td>{unit}</td><td style='text-align:right;font-weight:600'>¥{r[4]:.2f}</td>"
                 f"<td style='text-align:right'><a href='/product/del/{r[0]}' style='color:#c5221f;font-size:12px'>删</a></td></tr>")
    if not rows:
        body = "<tr><td colspan='4' class='empty'>还没有产品，先上传 Excel</td></tr>"
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>价目表</title>
<style>{CSS}{PRODUCT_CSS}</style></head><body><div class='wrap'>{BACK_HTML}
<h1>价目表 <span style='font-size:13px;color:#888;font-weight:400'>共 {total} 个</span></h1>
{f"<div class='card' style='color:#188038'>{msg}</div>" if msg else ""}
{f"<div class='card' style='color:#c5221f'>{err}</div>" if err else ""}
<form method='post' action='/products/upload' enctype='multipart/form-data'>
<div class='card'>
<div style='font-weight:600;margin-bottom:6px'>上传 Excel</div>
<div style='font-size:12px;color:#888;line-height:1.7;margin-bottom:10px'>
第一行表头需要包含：<b>产品名称</b>、<b>单价</b><br>可选列：规格、单位、备注<br>同名同规格自动更新价格
</div>
<input type='file' name='file' accept='.xlsx,.xlsm' required>
<button style='margin-top:10px;width:100%'>导入</button>
</div></form>
<div class='tools'>
<a href='/products/export' style='flex:1;text-align:center;background:#e8eaed;color:#333;padding:10px;border-radius:9px;text-decoration:none;font-weight:600;font-size:14px'>导出</a>
<a href='/' style='flex:1;text-align:center;background:#1a73e8;color:#fff;padding:10px;border-radius:9px;text-decoration:none;font-weight:600;font-size:14px'>去报价</a>
</div>
<table class='tb'><tr><th>产品</th><th>单位</th><th style='text-align:right'>单价</th><th></th></tr>{body}</table>
</div></body></html>"""

def page_settings(msg=""):
    logo = get_setting("logo")
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>公司设置</title>
<style>{CSS}</style></head><body><div class='wrap'>{BACK_HTML}
<h1>公司信息</h1>
{f"<div class='card' style='color:#188038'>{msg}</div>" if msg else ""}
<form method='post' action='/save' enctype='multipart/form-data'>
<div class='card'>
<label>公司名称</label><input name='company' value='{html.escape(get_setting('company'))}' placeholder='深圳市XX科技有限公司'>
<label>联系方式（电话/地址/开户行，可多行）</label>
<textarea name='company_info' placeholder='电话：0755-12345678&#10;地址：深圳市宝安区XX路XX号&#10;开户行：XX银行 XX支行 6222XXXX'>{html.escape(get_setting('company_info'))}</textarea>
</div>
<div class='card'>
<div style='font-weight:600;margin-bottom:6px'>公司 Logo</div>
{f"<img src='/logo?t={int(time.time())}' style='max-height:70px;border:1px solid #eee;border-radius:8px;padding:6px;background:#fff'>" if logo else "<div style='color:#888;font-size:13px'>还没上传</div>"}
<label>上传/替换 Logo（PNG/JPG）</label>
<input type='file' name='logo' accept='image/*'>
</div>
<button type='submit'>保存公司信息</button>
</form>


<form method='post' action='/save_template'>
<div class='card'>
<div style='font-weight:600;margin-bottom:8px'>默认报价单模板</div>
<select name='tpl'>
{''.join(f'<option value="{k}" {"selected" if get_template()==k else ""}>{v}</option>' for k,v in TEMPLATES.items())}
</select>
<div style='font-size:12px;color:#888;margin-top:6px'>也可在报价单页面临时切换，不会改这里</div>
<button style='margin-top:10px;width:100%'>保存模板</button>
</div>
</form>

<form method='post' action='/save_units'>
<div class='card'>
<div style='font-weight:600;margin-bottom:6px'>常用单位</div>
<div style='font-size:12px;color:#888;line-height:1.7;margin-bottom:8px'>
一行一个，或逗号分隔。排在前面的更靠前显示
</div>
<textarea name='units' style='min-height:150px;font-family:monospace'>{chr(10).join(get_units())}</textarea>
<button style='margin-top:10px;width:100%'>保存单位</button>
</div>
</form>

<div class='card' style='text-align:center'><a href='/' style='color:#1a73e8'>← 返回报价单</a></div>
</div></body></html>"""

def page_form2(msg="", keep=None):
    keep = keep or {}
    cust_v = html.escape(keep.get("customer", "") or "")
    contact_v = html.escape(keep.get("contact", "") or "")
    phone_v = html.escape(keep.get("phone", "") or "")
    note_v = html.escape(keep.get("note", "") or "")
    tax_v = html.escape(str(keep.get("tax", "") or ""))
    kitems = keep.get("items") or [{"name": "", "qty": "", "price": "", "unit": ""}]
    c = db()
    custs = [r[0] for r in c.execute("select name from customers order by id desc limit 30").fetchall()]
    prods = c.execute("select name,spec,unit,price from products order by id limit 500").fetchall()
    c.close()
    prod_js = json.dumps([{"n": r[0], "s": r[1] or "", "u": r[2] or "", "p": r[3]} for r in prods], ensure_ascii=False)
    unit_js = json.dumps(get_units(), ensure_ascii=False)

    def row_html(it, first=False):
        n = html.escape(str(it.get("name") or ""))
        q = html.escape(str(it.get("qty") or ""))
        u = html.escape(str(it.get("unit") or ""))
        pv = html.escape(str(it.get("price") or ""))
        picked = html.escape(str(it.get("name") or ""))
        return (f"<div class='item' data-picked=\"{picked}\">"
                f"<label>产品名称</label>"
                f"<div class='pick'><input name='pname' value=\"{n}\" placeholder='输入产品或从价目表选' autocomplete='off' onblur='recallUnit(this)'>"
                f"<button type='button' onclick='pickProduct(this)'>选择</button></div>"
                f"<div class='row'>"
                f"<div><label>数量</label><input name='qty' type='number' step='any' value=\"{q}\" placeholder='0' autocomplete='off'></div>"
                f"<div><label>单位</label><div style='display:flex;gap:5px'>"
                f"<input name='unit' value=\"{u}\" placeholder='单位' autocomplete='off' style='min-width:0'>"
                f"<button type='button' onclick='pickUnit(this)' class='ubtn'>选</button></div></div>"
                f"<div><label>单价(元)</label><input name='price' type='number' step='0.01' value=\"{pv}\" placeholder='0.00' autocomplete='off'></div>"
                f"</div></div>")
    rows_html = "".join(row_html(it, i == 0) for i, it in enumerate(kitems))
    cust_js = json.dumps(custs, ensure_ascii=False)

    extra_css = """
.err{border-color:#d93025!important;background:#fff5f5!important;animation:shake .3s}
@keyframes shake{0%,100%{transform:translateX(0)}25%{transform:translateX(-4px)}75%{transform:translateX(4px)}}
#msg{display:none;background:#fce8e6;color:#c5221f;border-radius:9px;padding:11px 13px;font-size:13px;margin-bottom:10px;font-weight:600}
.pick{display:flex;gap:8px}
.pick input{flex:1}
.pick button{flex:0 0 auto;padding:9px 14px;background:#eef5ff;color:#1a73e8;border:1px solid #d6e4ff;border-radius:8px;font-size:13px;font-weight:600}
.navbtn{display:block;text-align:center;background:#fff;border:1px solid #e3e6ea;border-radius:12px;
padding:16px 8px;color:#1a73e8;text-decoration:none;font-weight:600;font-size:15px}
.navbtn:active{background:#eef5ff;border-color:#1a73e8}
.ubtn{padding:9px 12px!important;background:#f2f4f7!important;color:#444!important;border:1px solid #e3e6ea!important}
.modal{position:fixed;inset:0;background:rgba(0,0,0,.45);display:none;z-index:200;align-items:flex-end;justify-content:center}
.modal.on{display:flex}
.sheet{background:#fff;width:100%;max-width:760px;max-height:78vh;border-radius:16px 16px 0 0;display:flex;flex-direction:column;overflow:hidden}
.sheet h3{margin:0;padding:14px 16px;font-size:15px;border-bottom:1px solid #eef0f3;display:flex;justify-content:space-between;align-items:center}
.sheet h3 span{color:#1a73e8;font-size:13px;font-weight:400}
.sheet .sw{padding:10px 16px;border-bottom:1px solid #f2f3f5}
.sheet .sw input{background:#f5f6f8;border:0}
.plist{overflow:auto;flex:1}
.prow{display:flex;justify-content:space-between;align-items:center;padding:12px 16px;border-bottom:1px solid #f4f5f7}
.prow:active{background:#f7f9fc}
.prow .n{font-size:14px;font-weight:600}
.prow .s{font-size:11px;color:#999;margin-top:2px}
.prow .pr{color:#1a73e8;font-weight:700;font-size:14px;white-space:nowrap}
.unitbar{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
.unitbar b{font-weight:600;background:#f2f4f7;color:#444;border-radius:6px;padding:4px 9px;font-size:12px}
.unitbar b:active{background:#e6efff;color:#1a73e8}
"""

    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1,maximum-scale=1'><title>新建报价单</title>
<style>{CSS}{extra_css}</style></head><body><div class='wrap'>
<h1>新建报价单</h1>
<div id='msg'></div>
{f"<div class='card' style='color:#c5221f'>{msg}</div>" if msg else ""}
<form method='post' action='/create' id='qf'>
<div class='card'>
<label>客户名称</label>
<div class='pick'>
<input name='customer' value="{cust_v}" placeholder='公司名或联系人' autocomplete='off'>
<button type='button' onclick='pickCustomer()'>选择</button>
</div>
<div class='row'><div><label>联系人</label><input name='contact' value="{contact_v}" placeholder='张工' autocomplete='off'></div>
<div><label>电话</label><input name='phone' value="{phone_v}" placeholder='11 位手机号，可不填' autocomplete='off' inputmode='numeric' maxlength='11'></div></div>
<label>备注</label><textarea name='note' placeholder='交期、付款方式等'>{note_v}</textarea>
</div>

<div class='card'>
<div style='font-weight:600;margin-bottom:10px'>报价明细</div>
<div id='items'>{rows_html}</div>
<button type='button' class='gray small' onclick='addItem()'>+ 加一行</button>
<label>税率(%)</label><input name='tax' type='number' step='0.01' value="{tax_v}" placeholder='不填则不计税' autocomplete='off'>
</div>
<button type='submit' onclick='return checkForm()'>生成报价单</button>
</form>

<div style='display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:6px'>
<a href='/list' class='navbtn'>历史报价</a>
<a href='/customers' class='navbtn'>客户</a>
<a href='/products' class='navbtn'>价目表</a>
<a href='/settings' class='navbtn'>设置</a>
</div></div>

<div class='modal' id='m1' onclick="if(event.target.id==='m1')close1()">
  <div class='sheet'>
    <h3>选择产品 <span onclick='close1()'>关闭</span></h3>
    <div class='sw'><input id='q1' placeholder='搜索产品名' oninput='render1()'></div>
    <div class='plist' id='l1'></div>
  </div>
</div>

<div class='modal' id='m3' onclick="if(event.target.id==='m3')close3()">
  <div class='sheet'>
    <h3>选择单位 <span onclick='close3()'>关闭</span></h3>
    <div class='sw'><input id='qu' placeholder='搜索或直接填新的单位' oninput='renderU()'></div>
    <div class='plist' id='lu'></div>
  </div>
</div>

<div class='modal' id='m2' onclick="if(event.target.id==='m2')close2()">
  <div class='sheet'>
    <h3>选择客户 <span onclick='close2()'>关闭</span></h3>
    <div class='plist' id='l2'></div>
  </div>
</div>

<script>
var PRODS={prod_js};
var UNITS={unit_js};
var unitTarget=null;

function pickUnit(btn){{
  unitTarget=btn.closest('.item');
  document.getElementById('m3').classList.add('on');
  document.getElementById('qu').value='';
  renderU();
}}
function close3(){{document.getElementById('m3').classList.remove('on');}}
function renderU(){{
  var q=(document.getElementById('qu').value||'').trim();
  var list=UNITS.filter(function(u){{return !q || u.indexOf(q)>-1;}});
  var box=document.getElementById('lu');
  var html=list.map(function(u){{
    return "<div class='prow' onclick='chooseU(this)' data-u='"+u+"'><div class='n'>"+u+"</div></div>";
  }}).join('');
  if(q && list.indexOf(q)===-1){{
    html = "<div class='prow' onclick='chooseU(this)' data-u='"+q+"'><div class='n'>使用「"+q+"」</div></div>" + html;
  }}
  box.innerHTML=html || "<div style='padding:30px;text-align:center;color:#999'>去「公司设置」添加常用单位</div>";
}}
function chooseU(el){{
  if(unitTarget) unitTarget.querySelector('input[name=unit]').value=el.getAttribute('data-u');
  close3();
}}
function recallUnit(el){{
  var v=el.value.trim(); if(!v) return;
  var item=el.closest('.item');
  var u=item.querySelector('input[name=unit]');
  if(u.value.trim()) return;
  fetch('/api/unit_for?name='+encodeURIComponent(v)).then(function(r){{return r.json()}}).then(function(d){{
    if(d.unit) u.value=d.unit;
  }});
}}
var CUSTS={cust_js};
var targetItem=null;

function mark(el, tip){{
  el.classList.add('err');
  setTimeout(function(){{el.classList.remove('err')}},1500);
  return tip;
}}
function showMsg(t){{
  var m=document.getElementById('msg');
  m.textContent=t; m.style.display='block';
  window.scrollTo({{top:0,behavior:'smooth'}});
}}
function checkForm(){{
  var bad=null, tip='';
  var cust=document.querySelector('input[name=customer]');
  if(!cust.value.trim()){{ bad=cust; tip='请填写客户名称'; }}
  var phone=document.querySelector('input[name=phone]');
  if(!bad && phone.value.trim() && !/^1\\d{{10}}$/.test(phone.value.trim())){{
    bad=phone; tip='手机号要 11 位，目前已填 '+phone.value.trim().length+' 位';
  }}
  var items=document.querySelectorAll('#items .item');
  for(var i=0;i<items.length && !bad;i++){{
    var it=items[i];
    var pn=it.querySelector('input[name=pname]');
    var qy=it.querySelector('input[name=qty]');
    var un=it.querySelector('input[name=unit]');
    var pr=it.querySelector('input[name=price]');
    if(!pn.value.trim() && !qy.value && !un.value && !pr.value) continue;  // 整行空 → 跳过
    if(!pn.value.trim()){{ bad=pn; tip='第 '+(i+1)+' 行：请填写产品名称'; break; }}
    if(!qy.value || !(parseFloat(qy.value)>0)){{ bad=qy; tip='第 '+(i+1)+' 行：请填写数量（必须大于 0）'; break; }}
    if(!un.value.trim()){{ bad=un; tip='第 '+(i+1)+' 行：请填写单位（个/kg/mL…）'; break; }}
    if(!pr.value || !(parseFloat(pr.value)>0)){{ bad=pr; tip='第 '+(i+1)+' 行：请填写单价（必须大于 0）'; break; }}
  }}
  if(bad){{
    mark(bad); showMsg(tip);
    try{{ bad.focus(); bad.scrollIntoView({{block:'center',behavior:'smooth'}}); }}catch(e){{}}
    return false;
  }}
  var m=document.getElementById('msg'); m.style.display='none';
  return true;
}}
function addItem(){{
  var box=document.getElementById('items');
  var d=box.children[0].cloneNode(true);
  d.querySelectorAll('input').forEach(function(i){{i.value='';}});
  box.appendChild(d);
}}

function pickProduct(btn){{
  targetItem=btn.closest('.item');
  var box=document.getElementById('l1');
  box.innerHTML="<div class='prow' style='justify-content:center;color:#999'>加载中…</div>";
  document.getElementById('m1').classList.add('on');
  document.getElementById('q1').value='';
  fetch('/api/recent_products').then(function(r){{return r.json()}}).then(function(list){{
    RECENT=list;
    if(!list.length){{
      box.innerHTML="<div style='padding:40px 20px;text-align:center;color:#999'>你最近没选择过产品<br><span style='font-size:12px'>先去「价目表」导入，或直接在输入框手填</span></div>";
      return;
    }}
    render1();
  }});
}}
function close1(){{document.getElementById('m1').classList.remove('on');}}

var RECENT=[];
function render1(){{
  var q=(document.getElementById('q1').value||'').trim();
  var list=RECENT.filter(function(p){{return !q || p.n.indexOf(q)>-1;}});
  var box=document.getElementById('l1');
  if(!list.length){{box.innerHTML="<div style='padding:30px;text-align:center;color:#999'>没有匹配的产品</div>";return;}}
  box.innerHTML=list.map(function(p,i){{
    return "<div class='prow' onclick='choose1("+i+")'>"+
      "<div><div class='n'>"+p.n+"</div>"+(p.s?"<div class='s'>"+p.s+"</div>":"")+"</div>"+
      "<div class='pr'>"+(p.p!=null?"¥"+p.p:"")+"</div></div>";
  }}).join('');
}}

function choose1(idx){{
  var p=RECENT[idx]; if(!p||!targetItem) return;
  var it=targetItem;
  var prev=it.getAttribute('data-picked')||'';
  var nameEl=it.querySelector('input[name=pname]');
  var qtyEl=it.querySelector('input[name=qty]');
  var unitEl=it.querySelector('input[name=unit]');
  var priceEl=it.querySelector('input[name=price]');

  var switched = prev && prev !== p.n;      // 之前选过别的商品
  if(switched){{
    qtyEl.value=''; unitEl.value=''; priceEl.value='';
  }}
  nameEl.value=p.n;
  if(!unitEl.value.trim()) unitEl.value=p.u||'';
  if(!priceEl.value) priceEl.value=(p.p!=null?p.p:'');
  it.setAttribute('data-picked', p.n);
  close1();
}}

function pickCustomer(){{
  var box=document.getElementById('l2');
  box.innerHTML="<div class='prow' style='justify-content:center;color:#999'>加载中…</div>";
  document.getElementById('m2').classList.add('on');
  fetch('/api/recent_customers').then(function(r){{return r.json()}}).then(function(list){{
    if(!list.length){{
      box.innerHTML="<div style='padding:40px 20px;text-align:center;color:#999'>你最近没选择过公司<br><span style='font-size:12px'>直接在输入框填写即可</span></div>";
      return;
    }}
    box.innerHTML=list.map(function(c){{
      return "<div class='prow' onclick='choose2(this)' data-n='"+c.n+"'><div class='n'>"+c.n+"</div></div>";
    }}).join('');
  }});
}}
function close2(){{document.getElementById('m2').classList.remove('on');}}
function render2(){{
  var box=document.getElementById('l2');
  if(!CUSTS.length){{box.innerHTML="<div class='prow' style='justify-content:center;color:#999'>还没有历史客户</div>";return;}}
  box.innerHTML=CUSTS.map(function(c){{
    return "<div class='prow' onclick='choose2(this)' data-n='"+c.replace(/'/g,"")+"'><div class='n'>"+c+"</div></div>";
  }}).join('');
}}
function choose2(el){{
  document.querySelector('input[name=customer]').value=el.getAttribute('data-n');
  close2();
}}
</script></body></html>"""

def page_form(msg=""):
    return page_form2(msg)

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _log_err(self, where):
        import traceback
        try:
            path = os.path.join(DATA_DIR or "/tmp", "error.log")
            with open(path, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + where + "\n")
                f.write(traceback.format_exc() + "\n")
        except Exception:
            pass

    def do_GET(self):
        try:
            return self._do_get()
        except Exception:
            self._log_err("GET " + self.path)
            try: self.send("出错了，已记录日志", 500)
            except Exception: pass

    def do_POST(self):
        try:
            return self._do_post()
        except Exception:
            self._log_err("POST " + self.path)
            try: self.send("出错了，已记录日志", 500)
            except Exception: pass

    def send(self, s, code=200):
        b = s.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    # ---------- 价目表 ----------
    def api_recent(self, kind):
        c = db()
        rows = c.execute("select ref from recent where kind=? order by used desc limit 20", (kind,)).fetchall()
        out = []
        for (ref,) in rows:
            if kind == "product":
                r = c.execute("select name,spec,unit,price from products where name=? order by id limit 1", (ref,)).fetchone()
                if r: out.append({"n": r[0], "s": r[1] or "", "u": r[2] or "", "p": r[3]})
                else: out.append({"n": ref, "s": "", "u": "", "p": None})
            else:
                out.append({"n": ref})
        c.close()
        b = json.dumps(out, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def api_product(self, name):
        c = db()
        rows = c.execute("select name,spec,unit,price from products where name like ? limit 8",
                         (f"%{name}%",)).fetchall()
        c.close()
        data = [{"name": r[0], "spec": r[1], "unit": r[2], "price": r[3]} for r in rows]
        b = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def export_products(self):
        try:
            import openpyxl
            from openpyxl import Workbook
        except Exception as e:
            return self.send("没装 openpyxl: " + str(e), 500)
        c = db()
        rows = c.execute("select name,spec,unit,price,note from products order by id").fetchall()
        c.close()
        wb = Workbook(); ws = wb.active; ws.title = "价目表"
        ws.append(["产品名称", "规格", "单位", "单价", "备注"])
        for r in rows: ws.append(list(r))
        buf = __import__("io").BytesIO(); wb.save(buf); data = buf.getvalue()
        self.send_response(200)
        self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        self.send_header("Content-Disposition", 'attachment; filename="products.xlsx"')
        self.send_header("Content-Length", str(len(data)))
        self.end_headers(); self.wfile.write(data)

    def upload_products(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n)
        ctype = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in ctype:
            return self.send(page_products(err="请用表单上传"))
        bnd = ctype.split("boundary=")[-1].strip().encode()
        data = b""
        for part in raw.split(b"--" + bnd):
            if b'name="file"' in part and b"filename=" in part:
                body = part.split(b"\r\n\r\n", 1)[-1]
                if body.endswith(b"\r\n"): body = body[:-2]
                data = body
                break
        if not data:
            return self.send(page_products(err="没收到文件"))
        tmp = "/tmp/upload_%d.xlsx" % int(time.time())
        open(tmp, "wb").write(data)
        new, upd, skip, err = import_products(tmp)
        try: os.remove(tmp)
        except Exception: pass
        if err:
            return self.send(page_products(err=err))
        return self.send(page_products(f"导入完成：新增 {new} 个，更新 {upd} 个，跳过 {skip} 行"))

    # ---------- 设置 ----------
    def save_settings(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n)
        ctype = self.headers.get("Content-Type", "")
        company = info = ""
        logo_data = b""
        if "multipart/form-data" in ctype:
            bnd = ctype.split("boundary=")[-1].strip().encode()
            parts = raw.split(b"--" + bnd)
            for part in parts:
                if b"name=\"company\"" in part:
                    company = part.split(b"\r\n\r\n", 1)[-1].rsplit(b"\r\n", 1)[0].decode("utf-8", "ignore")
                elif b"name=\"company_info\"" in part:
                    info = part.split(b"\r\n\r\n", 1)[-1].rsplit(b"\r\n", 1)[0].decode("utf-8", "ignore")
                elif b"name=\"logo\"" in part and b"filename=" in part:
                    body = part.split(b"\r\n\r\n", 1)[-1]
                    if body.endswith(b"\r\n"): body = body[:-2]
                    if len(body) > 100: logo_data = body
        else:
            d = urllib.parse.parse_qs(raw.decode("utf-8", "ignore"))
            company = (d.get("company") or [""])[0]
            info = (d.get("company_info") or [""])[0]
        set_setting("company", company.strip())
        set_setting("company_info", info.strip())
        if logo_data:
            import base64
            set_setting("logo", base64.b64encode(logo_data).decode())
        return self.send(page_settings("保存成功"))

    def serve_logo(self):
        import base64
        b64 = get_setting("logo")
        if not b64:
            return self.send("no logo", 404)
        data = base64.b64decode(b64)
        ctype = "image/png" if data[:4] == b"\x89PNG" else "image/jpeg"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers(); self.wfile.write(data)

    # ---------- 生成图片 ----------
    def serve_pdf(self, qid):
        return self.serve_render(qid, "PDF")

    def serve_image(self, qid):
        return self.serve_render(qid, "PNG")

    def serve_render(self, qid, fmt="PNG"):
        try:
            from PIL import Image, ImageDraw, ImageFont
        except Exception as e:
            return self.send("没装 Pillow：" + str(e), 500)
        c = db()
        r = c.execute("select no,customer,contact,phone,items,tax,note,created from quotes where id=?", (qid,)).fetchone()
        c.close()
        if not r: return self.send("not found", 404)
        no, customer, contact, phone, items, tax, note, created = r
        items = json.loads(items)
        FONT = "/system/fonts/NotoSansCJK-Regular.ttc"
        W, PAD = 750, 40
        def font(sz, idx=0):
            # 本机 Noto CJK 用 RAQM 会崩，强制 BASIC 布局
            for eng in ("BASIC", "RAQM"):
                try:
                    return ImageFont.truetype(FONT, sz, index=idx,
                            layout_engine=getattr(ImageFont.Layout, eng))
                except Exception:
                    continue
            try:
                return ImageFont.truetype("/system/fonts/NotoSerifCJK-Regular.ttc", sz, index=0,
                        layout_engine=ImageFont.Layout.BASIC)
            except Exception:
                return ImageFont.load_default()
        f_title, f_h1, f_b, f_s = font(30), font(44), font(26), font(22)

        lines = []
        subtotal = sum(float(i["qty"] or 0)*float(i["price"] or 0) for i in items)
        taxv = subtotal*float(tax or 0)/100

        # 计算高度
        H_ = PAD*2 + 60 + 70 + 60 + len(items)*56 + 140 + (80 if note else 0)
        img = Image.new("RGB", (W, H_), "white")
        d = ImageDraw.Draw(img)
        y = PAD

        comp = get_setting("company")
        if comp:
            d.text((PAD, y), comp, font=f_b, fill="#222"); y += 40
            ci = get_setting("company_info")
            if ci:
                d.text((PAD, y), ci.split("\n")[0][:40], font=f_s, fill="#888"); y += 40
        d.text((PAD, y), "报  价  单", font=f_h1, fill="#111"); y += 70
        d.line([(PAD, y), (W-PAD, y)], fill="#222", width=2); y += 16
        d.text((PAD, y), f"单号：{no}", font=f_s, fill="#666")
        d.text((W-PAD-200, y), f"日期：{created[:10]}", font=f_s, fill="#666")
        y += 46
        d.text((PAD, y), f"客户：{customer}", font=f_b, fill="#222"); y += 40
        if contact or phone:
            d.text((PAD, y), f"{contact}  {phone}", font=f_s, fill="#666"); y += 38

        # 表头
        d.rectangle([PAD, y, W-PAD, y+44], fill="#f2f4f7")
        d.text((PAD+12, y+10), "产品/项目", font=f_s, fill="#333")
        d.text((W-PAD-300, y+10), "数量", font=f_s, fill="#333")
        d.text((W-PAD-200, y+10), "单价", font=f_s, fill="#333")
        d.text((W-PAD-100, y+10), "小计", font=f_s, fill="#333")
        y += 44
        for it in items:
            sub = float(it["qty"] or 0)*float(it["price"] or 0)
            d.text((PAD+12, y+12), str(it["name"])[:22], font=f_s, fill="#222")
            d.text((W-PAD-300, y+12), f'{it["qty"]}{it.get("unit","")}', font=f_s, fill="#222")
            d.text((W-PAD-200, y+12), f"¥{float(it['price']):.2f}", font=f_s, fill="#222")
            d.text((W-PAD-100, y+12), f"¥{sub:.2f}", font=f_s, fill="#222")
            y += 52
            d.line([(PAD, y-8), (W-PAD, y-8)], fill="#eee")
        y += 10
        d.text((W-PAD-260, y), f"小计：¥{subtotal:.2f}", font=f_s, fill="#444"); y += 34
        if float(tax or 0) > 0:
            d.text((W-PAD-260, y), f"税额({tax}%)：¥{taxv:.2f}", font=f_s, fill="#444"); y += 34
        d.text((W-PAD-260, y), f"合计：¥{subtotal+taxv:.2f}", font=f_b, fill="#c5221f"); y += 56
        if note:
            d.line([(PAD, y), (W-PAD, y)], fill="#ddd"); y += 12
            for i, ln in enumerate(str(note).split("\n")[:4]):
                d.text((PAD, y), ln[:40], font=f_s, fill="#555"); y += 30

        buf = __import__("io").BytesIO()
        img.save(buf, fmt)
        data = buf.getvalue()
        ext = "pdf" if fmt == "PDF" else "png"
        ctype = "application/pdf" if fmt == "PDF" else "image/png"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Disposition", f'attachment; filename="{no}.{ext}"')
        self.send_header("Content-Length", str(len(data)))
        self.end_headers(); self.wfile.write(data)

    def _do_get(self):
        u = urllib.parse.urlparse(self.path); p = u.path
        if p == "/":
            return self.send(page_form2())
        if p == "/orders":
            c = db()
            rows = c.execute("select id,no,customer,amount,deposit,status,created from orders order by id desc limit 100").fetchall()
            c.close()
            return self.send(page_orders(rows))
        if p.startswith("/order/status/"):
            try:
                oid = int(p.split("/")[3])
                st = urllib.parse.parse_qs(u.query).get("s", ["待确认"])[0]
            except Exception:
                return self.send("bad", 400)
            c = db()
            now = time.strftime("%Y-%m-%d %H:%M")
            if st == "已完成":
                c.execute("update orders set status=?, updated=?, done_at=? where id=?", (st, now, now, oid))
            else:
                c.execute("update orders set status=?, updated=? where id=?", (st, now, oid))
            c.commit(); c.close()
            return self.send(f"<meta http-equiv='refresh' content='0;url=/order/{oid}'>")
        if p.startswith("/order/from/"):
            try: qid = int(p.split("/")[3])
            except: return self.send("bad", 400)
            c = db()
            exist = c.execute("select id from orders where quote_id=? order by id limit 1", (qid,)).fetchone()
            if exist:
                c.close()
                return self.send(f"<meta http-equiv='refresh' content='0;url=/order/{exist[0]}'>")
            r = c.execute("select customer,total,note from quotes where id=?", (qid,)).fetchone()
            if not r: c.close(); return self.send("报价单不存在", 404)
            no = "D" + time.strftime("%Y%m%d%H%M%S")
            cur = c.execute("insert into orders(no,quote_id,customer,amount,deposit,status,note,created,updated) values(?,?,?,?,0,'待确认',?,?,?)",
                            (no, qid, r[0], r[1], r[2], time.strftime("%Y-%m-%d %H:%M"), time.strftime("%Y-%m-%d %H:%M")))
            c.commit(); oid = cur.lastrowid; c.close()
            return self.send(f"<meta http-equiv='refresh' content='0;url=/order/{oid}'>")
        if p.startswith("/order/"):
            try: oid = int(p.split("/")[2])
            except: return self.send("bad", 400)
            c = db()
            r = c.execute("""select id,no,quote_id,customer,amount,deposit,status,note,created,updated,
                                    express_co,express_no,done_at from orders where id=?""", (oid,)).fetchone()
            items, pays = None, []
            if r:
                if r[2]:
                    q = c.execute("select items from quotes where id=?", (r[2],)).fetchone()
                    if q:
                        try: items = json.loads(q[0])
                        except Exception: items = None
                pays = c.execute("select created,amount,note from payments where order_id=? order by id", (oid,)).fetchall()
            c.close()
            if not r: return self.send("订单不存在", 404)
            o = {"id": r[0], "no": r[1], "quote_id": r[2], "customer": r[3], "amount": r[4],
                 "deposit": r[5], "status": r[6], "note": r[7], "created": r[8], "updated": r[9],
                 "express_co": r[10], "express_no": r[11], "done_at": r[12]}
            paid = urllib.parse.parse_qs(u.query).get("paid", [""])[0]
            return self.send(page_order(o, items, pays, paid))
        if p == "/customers":
            return self.send(page_customers())
        if p.startswith("/customer/"):
            nm = urllib.parse.unquote(p[len("/customer/"):])
            return self.send(page_customer(nm))
        if p == "/money":
            return self.send(page_money())
        if p == "/products":
            return self.send(page_products())
        if p.startswith("/product/del/"):
            try: pid = int(p.split("/")[-1])
            except: return self.send("bad", 400)
            c = db(); c.execute("delete from products where id=?", (pid,)); c.commit(); c.close()
            return self.send(page_products("已删除"))
        if p == "/products/export":
            return self.export_products()
        if p.startswith("/api/unit_for"):
            nm = urllib.parse.unquote(urllib.parse.parse_qs(urllib.parse.unquote(u.query or "")).get("name", [""])[0])
            c = db()
            r = c.execute("select unit from unit_mem where name=?", (nm,)).fetchone()
            c.close()
            b = json.dumps({"unit": (r[0] if r else "")}, ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers(); self.wfile.write(b)
            return
        if p == "/api/recent_products":
            return self.api_recent("product")
        if p == "/api/recent_customers":
            return self.api_recent("customer")
        if p.startswith("/api/product"):
            raw_q = urllib.parse.unquote(u.query or "")
            q = urllib.parse.parse_qs(raw_q).get("name", [""])[0]
            return self.api_product(q)
        if p == "/settings":
            return self.send(page_settings())
        if p == "/logo":
            return self.serve_logo()
        if p.startswith("/pdf/"):
            try: qid = int(p[5:])
            except: return self.send("bad", 400)
            return self.serve_pdf(qid)
        if p.startswith("/img/"):
            try: qid = int(p[5:])
            except: return self.send("bad", 400)
            return self.serve_image(qid)
        if p == "/list":
            c = db()
            rows = c.execute("select customer,no,created,substr(items,1,40),id from quotes order by id desc limit 50").fetchall()
            c.close()
            return self.send(page_list([(r[0], r[1], r[2][:10], 0, r[4]) for r in rows]))
        if p.startswith("/q/"):
            try: qid = int(p[3:])
            except: return self.send("bad", 400)
            c = db()
            r = c.execute("select no,customer,contact,phone,items,tax,note,total,created from quotes where id=?", (qid,)).fetchone()
            c.close()
            if not r: return self.send("not found", 404)
            q = {"no": r[0], "customer": r[1], "contact": r[2], "phone": r[3],
                 "items": json.loads(r[4]), "tax": r[5], "note": r[6], "total": r[7], "created": r[8],
                 "company": get_setting("company"), "company_info": get_setting("company_info"),
                 "has_logo": bool(get_setting("logo"))}
            tpl = urllib.parse.parse_qs(u.query).get("tpl", [""])[0]
            return self.send(page_quote(q, qid=qid, tpl=tpl))
        self.send("not found", 404)

    def _do_post(self):
        u = urllib.parse.urlparse(self.path)
        if u.path.startswith("/order/express/"):
            try: oid = int(u.path.split("/")[-1])
            except: return self.send("bad", 400)
            n = int(self.headers.get("Content-Length") or 0)
            d = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "ignore"))
            co = (d.get("co") or [""])[0]
            no = (d.get("no") or [""])[0]
            c = db()
            c.execute("update orders set express_co=?, express_no=?, updated=? where id=?",
                      (co, no, time.strftime("%Y-%m-%d %H:%M"), oid)); c.commit(); c.close()
            return self.send(f"<meta http-equiv='refresh' content='0;url=/order/{oid}'>")
        if u.path.startswith("/order/deposit/"):
            try: oid = int(u.path.split("/")[-1])
            except: return self.send("bad", 400)
            n = int(self.headers.get("Content-Length") or 0)
            d = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "ignore"))
            try: amt = float((d.get("amount") or ["0"])[0] or 0)
            except Exception: amt = 0
            c = db()
            now = time.strftime("%Y-%m-%d %H:%M")
            note = (d.get("note") or [""])[0]
            c.execute("update orders set deposit=deposit+?, updated=? where id=?", (amt, now, oid))
            c.execute("insert into payments(order_id,amount,note,created) values(?,?,?,?)", (oid, amt, note, now))
            c.commit(); c.close()
            return self.send(f"<meta http-equiv='refresh' content='0;url=/order/{oid}?paid={amt}'>")
        if u.path == "/products/upload":
            return self.upload_products()
        if u.path == "/save_template":
            n = int(self.headers.get("Content-Length") or 0)
            d = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "ignore"))
            t = (d.get("tpl") or ["formal"])[0]
            if t not in TEMPLATES: t = "formal"
            set_setting("template", t)
            return self.send(page_settings("模板已设为：" + TEMPLATES[t]))
        if u.path == "/save_units":
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n).decode("utf-8", "ignore")
            d = urllib.parse.parse_qs(raw, keep_blank_values=True)
            txt = (d.get("units") or [""])[0]
            lst = [x.strip() for x in txt.replace(",", "\n").replace("，", "\n").split("\n") if x.strip()]
            seen = []
            for x in lst:
                if x not in seen: seen.append(x)
            set_units(seen[:60])
            return self.send(page_settings("单位已保存，共 %d 个" % len(seen[:60])))
        if u.path == "/save":
            return self.save_settings()
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n).decode("utf-8", "ignore")
        d = urllib.parse.parse_qs(raw, keep_blank_values=True)
        g = lambda k, i=0: (d.get(k) or [""])[i] if i < len(d.get(k) or [""]) else ""
        names = d.get("pname", []); qtys = d.get("qty", [])
        prices = d.get("price", []); units = d.get("unit", [])

        # 保留用户已填内容，报错时原样回填
        keep = {"customer": g("customer"), "contact": g("contact"), "phone": g("phone"),
                "note": g("note"), "tax": g("tax"), "items": []}
        for i, nm in enumerate(names):
            keep["items"].append({
                "name": nm.strip(),
                "qty": qtys[i] if i < len(qtys) else "",
                "price": prices[i] if i < len(prices) else "",
                "unit": units[i] if i < len(units) else ""})
        if not keep["items"]:
            keep["items"] = [{"name": "", "qty": "", "price": "", "unit": ""}]

        def fail(msg):
            return self.send(page_form2(msg, keep))

        items = [x for x in keep["items"] if x["name"].strip()]
        clean = []
        for idx, it in enumerate(items, 1):
            try: qv = float(it["qty"] or 0)
            except Exception: qv = 0
            try: pv = float(it["price"] or 0)
            except Exception: pv = 0
            if qv <= 0:
                return fail(f"第 {idx} 行「{it['name']}」的数量必须大于 0")
            if not (it.get("unit") or "").strip():
                return fail(f"第 {idx} 行「{it['name']}」请填写单位")
            if pv <= 0:
                return fail(f"第 {idx} 行「{it['name']}」的单价必须大于 0")
            clean.append({"name": it["name"], "qty": it["qty"], "price": it["price"], "unit": it["unit"].strip()})
        items = clean
        if not items:
            return fail("至少填一个产品")
        ph = (g("phone") or "").strip()
        if ph and not (len(ph) == 11 and ph.isdigit() and ph.startswith("1")):
            return fail(f"手机号要填 11 位数字（现在是 {len(ph)} 位），或留空不填")
        customer = (g("customer") or "").strip()
        if not customer:
            return fail("请填写客户名称")
        subtotal = sum(float(i["qty"] or 0)*float(i["price"] or 0) for i in items)
        tax = subtotal * float(g("tax") or 0)/100
        no = "Q" + time.strftime("%Y%m%d%H%M%S")
        c = db()
        cur = c.execute("insert into quotes(no,customer,company,contact,phone,items,tax,note,total,created) values(?,?,?,?,?,?,?,?,?,?)",
                        (no, customer, "", g("contact"), g("phone"), json.dumps(items, ensure_ascii=False),
                         float(g("tax") or 0), g("note"), subtotal+tax, time.strftime("%Y-%m-%d %H:%M")))
        now_s = time.strftime("%Y-%m-%d %H:%M")
        try:
            c.execute("insert or replace into recent(kind,ref,used) values('customer',?,?)", (customer, now_s))
            for it in items:
                c.execute("insert or replace into recent(kind,ref,used) values('product',?,?)",
                          (it["name"], now_s))
                c.execute("insert or replace into unit_mem(name,unit,used) values(?,?,?)",
                          (it["name"], it.get("unit") or "", now_s))
        except Exception: pass
        try:
            c.execute("insert or ignore into customers(name,contact,phone,created) values(?,?,?,?)",
                      (customer, g("contact"), g("phone"), time.strftime("%Y-%m-%d")))
            c.commit()
        except Exception: pass
        qid = cur.lastrowid; c.close()
        self.send_response(302); self.send_header("Location", f"/q/{qid}"); self.end_headers()

if __name__ == "__main__":
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("0.0.0.0", PORT), H) as s:
        print(f"报价单服务 → http://127.0.0.1:{PORT}")
        s.serve_forever()
