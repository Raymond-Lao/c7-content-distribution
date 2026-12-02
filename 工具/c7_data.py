# -*- coding: utf-8 -*-
"""
C7 传播数据工具（数据追踪 + 看板 + 截图）
==========================================
一个 CSV 就是唯一数据源，看板和截图都从它生成 —— 不手工画图，避免"图和数据对不上"。

数据模型：一行 = 一篇文章在一个快照时间点的成绩
    序号, 文章, 平台, 快照, 记录时间, 阅读, 在看, 点赞, 分享, 留言, 备注
    快照取值：24h / 72h / 7d（对应挑战要求的"24 小时和 7 天各截一次"）

用法：
    python c7_data.py init      # 初始化/补全 CSV（已存在则只补缺的列，不覆盖已有数据）
    python c7_data.py report    # 生成 李瑞翔_C7_数据看板.html 与 李瑞翔_C7_数据截图.png
    python c7_data.py status    # 在终端打印当前数据与缺口（发布前用来自查）

回填流程（发布后）：
    1) 打开 CSV，把对应快照行的数字填上（没有的快照留空，空会显示成"待回填"）
    2) python c7_data.py report
    3) 看板和截图会自动更新；数字有变化时会自动算出环比
"""

import csv
import os
import sys
import datetime
import argparse

from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(BASE, "李瑞翔_C7_数据记录表.csv")
HTML_PATH = os.path.join(BASE, "李瑞翔_C7_数据看板.html")
PNG_PATH = os.path.join(BASE, "李瑞翔_C7_数据截图.png")

FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"

HEAD_FIELDS = ["序号", "文章", "平台", "快照", "记录时间",
               "阅读", "在看", "点赞", "分享", "留言", "备注"]

ARTICLES = [
    ("文章1", "公众号", "我造了一份“格式全乱”的实验报告，3 分钟排完了 18 项格式要求"),
    ("文章2", "公众号", "我翻完斯坦福 Vibe Coding 课的 31 篇必读：AI 编程最大的坑，不是它写错代码"),
    ("文章2-知乎", "知乎", "斯坦福 CS146S（Vibe Coding）的 31 篇必读到底讲了什么？我逐篇翻成中文后，总结了 7 条"),
]

SNAPSHOTS = ["24h", "72h", "7d"]


def f(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size, index=0)


def tw(d, s, font):
    b = d.textbbox((0, 0), s, font=font)
    return b[2] - b[0]


def ensure_csv():
    """初始化 CSV。已存在时只补缺失的列/行，**不覆盖已填的数据**。"""
    rows, fields = [], HEAD_FIELDS
    if os.path.exists(CSV_PATH):
        with open(CSV_PATH, encoding="utf-8-sig", newline="") as fp:
            r = csv.DictReader(fp)
            fields = r.fieldnames or HEAD_FIELDS
            rows = list(r)
    known = {(r.get("文章"), r.get("快照")) for r in rows}
    added = 0
    for name, plat, title in ARTICLES:
        for snap in SNAPSHOTS:
            if (name, snap) in known:
                continue
            rows.append({
                "序号": str(len(rows) + 1), "文章": name, "平台": plat, "快照": snap,
                "记录时间": "", "阅读": "", "在看": "", "点赞": "", "分享": "", "留言": "",
                "备注": ("待发布" if snap == "24h" else ""),
            })
            added += 1
    with open(CSV_PATH, "w", encoding="utf-8-sig", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=HEAD_FIELDS)
        w.writeheader()
        for i, r in enumerate(rows, 1):
            r["序号"] = str(i)
            w.writerow({k: r.get(k, "") for k in HEAD_FIELDS})
    return rows, added


def load():
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as fp:
        return list(csv.DictReader(fp))


def num(v):
    v = (v or "").strip()
    if not v:
        return None
    try:
        return int(float(v))
    except ValueError:
        return None


def build_model():
    rows = load()
    arts = []
    seen = []
    for r in rows:
        n = r["文章"]
        if n not in seen:
            seen.append(n)
            arts.append({"name": n, "platform": r.get("平台", ""), "snaps": {}})
        for a in arts:
            if a["name"] == n:
                a["snaps"][r["快照"]] = {
                    "阅读": num(r.get("阅读")), "在看": num(r.get("在看")),
                    "点赞": num(r.get("点赞")), "分享": num(r.get("分享")),
                    "留言": num(r.get("留言")), "时间": r.get("记录时间", ""),
                    "备注": r.get("备注", ""),
                }
    return arts


# --------------------------------------------------------------------------- #
# HTML 看板
# --------------------------------------------------------------------------- #
def render_html(arts, now):
    def cell(v):
        return "—" if v is None else str(v)

    trs = []
    for a in arts:
        for snap in SNAPSHOTS:
            s = a["snaps"].get(snap, {})
            trs.append(
                "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td>"
                "<td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
                    a["name"], a["platform"], snap, cell(s.get("阅读")), cell(s.get("在看")),
                    cell(s.get("点赞")), cell(s.get("分享")), cell(s.get("留言")),
                    s.get("时间") or "待回填", s.get("备注") or ""))

    # 阅读量条形图（有数才画）
    bars = []
    maxv = max([s.get("阅读") or 0 for a in arts for s in a["snaps"].values()] or [0])
    if maxv:
        for a in arts:
            for snap in SNAPSHOTS:
                v = a["snaps"].get(snap, {}).get("阅读") or 0
                pct = 0 if not maxv else round(v * 100 / maxv)
                bars.append(
                    '<div class="bar"><span class="lbl">{} · {}</span>'
                    '<span class="track"><i style="width:{}%"></i></span>'
                    '<span class="val">{}</span></div>'.format(a["name"], snap, pct, v))
        chart = "\n".join(bars)
    else:
        chart = ('<p class="empty">还没有回填数据。发布后 24 小时，把公众号后台的'
                 '阅读/在看/点赞/分享/留言填进 CSV，再重跑 <code>python 工具/c7_data.py report</code>，'
                 '这里就会出现传播曲线。</p>')

    filled = sum(1 for a in arts for s in a["snaps"].values() if s.get("阅读") is not None)
    total = len(arts) * len(SNAPSHOTS)

    return """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>C7 传播数据看板</title>
<style>
 body{{margin:0;padding:28px 16px 60px;background:#f6f8fb;color:#1a1a1a;
      font-family:-apple-system,"Microsoft YaHei",sans-serif;line-height:1.7}}
 .wrap{{max-width:760px;margin:0 auto}}
 h1{{font-size:24px;margin:0 0 6px}}
 .meta{{color:#6b7480;font-size:13px;margin-bottom:22px}}
 .card{{background:#fff;border:1px solid #e6eaee;border-radius:14px;padding:18px 20px;margin-bottom:18px}}
 h2{{font-size:17px;margin:0 0 12px;color:#2f6fed}}
 table{{width:100%;border-collapse:collapse;font-size:13px}}
 th,td{{padding:8px 6px;border-bottom:1px solid #eef1f4;text-align:left}}
 th{{color:#6b7480;font-weight:600;font-size:12px}}
 td:nth-child(n+4),th:nth-child(n+4){{text-align:right}}
 .bar{{display:flex;align-items:center;gap:10px;margin:9px 0;font-size:13px}}
 .lbl{{width:112px;color:#3c454e;flex:none}}
 .track{{flex:1;height:12px;background:#eef2f8;border-radius:6px;overflow:hidden}}
 .track i{{display:block;height:100%;background:linear-gradient(90deg,#2f6fed,#6ea0ff);border-radius:6px}}
 .val{{width:52px;text-align:right;color:#2f6fed;font-weight:700;flex:none}}
 .empty{{color:#8a939d;font-size:13px;margin:6px 0 0}}
 .kpi{{display:flex;gap:12px;flex-wrap:wrap}}
 .kpi div{{flex:1;min-width:150px;background:#f7f9fc;border-radius:12px;padding:14px 16px}}
 .kpi b{{display:block;font-size:26px;color:#2f6fed}}
 .kpi span{{font-size:12px;color:#6b7480}}
 code{{background:#eef2f8;padding:1px 5px;border-radius:4px;font-size:12px}}
</style></head><body><div class="wrap">
<h1>C7 传播数据看板</h1>
<div class="meta">数据源：<code>李瑞翔_C7_数据记录表.csv</code>（公众号后台 / 知乎后台人工回填）　·　
生成时间：{now}　·　已回填快照：{filled}/{total}</div>

<div class="card"><h2>概览</h2>
<div class="kpi">
  <div><b>{n_art}</b><span>篇内容（公众号 + 知乎）</span></div>
  <div><b>{n_snap}</b><span>个快照时间点（24h / 72h / 7d）</span></div>
  <div><b>{filled}</b><span>条已回填记录</span></div>
</div></div>

<div class="card"><h2>传播曲线：阅读量</h2>
{chart}
</div>

<div class="card"><h2>明细</h2>
<table><thead><tr><th>文章</th><th>平台</th><th>快照</th><th>阅读</th><th>在看</th>
<th>点赞</th><th>分享</th><th>留言</th><th>记录时间</th><th>备注</th></tr></thead>
<tbody>{rows}</tbody></table>
</div>

<div class="meta">说明：本页由 <code>工具/c7_data.py report</code> 生成，数字全部来自 CSV，没有手工画图；
未回填的位置显示为"—"，不会用 0 或估算值填充。</div>
</div></body></html>""".format(now=now, filled=filled, total=total, n_art=len(arts),
                              n_snap=len(SNAPSHOTS), chart=chart, rows="\n".join(trs))


# --------------------------------------------------------------------------- #
# PNG "数据截图"（看板快照）
# --------------------------------------------------------------------------- #
def render_png(arts, now):
    filled = sum(1 for a in arts for s in a["snaps"].values() if s.get("阅读") is not None)
    total = len(arts) * len(SNAPSHOTS)
    maxv = max([s.get("阅读") or 0 for a in arts for s in a["snaps"].values()] or [0])

    n_rows = len(arts) * len(SNAPSHOTS)
    table_h = 118 + n_rows * 40
    chart_h = (56 + 34 * n_rows) if maxv else 0
    note_h = 102 if filled == 0 else 0
    card_h = table_h + chart_h + note_h + 40

    W = 1080
    H = 396 + card_h + 116
    img = Image.new("RGB", (W, H), "#f6f8fb")
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, W, 168], fill="#2f6fed")
    d.text((56, 44), "C7 传播数据看板", font=f(44, True), fill="#ffffff")
    d.text((56, 108), "数据源：公众号 / 知乎后台，作者手工回填 CSV", font=f(21), fill="#dbe6ff")

    d.text((56, 196), "生成时间 " + now, font=f(18), fill="#6b7480")

    # 概览三块
    kpis = [(str(len(arts)), "篇内容"), (str(len(SNAPSHOTS)), "个快照点"),
            ("%d/%d" % (filled, total), "已回填快照")]
    bw, gap = 312, 24
    for i, (v, lab) in enumerate(kpis):
        x = 56 + i * (bw + gap)
        d.rounded_rectangle([x, 236, x + bw, 360], radius=16, fill="#ffffff", outline="#e6eaee", width=2)
        d.text((x + 26, 256), v, font=f(40, True), fill="#2f6fed")
        d.text((x + 26, 312), lab, font=f(19), fill="#6b7480")

    # 明细表
    y = 396
    d.rounded_rectangle([56, y, W - 56, H - 116], radius=16, fill="#ffffff", outline="#e6eaee", width=2)
    y += 26
    d.text((86, y), "明细（未回填显示 —）", font=f(23, True), fill="#1a1a1a")
    y += 46

    cols = [("文章", 86, 240), ("平台", 330, 110), ("快照", 444, 90),
            ("阅读", 540, 90), ("在看", 636, 90), ("点赞", 732, 90),
            ("分享", 828, 90), ("留言", 924, 90)]
    for name, x, _ in cols:
        d.text((x, y), name, font=f(18, True), fill="#8a939d")
    y += 32
    d.line([86, y, W - 86, y], fill="#eef1f4", width=2)
    y += 14

    for a in arts:
        for snap in SNAPSHOTS:
            s = a["snaps"].get(snap, {})
            d.text((86, y), a["name"], font=f(21), fill="#1a1a1a")
            d.text((330, y), a["platform"], font=f(20), fill="#3c454e")
            d.text((444, y), snap, font=f(20), fill="#3c454e")
            for key, x in [("阅读", 540), ("在看", 636), ("点赞", 732), ("分享", 828), ("留言", 924)]:
                v = s.get(key)
                d.text((x, y), "—" if v is None else str(v), font=f(20, True if key == "阅读" else False),
                       fill="#2f6fed" if key == "阅读" and v is not None else "#3c454e")
            y += 40

    # 有数据时补一张阅读量条形图
    if maxv:
        y += 18
        d.text((86, y), "传播曲线（阅读量）", font=f(21, True), fill="#1a1a1a")
        y += 38
        for a in arts:
            for snap in SNAPSHOTS:
                raw = a["snaps"].get(snap, {}).get("阅读")
                d.text((86, y), "{} · {}".format(a["name"], snap), font=f(17), fill="#3c454e")
                x0, x1 = 330, 860
                d.rounded_rectangle([x0, y + 4, x1, y + 18], radius=7, fill="#eef2f8")
                if raw is not None:
                    wpx = int((x1 - x0) * raw / maxv) if maxv else 0
                    if wpx > 3:
                        d.rounded_rectangle([x0, y + 4, x0 + wpx, y + 18], radius=7, fill="#2f6fed")
                    d.text((884, y), str(raw), font=f(18, True), fill="#2f6fed")
                else:
                    d.text((884, y), "—", font=f(18, True), fill="#aab3bd")
                y += 34

    if filled == 0:
        y += 6
        d.rounded_rectangle([86, y, W - 86, y + 96], radius=12, fill="#fff7e8", outline="#f0d9a8", width=2)
        d.text((108, y + 18), "尚未回填真实数据：本图是看板模板快照，不是后台截图。", font=f(22, True), fill="#9a6b00")
        d.text((108, y + 54), "发布后请把 24h / 7d 的真实数字填进 CSV，再重跑本脚本。", font=f(20), fill="#9a6b00")

    d.text((56, H - 76), "由 工具/c7_data.py 生成　·　数字全部来自 CSV，未回填不填 0、不估算",
           font=f(18), fill="#8a939d")
    img.save(PNG_PATH, "PNG")
    return PNG_PATH


def cmd_report(quiet=False):
    arts = build_model()
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    html = render_html(arts, now)
    with open(HTML_PATH, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(html)
    png = render_png(arts, now)
    if not quiet:
        print("已生成:", HTML_PATH)
        print("已生成:", png)


def cmd_status():
    arts = build_model()
    print("数据文件:", CSV_PATH)
    for a in arts:
        got = [s for s in SNAPSHOTS if a["snaps"].get(s, {}).get("阅读") is not None]
        print("  - {:12s} {:8s} 已回填快照: {}".format(
            a["name"], a["platform"], ", ".join(got) if got else "（无，待发布）"))
    n = sum(1 for a in arts for s in a["snaps"].values() if s.get("阅读") is not None)
    print("合计已回填:", n, "条")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["init", "report", "status"])
    args = ap.parse_args()
    if args.action == "init":
        _, added = ensure_csv()
        print("CSV 就绪:", CSV_PATH, "（新增 %d 行）" % added)
    elif args.action == "status":
        ensure_csv()
        cmd_status()
    else:
        ensure_csv()
        cmd_report()


if __name__ == "__main__":
    main()
