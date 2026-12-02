# -*- coding: utf-8 -*-
"""
C7 配图生成器
==============
一键生成：公众号封面图（首图 900x383 / 小图 400x400）+ 文章内嵌信息图。

只用 Pillow，不联网、不依赖任何在线服务，可离线复跑。

用法：
    python c7_assets.py            # 生成全部配图到 文章/配图/
    python c7_assets.py --list     # 只列出会生成哪些文件

设计原则（改配色只要改下面的 THEME）：
  - 不超过 3 种主色；正文类字号不小于 22px，保证手机端可读
  - 信息图里的每个数字都能在交付文档里找到出处，不编数据
"""

import os
import sys
import argparse

from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "文章", "配图")

FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"

THEME = {
    "ink": "#1a1a1a",
    "sub": "#5b6570",
    "line": "#e6eaee",
    "accent": "#2f6fed",
    "accent2": "#f0f4ff",
    "warm": "#e8663d",
}


def f(size, bold=False):
    path = FONT_BOLD if bold else FONT_REG
    return ImageFont.truetype(path, size, index=0)


def text_w(draw, s, font):
    box = draw.textbbox((0, 0), s, font=font)
    return box[2] - box[0]


def wrap(draw, s, font, max_w):
    """按像素宽度折行（中文按字切，英文按空格切）。"""
    lines, cur = [], ""
    for ch in s:
        trial = cur + ch
        if text_w(draw, trial, font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


def draw_lines(draw, xy, lines, font, fill, gap=1.45):
    x, y = xy
    step = int(font.size * gap)
    for i, ln in enumerate(lines):
        draw.text((x, y + i * step), ln, font=font, fill=fill)
    return y + len(lines) * step


def rounded(draw, box, r, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


# --------------------------------------------------------------------------- #
# 封面图
# --------------------------------------------------------------------------- #
def make_cover(title_lines, subtitle, tag, out_path, w, h, scale=1.0, title_size=40):
    """生成一张扁平化封面。w/h 为逻辑尺寸，内部按 scale 放大保证清晰度。

    title_lines 是**手工断好的行**（封面上的换行位置要人来定，自动折行容易断在奇怪的词上）；
    某一行太长时会自动缩字号，直到放得下。
    """
    W, H = int(w * scale), int(h * scale)
    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)

    # 左侧色块
    bar = int(10 * scale)
    d.rectangle([0, 0, bar, H], fill=THEME["accent"])
    # 右上角淡色几何装饰
    d.ellipse([W - int(220 * scale), -int(150 * scale), W + int(60 * scale), int(130 * scale)],
              fill="#f2f6ff")

    pad = int(46 * scale)
    max_w = W - pad * 2 - int(24 * scale)

    # 顶部标签
    y = int(50 * scale)
    ft = f(int(20 * scale), True)
    tw = text_w(d, tag, ft)
    rounded(d, [pad, y, pad + tw + int(26 * scale), y + int(38 * scale)],
            int(19 * scale), THEME["accent2"])
    d.text((pad + int(13 * scale), y + int(7 * scale)), tag, font=ft, fill=THEME["accent"])
    y += int(62 * scale)

    # 主标题：逐行放下，必要时缩字号
    size = int(title_size * scale)
    while size > int(20 * scale):
        fh = f(size, True)
        if max(text_w(d, ln, fh) for ln in title_lines) <= max_w:
            break
        size -= int(2 * scale)
    fh = f(size, True)
    step = int(size * 1.36)
    for ln in title_lines:
        d.text((pad, y), ln, font=fh, fill=THEME["ink"])
        y += step

    # 副标题
    y += int(10 * scale)
    fs = f(int(21 * scale))
    slines = wrap(d, subtitle, fs, max_w)[:2]
    for ln in slines:
        d.text((pad, y), ln, font=fs, fill=THEME["sub"])
        y += int(21 * 1.55 * scale)

    # 底部署名
    fb = f(int(19 * scale), True)
    d.text((pad, H - int(50 * scale)), "李瑞翔 ｜ 公众号「劳景川」", font=fb, fill=THEME["accent"])
    img.save(out_path, "PNG")
    return out_path


# --------------------------------------------------------------------------- #
# 信息图 1：长上下文的四种死法
# --------------------------------------------------------------------------- #
def make_context_failures(out_path):
    W, H = 1200, 800
    img = Image.new("RGB", (W, H), "#f7f9fc")
    d = ImageDraw.Draw(img)

    d.text((60, 52), "长上下文的四种「死法」", font=f(44, True), fill=THEME["ink"])
    d.text((60, 118), "同样一段错乱的上下文，会让模型以四种不同的方式出错", font=f(22), fill=THEME["sub"])

    items = [
        ("01  上下文污染", "#e8663d", "塞进一条错误信息，\n它会带着这个错误一路往下推。",
         "输出看着很顺，前提是错的"),
        ("02  上下文干扰", "#c9971a", "内容塞太多，它抓不住重点，\n开始漏掉关键约束。",
         "表现是「说了但它没照做」"),
        ("03  上下文混淆", "#2f6fed", "相似但不相关的内容太多，\n它开始张冠李戴。",
         "表现是「答得很像，但对象错了」"),
        ("04  上下文冲突", "#7a4fd0", "前后信息打架，\n它随便挑一个信。",
         "表现是「这次对，下次不对」"),
    ]

    cw, ch = 510, 250
    gap_x, gap_y = 40, 40
    x0, y0 = 60, 190
    for i, (title, color, body, foot) in enumerate(items):
        cx = x0 + (i % 2) * (cw + gap_x)
        cy = y0 + (i // 2) * (ch + gap_y)
        rounded(d, [cx, cy, cx + cw, cy + ch], 18, "#ffffff", THEME["line"], 2)
        d.rectangle([cx, cy, cx + 8, cy + ch], fill=color)
        d.text((cx + 34, cy + 28), title, font=f(30, True), fill=color)
        yy = cy + 78
        for ln in body.split("\n"):
            d.text((cx + 34, yy), ln, font=f(23), fill="#333a42")
            yy += 38
        d.text((cx + 34, cy + ch - 58), foot, font=f(19), fill=THEME["sub"])

    d.text((60, H - 42), "来源：Drew Breunig《How Long Contexts Fail》(2025-06) ／ 斯坦福 CS146S 必读材料之一",
           font=f(19), fill="#9aa4ae")
    img.save(out_path, "PNG")
    return out_path


# --------------------------------------------------------------------------- #
# 信息图 2：中文资料包覆盖范围
# --------------------------------------------------------------------------- #
def make_coverage(out_path):
    W, H = 1200, 780
    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, W, 150], fill=THEME["accent"])
    d.text((60, 42), "斯坦福 CS146S 中文资料包：我交付了什么", font=f(40, True), fill="#ffffff")
    d.text((60, 100), "每一个数字都能在仓库 README 里对上；缺口单独列出，没有凑数",
           font=f(20), fill="#dbe6ff")

    cards = [
        ("31", "篇课程文章", "有正文的 27 篇全部翻完\n另 3 篇壳页界面也已译出"),
        ("3", "个课程 PDF", "全部翻完\n中文 Markdown + 排版 PDF"),
        ("60", "条术语表", "全包统一译法\n先定术语，再动笔"),
        ("22", "个视频字幕", "未做（需联网 + 账号）\n如实登记为已知缺口"),
    ]
    cw, ch = 250, 260
    x0, y0, gap = 60, 210, 20
    for i, (num, label, desc) in enumerate(cards):
        cx = x0 + i * (cw + gap)
        muted = (i == 3)
        rounded(d, [cx, y0, cx + cw, y0 + ch], 16, "#f7f9fc" if not muted else "#fbf7f4",
                THEME["line"], 2)
        d.text((cx + 26, y0 + 26), num, font=f(64, True),
               fill=THEME["accent"] if not muted else "#c9a08c")
        d.text((cx + 26, y0 + 104), label, font=f(24, True), fill=THEME["ink"])
        yy = y0 + 150
        for ln in desc.split("\n"):
            d.text((cx + 26, yy), ln, font=f(18), fill=THEME["sub"])
            yy += 30

    # 底部三段说明
    rows = [
        ("已经公开的", "GitHub 仓库 cs146s-course-materials-zh（27 篇正文 + 3 个 PDF + 术语表）"),
        ("没有做的", "4 篇源站抓不到（0 字节 / 动态渲染 / 订阅墙 / 占位页），原样保留英文并登记"),
        ("这套流程可复跑", "换一门课只需替换「URL 清单 + 术语表」两样输入，脚本零改动"),
    ]
    y = 510
    for k, v in rows:
        d.rectangle([60, y + 10, 66, y + 66], fill=THEME["accent"])
        d.text((88, y), k, font=f(22, True), fill=THEME["accent"])
        d.text((88, y + 34), v, font=f(20), fill="#3c454e")
        y += 84

    img.save(out_path, "PNG")
    return out_path


# --------------------------------------------------------------------------- #
# 文章内嵌截图：裁掉深色背景 + 限宽，手机上才好看
# --------------------------------------------------------------------------- #
def trim_screenshots():
    """把 Word/WPS 截图外侧的深色背景裁掉，只留纸张区域并加白边。

    起因：原始截图是深色阅读器里截的，四周一大片黑。放在白底文章里很难看，
    手机上还会让人以为"图片加载坏了"。裁掉后文字占满宽度，可读性明显变好。
    """
    src_dir = os.path.join(OUT, "原图")
    jobs = [
        ("demo1_排版前_乱格式.png", "配图1_排版前_乱格式.png"),
        ("demo4_封面下划线修复后.png", "配图2_封面下划线修复后.png"),
        ("demo5_公文格式版.png", "配图3_公文格式版.png"),
    ]
    done = []
    for src, dst in jobs:
        sp = os.path.join(src_dir, src)
        if not os.path.exists(sp):
            print("跳过（原图不存在）:", sp)
            continue
        im = Image.open(sp).convert("RGB")
        # 找"亮"区域（纸张）的边界：任一分量 > 200 视为纸张
        g = im.convert("L").point(lambda v: 255 if v > 200 else 0)
        box = g.getbbox()
        if box:
            pad = 6
            box = (max(box[0] - pad, 0), max(box[1] - pad, 0),
                   min(box[2] + pad, im.width), min(box[3] + pad, im.height))
            im = im.crop(box)
        # 限宽 1100（公众号正文宽约 677px，2 倍图足够清晰，且不会把 HTML 撑到几 MB）
        maxw = 1100
        if im.width > maxw:
            im = im.resize((maxw, int(im.height * maxw / im.width)), Image.LANCZOS)
        # 加 12px 白边，避免贴边
        canvas = Image.new("RGB", (im.width + 24, im.height + 24), "#ffffff")
        canvas.paste(im, (12, 12))
        op = os.path.join(OUT, dst)
        canvas.save(op, "PNG", optimize=True)
        done.append((op, os.path.getsize(op)))
    return done


# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    jobs = [
        ("封面_文章1_首图.png",
         lambda p: make_cover(["我造了一份“格式全乱”的实验报告，", "3 分钟排完了 18 项格式要求"],
                              "不是「让 AI 帮我排版」，而是让它交出一张能逐项打勾的验收表",
                              "C7 · 实测记录", p, 900, 383, 2.0, title_size=38)),
        ("封面_文章1_小图.png",
         lambda p: make_cover(["“格式全乱”的", "实验报告"],
                              "3 分钟排完 18 项格式要求", "C7 · 复盘", p, 400, 400, 2.0, title_size=40)),
        ("封面_文章2_首图.png",
         lambda p: make_cover(["AI 编程最大的坑，", "不是它写错代码"],
                              "斯坦福 Vibe Coding 课的 31 篇必读，我逐篇翻成了中文",
                              "C7 · 深度解读", p, 900, 383, 2.0, title_size=40)),
        ("封面_文章2_小图.png",
         lambda p: make_cover(["AI 编程的", "最大坑"],
                              "不是它写错代码", "C7 · 深度", p, 400, 400, 2.0, title_size=44)),
        ("文章2_图1_长上下文四种死法.png", make_context_failures),
        ("文章2_图2_资料包覆盖范围.png", make_coverage),
    ]
    for name, fn in jobs:
        p = os.path.join(OUT, name)
        if args.list:
            print("将生成:", p)
            continue
        fn(p)
        print("已生成:", p, os.path.getsize(p), "bytes")

    if not args.list:
        for p, size in trim_screenshots():
            print("已处理（裁边+限宽）:", p, size, "bytes")


if __name__ == "__main__":
    main()
