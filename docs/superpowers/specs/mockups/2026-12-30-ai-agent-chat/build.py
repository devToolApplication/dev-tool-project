import sys
out = sys.argv[1]

def icon(d, s=18):
    return f'<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{d}</svg>'
I = dict(
 plus='<path d="M12 5v14M5 12h14"/>', clip='<path d="M21 11l-8.6 8.6a5 5 0 01-7-7l9-9a3.3 3.3 0 014.7 4.7l-9 9a1.7 1.7 0 01-2.4-2.4L16 7"/>',
 send='<path d="M5 12h14M13 6l6 6-6 6"/>', file='<path d="M14 3H6a1 1 0 00-1 1v16a1 1 0 001 1h12a1 1 0 001-1V8zM14 3v5h5"/>',
 down='<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>', stop='<rect x="6" y="6" width="12" height="12" rx="2"/>',
 x='<path d="M6 6l12 12M18 6L6 18"/>', check='<path d="M5 12l5 5 9-10"/>', back='<path d="M15 5l-7 7 7 7"/>',
 list='<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/>', alert='<path d="M12 8v5M12 17h.01M10.3 4l-8 14a2 2 0 001.7 3h16a2 2 0 001.7-3l-8-14a2 2 0 00-3.4 0z"/>',
 bot='<rect x="4" y="8" width="16" height="11" rx="3"/><path d="M12 4v4M9 13h.01M15 13h.01"/>')
def i(n, s=18): return icon(I[n], s)

CSS = '''
:root{--bg:#f8fafc;--surface:#fff;--soft:#f1f5f9;--text:#0f172a;--muted:#475569;--border:#e2e8f0;--strong:#cbd5e1;
--primary:#4338ca;--active:#eef2ff;--activeb:#c7d2fe;--ai-bg:#f5f3ff;--ai-b:#c4b5fd;--ai:#5b21b6;--ok-bg:#dcfce7;--ok:#166534;
--warn-bg:#fef3c7;--warn:#92400e;--warnb:#fde68a;--bad-bg:#fee2e2;--bad:#991b1b;--badb:#fecaca}
*{box-sizing:border-box;margin:0;padding:0}body{font-family:Inter,system-ui,"DejaVu Sans",sans-serif;font-size:14px;line-height:1.5;color:var(--text);background:var(--bg)}
.app{display:flex;flex-direction:column;height:100vh}
.top{height:52px;background:var(--surface);border-bottom:1px solid var(--border);display:flex;align-items:center;gap:12px;padding:0 16px;font-weight:600}
.top small{color:var(--muted);font-weight:400}
.cols{flex:1;display:grid;grid-template-columns:272px 1fr 300px;min-height:0}
.side{background:var(--surface);border-right:1px solid var(--border);padding:12px;display:flex;flex-direction:column;gap:8px;overflow:hidden}
.right{border-right:0;border-left:1px solid var(--border)}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;height:40px;padding:0 14px;border-radius:8px;border:1px solid var(--strong);background:var(--surface);font:inherit;font-weight:500;color:var(--text);white-space:nowrap}
.btn.p{background:var(--primary);border-color:var(--primary);color:#fff}.btn.ic{width:40px;padding:0}.btn.danger{color:var(--bad);border-color:var(--badb)}
.conv{padding:10px;border-radius:8px;border:1px solid transparent}.conv.on{background:var(--active);border-color:var(--activeb)}
.conv b{display:block;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.conv span{color:var(--muted);font-size:12px;display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:4px}
.badge{display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;font-weight:500;background:var(--soft);color:#334155;white-space:nowrap}
.badge.w{background:var(--warn-bg);color:var(--warn)}.badge.ok{background:var(--ok-bg);color:var(--ok)}.badge.ai{background:var(--ai-bg);color:var(--ai)}.badge.bad{background:var(--bad-bg);color:var(--bad)}
.main{display:flex;flex-direction:column;min-width:0;min-height:0}
.head{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px 20px;border-bottom:1px solid var(--border);background:var(--surface)}
.head h1{font-size:16px}.head p{font-size:12px;color:var(--muted)}
.thread{flex:1;overflow:hidden;padding:20px;display:flex;flex-direction:column;gap:16px;justify-content:flex-end}
.wrap{width:100%;max-width:760px;margin:0 auto}
.me{align-self:flex-end;background:var(--primary);color:#fff;border-radius:12px 12px 2px 12px;padding:10px 14px;max-width:80%}
.aimsg{display:flex;gap:10px}.ava{width:32px;height:32px;border-radius:8px;background:var(--ai-bg);color:var(--ai);display:flex;align-items:center;justify-content:center;flex:none}
.body{flex:1;min-width:0;display:flex;flex-direction:column;gap:8px}
.card{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:14px}
.q{border-color:var(--ai-b);background:var(--ai-bg)}.q h3{font-size:14px;margin-bottom:8px}
.opt{display:flex;gap:10px;align-items:center;min-height:44px;padding:0 12px;background:var(--surface);border:1px solid var(--border);border-radius:8px;margin-bottom:8px}
.opt.on{border-color:var(--primary);box-shadow:0 0 0 1px var(--primary)}.dot{width:16px;height:16px;border-radius:50%;border:1.5px solid var(--strong);flex:none}.on .dot{border:5px solid var(--primary)}
.file{display:flex;align-items:center;gap:10px;background:var(--surface);color:var(--text);border:1px solid var(--border);border-radius:8px;padding:8px 10px}
.file div{flex:1;min-width:0}.file b{display:block;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.file small{color:var(--muted)}
.me .file{margin-top:8px}
.composer{padding:12px 20px 16px;background:var(--surface);border-top:1px solid var(--border)}
.box{border:1px solid var(--strong);border-radius:12px;background:var(--surface);padding:8px}
.box .ph{color:#64748b;padding:6px 8px 14px}.row{display:flex;gap:8px;align-items:center;justify-content:space-between}
.hint{font-size:12px;color:var(--muted);margin-top:6px}
.lbl{font-size:12px;font-weight:600;color:var(--muted);margin:4px 0}
.step{display:flex;gap:10px;padding:0 0 14px;position:relative}.step:before{content:"";position:absolute;left:11px;top:24px;bottom:0;width:2px;background:var(--border)}.step.last:before{display:none}
.n{width:24px;height:24px;border-radius:50%;border:2px solid var(--strong);background:var(--surface);display:flex;align-items:center;justify-content:center;flex:none;z-index:1}
.done .n{background:var(--ok-bg);border-color:#15803d;color:var(--ok)}.now .n{border-color:var(--primary);background:var(--active)}.fail .n{border-color:#b91c1c;background:var(--bad-bg);color:var(--bad)}
.step small{display:block;color:var(--muted);font-size:12px}
.pick{display:grid;grid-template-columns:1fr 1fr;gap:12px}.pick .card.on{border-color:var(--primary);box-shadow:0 0 0 1px var(--primary)}.pick p{color:var(--muted);font-size:13px}
.drop{border:1.5px dashed var(--strong);border-radius:8px;padding:14px;text-align:center;color:var(--muted);margin-bottom:8px}
.alert{display:flex;gap:10px;align-items:flex-start;background:var(--bad-bg);color:var(--bad);border:1px solid var(--badb);border-radius:8px;padding:10px 12px}
.spin{width:14px;height:14px;border:2px solid var(--ai-b);border-top-color:var(--ai);border-radius:50%;display:inline-block;vertical-align:-2px;margin-right:8px}
.m .btn.ic,.m .btn{height:44px}.m .btn.ic{width:44px}.m .cols{display:flex;flex-direction:column}.m .main{flex:1}.m .head,.m .composer{padding-left:12px;padding-right:12px}.m .thread{padding:12px}.m .me{max-width:90%}
'''

def conv(title, when, badge, on=False):
    return f'<div class="conv{" on" if on else ""}"><b>{title}</b><span>{when}{badge}</span></div>'
def sidebar(active):
    rows=[('Phân tích log lỗi payment','2 phút',{'ask':'<i class="badge w" style="font-style:normal">Chờ bạn trả lời</i>','run':'<i class="badge ai" style="font-style:normal">Đang chạy</i>','done':'<i class="badge ok" style="font-style:normal">Xong</i>','new':'<i class="badge ok" style="font-style:normal">Xong</i>','err':'<i class="badge bad" style="font-style:normal">Lỗi</i>'}[active]),
          ('Soát cấu hình ingress','Hôm qua','<i class="badge ok" style="font-style:normal">Xong</i>'),('Viết test cho job-service','27/12','<i class="badge" style="font-style:normal">Đã dừng</i>')]
    return f'<aside class="side"><button class="btn p">{i("plus")}Hội thoại mới</button>'+''.join(conv(*r, on=(k==0 and active!="new")) for k,r in enumerate(rows))+'</aside>'
def steps(items):
    h='<aside class="side right"><div class="lbl">TIẾN TRÌNH FLOW</div><div>'
    for k,(cls,name,sub) in enumerate(items):
        mark = i('check',14) if cls=='done' else (i('x',14) if cls=='fail' else '')
        h+=f'<div class="step {cls}{" last" if k==len(items)-1 else ""}"><span class="n">{mark}</span><div><b>{name}</b><small>{sub}</small></div></div>'
    return h+'</div>'
def files(rows):
    return '<div class="lbl">FILE TRONG HỘI THOẠI</div>'+''.join(filecard(*r) for r in rows)+'</aside>'
def filecard(name, meta, act='down', label='Tải xuống'):
    return f'<div class="file">{i("file")}<div><b>{name}</b><small>{meta}</small></div><button class="btn ic" aria-label="{label}">{i(act)}</button></div>'
def composer(ph, chips='', running=False, hint='Tối đa 5 file, mỗi file 20 MB. Kéo thả vào khung này để đính kèm.', primary=True):
    last = f'<button class="btn danger">{i("stop")}Dừng</button>' if running else f'<button class="btn{" p" if primary else ""}">{i("send")}Gửi</button>'
    return f'<div class="composer"><div class="wrap">{chips}<div class="box"><div class="ph">{ph}</div><div class="row"><button class="btn ic" aria-label="Đính kèm file">{i("clip")}</button>{last}</div></div><div class="hint">{hint}</div></div></div>'
def head(title, sub, mobile):
    if mobile: return f'<div class="head"><button class="btn ic" aria-label="Danh sách hội thoại">{i("back")}</button><div style="flex:1;min-width:0"><h1>{title}</h1><p>{sub}</p></div><button class="btn ic" aria-label="Tiến trình và file">{i("list")}</button></div>'
    return f'<div class="head"><div><h1>{title}</h1><p>{sub}</p></div></div>'
def ai(inner): return f'<div class="wrap aimsg"><span class="ava">{i("bot")}</span><div class="body">{inner}</div></div>'
def me(text, f=''): return f'<div class="wrap" style="display:flex;justify-content:flex-end"><div class="me">{text}{f}</div></div>'

first = me('Payment trả lỗi 500 từ sáng nay. Tìm nguyên nhân giúp mình.', filecard('payment-error.log','184 KB'))
question = ai('''<div>Mình thấy <b>MongoTimeoutException</b> lặp lại 212 lần từ 07:41. Cần thêm một thông tin trước khi kết luận:</div>
<div class="card q"><h3>Log này lấy từ môi trường nào?</h3><div class="opt on"><span class="dot"></span>Production</div><div class="opt"><span class="dot"></span>Staging</div><div class="opt"><span class="dot"></span>Máy cá nhân</div>
<div class="row"><small style="color:var(--muted)">Hoặc gõ câu trả lời, đính kèm file ở ô bên dưới.</small><button class="btn p">Trả lời</button></div></div>''')
result = ai('''<div>Nguyên nhân: pool kết nối Mongo đặt <b>maxSize=5</b> nên hết kết nối khi tải tăng. Mình gửi báo cáo và bản vá cấu hình.</div>'''+filecard('bao-cao-nguyen-nhan.md','6 KB')+filecard('mongo-pool.patch','1 KB'))
thread_q = first+question
answered = ai("<div>Mình thấy <b>MongoTimeoutException</b> lặp lại 212 lần từ 07:41. Cần thêm một thông tin trước khi kết luận:</div><div class='card q'><h3 style='margin:0'>Log này lấy từ môi trường nào?</h3><small style='color:var(--muted)'>Đã trả lời</small></div>")
thread_d = first+answered+me('Production')+result
flow_q=[('done','AI xử lý','Lượt 1, 48 giây'),('now','Hỏi người dùng','Đang chờ bạn, còn 7 ngày'),('','AI xử lý',' '),('','Trả kết quả','')]
flow_d=[('done','AI xử lý','Lượt 1, 48 giây'),('done','Hỏi người dùng','Đã trả lời'),('done','AI xử lý','Lượt 2, 1 phút 12 giây'),('done','Trả kết quả','2 file')]
title='Phân tích log lỗi payment'; sub='Flow: Phân tích sự cố · phiên bản 3'

def page(body, mobile=False):
    return f'<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>{CSS}</style><body class="{"m" if mobile else ""}"><div class="app">{body}</div></body></html>'
top='<div class="top">Dev Tool <small>/ AI Agent / Chat</small></div>'
def desk(active, main, right): return page(top+f'<div class="cols">{sidebar(active)}<main class="main">{main}</main>{right}</div>')

pick = lambda n,d,on=False: f'<div class="card{" on" if on else ""}"><b>{n}</b><p>{d}</p></div>'
new = head('Hội thoại mới','Chọn flow rồi nhắn yêu cầu đầu tiên',False)+f'''<div class="thread" style="justify-content:center"><div class="wrap"><div class="lbl">CHỌN FLOW (các flow chat đã phát hành)</div><div class="pick">
{pick("Phân tích sự cố","Đọc log, hỏi thêm khi thiếu, trả báo cáo và bản vá.",True)}{pick("Soát cấu hình","Kiểm tra file YAML, chỉ ra lỗi và đề xuất sửa.")}{pick("Viết unit test","Nhận file mã nguồn, trả file test.")}{pick("Hỏi đáp chung","Trả lời và đọc tài liệu đính kèm.")}</div></div></div>'''+composer('Mô tả việc bạn cần AI làm...')
(open(f'{out}/m1.html','w')).write(desk('new',new,'<aside class="side right"><div class="lbl">CÁC BƯỚC CỦA FLOW</div>'+''.join(f'<div class="step{" last" if k==3 else ""}"><span class="n"></span><div><b>{n}</b><small>{s}</small></div></div>' for k,(n,s) in enumerate([('AI xử lý',''),('Hỏi người dùng','Khi thiếu thông tin, tối đa 5 lần'),('AI xử lý',''),('Trả kết quả','Tin nhắn và file')]))+'</aside>'))
ask = head(title,sub,False)+f'<div class="thread">{thread_q}</div>'+composer('Trả lời câu hỏi của AI...', primary=False)
open(f'{out}/m2.html','w').write(desk('ask',ask,steps(flow_q)+files([('payment-error.log','Bạn gửi · 184 KB')])))
done = head(title,sub,False)+f'<div class="thread">{thread_d}</div>'+composer('Nhắn yêu cầu tiếp theo trong hội thoại này...')
open(f'{out}/m3.html','w').write(desk('done',done,steps(flow_d)+files([('payment-error.log','Bạn gửi · 184 KB'),('bao-cao-nguyen-nhan.md','AI tạo · 6 KB'),('mongo-pool.patch','AI tạo · 1 KB')])))
err = head(title,sub,False)+'<div class="thread">'+first+ai('<div class="alert">'+i('alert')+'<div style="flex:1"><b>Lượt này không chạy được</b><br>AI không trả lời trong thời gian cho phép. Tin nhắn và file của bạn vẫn còn.</div><button class="btn">Chạy lại</button></div>')+me('Thử lại, chỉ xem log sau 07:00.')+ai('<div><span class="spin"></span>AI đang xử lý · 00:23</div>')+'</div>'+composer('Chờ AI xong rồi nhắn tiếp...', '<div class="alert" style="margin-bottom:8px">'+i('alert')+'<div>dump.zip nặng 38 MB, vượt giới hạn 20 MB nên chưa được đính kèm.</div></div>', running=True)
open(f'{out}/m4.html','w').write(desk('run',err,steps([('now','AI xử lý','Đang chạy, 23 giây'),('','Hỏi người dùng','Nếu thiếu thông tin'),('','Trả kết quả','')])+files([('payment-error.log','Bạn gửi · 184 KB')])))
for n,(t,fl,ph) in {'p1':(thread_q,'ask','Trả lời...'),'p2':(thread_d,'done','Nhắn tiếp...')}.items():
    open(f'{out}/{n}.html','w').write(page(f'<div class="cols"><main class="main">{head("Log lỗi payment","Phân tích sự cố · v3",True)}<div class="thread">{t}</div>{composer(ph,hint="Tối đa 5 file, mỗi file 20 MB.",primary=(fl!="ask"))}</main></div>',True))
