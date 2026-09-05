#!/usr/bin/env python3
"""把 SVG 內的 var(--sans) / var(--mono) 字型變數展開成實際字型堆疊。

`font: 600 14px var(--sans)` 這種簡寫在部分瀏覽器解析不到變數，
展開成字面值最保險。只處理 <svg> 內部，其餘 CSS 不動。
"""
import pathlib
import re

SANS = ('-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans TC",'
        '"PingFang TC","Microsoft JhengHei",system-ui,sans-serif')
MONO = ('"SFMono-Regular",Consolas,"Cascadia Mono","Liberation Mono",Menlo,monospace')

SRC = pathlib.Path(__file__).parent / "pages"
# 只處理 SVG 內的 <style> 區塊。展開後的字型堆疊本身含雙引號，
# 若誤套到 font-family="..." 這種 presentation attribute 上會產生巢狀引號而壞掉。
SVG_RE = re.compile(r"(<svg\b[^>]*>.*?</svg>)", re.S)
STYLE_RE = re.compile(r"(<style>)(.*?)(</style>)", re.S)


def fix(block: str) -> str:
    return STYLE_RE.sub(
        lambda m: m.group(1)
        + m.group(2).replace("var(--sans)", SANS).replace("var(--mono)", MONO)
        + m.group(3),
        block,
    )


changed = 0
for f in sorted(SRC.glob("*.html")):
    text = f.read_text(encoding="utf-8")
    new = SVG_RE.sub(lambda m: fix(m.group(0)), text)
    if new != text:
        f.write_text(new, encoding="utf-8")
        changed += 1
        print(f"  修正：{f.name}")
print(f"完成，共修改 {changed} 個檔案。")
