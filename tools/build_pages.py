#!/usr/bin/env python3
"""Build the static GitHub Pages demo site directly from the DiffSeed CLI."""
import argparse
import hashlib
import html
import json
import os
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills" / "diffseed" / "scripts" / "diffseed.py"
CANDIDATE = ROOT / "skills" / "diffseed" / "assets" / "new.mjs"
REPO_URL = "https://github.com/antares-ethan/diffseed"
CANONICAL_CANDIDATE = "../../skills/diffseed/assets/new.mjs"

FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36" fill="none">'
    '<rect width="36" height="36" rx="10" fill="#193359"/>'
    '<path d="M10 27V9m0 11c9 0 14-3 14-10" stroke="#f7f5ed" stroke-width="2.6"/>'
    '<circle cx="10" cy="27" r="3" fill="#f7f5ed"/>'
    '<circle cx="10" cy="9" r="3" fill="#94caff"/>'
    '<circle cx="24" cy="10" r="4" fill="#ff7943"/>'
    "</svg>"
)
FAVICON_HREF = "data:image/svg+xml," + quote(FAVICON_SVG, safe="")

EXTRA_CSS = (
    ".header-meta{display:flex;align-items:center;gap:10px;flex-wrap:wrap;max-width:100%}"
    ".site-nav{display:inline-flex;align-items:center;gap:8px;flex-wrap:wrap}"
    ".nav-pill{display:inline-flex;align-items:center;gap:5px;min-height:36px;padding:6px 12px;"
    "border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--ink);"
    "text-decoration:none;font:600 13px/1.2 inherit;transition:background .16s,border-color .16s,transform .16s}"
    ".nav-pill:hover{background:#e7ebfa;border-color:#b3c4ed;transform:translateY(-1px)}"
    ".nav-pill:focus-visible,.site-foot a:focus-visible{outline:3px solid var(--blue);outline-offset:3px;border-radius:6px}"
    ".nav-repo{color:var(--blue)}"
    ".test-head{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;min-width:0}"
    ".test-hint{font-size:13px;line-height:1.6}"
    "#regressionTest,#fallbackTest{padding:18px 21px;background:#182337;color:#e9efed;border-radius:11px;"
    "font:13px/1.62 var(--mono);margin:12px 0;max-height:360px;overflow:auto;width:100%}"
    "#fallbackTest{min-height:170px}"
    ".site-foot{margin:10px 0 0;padding-top:14px;border-top:1px solid var(--line);font-size:13px;"
    "color:var(--mute);display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center}"
    ".site-foot a{color:var(--blue);font-weight:600;text-decoration:none}"
    ".site-foot a:hover{text-decoration:underline}"
    "@media(max-width:760px){.header-meta{width:100%;justify-content:space-between}"
    ".nav-pill{min-height:38px;padding:6px 10px;font-size:12px}"
    "#regressionTest,#fallbackTest{padding:13px;font-size:12px}}"
)

COPY_TEST_SCRIPT = (
    "<script>"
    '"use strict";'
    "(()=>{"
    'const btn=document.getElementById("copyTest"),box=document.getElementById("fallbackTest"),'
    'code=document.getElementById("regressionTest");'
    "if(!btn||!box||!code)return;"
    "const idle=btn.dataset.idle,done=btn.dataset.done;let tmr;"
    "btn.onclick=async()=>{"
    "const value=code.textContent+\"\\n\";"
    "try{await navigator.clipboard.writeText(value);btn.textContent=done;clearTimeout(tmr);"
    "tmr=setTimeout(()=>{btn.textContent=idle},1800)}"
    "catch{box.hidden=false;box.value=value;box.select()}"
    "};"
    "})();"
    "</script>"
)

COPY = {
    "en": {
        "title": "DiffSeed — Interactive Breakpoint Demo",
        "description": (
            "Interactive DiffSeed report: inspect the 768 px layout breakpoint, scrub input "
            "reduction steps, and copy the generated regression test."
        ),
        "nav_label": "Demo links",
        "alt_href": "./zh/",
        "alt_lang": "zh-CN",
        "alt_label": "简体中文",
        "test_title": "Generated regression test",
        "copy_idle": "Copy test",
        "copy_done": "Copied",
        "test_note": (
            "Passes on baseline (<code>old.mjs</code>) and fails on candidate "
            "(<code>new.mjs</code>) with observed <code>1</code> vs expected <code>2</code>."
        ),
        "foot_note": "Built directly from DiffSeed's CLI",
    },
    "zh": {
        "title": "DiffSeed — 交互演示",
        "description": (
            "DiffSeed 在线交互报告：对照 768 px 布局断点，拖动滑块回看输入精简过程，并复制生成的回归测试。"
        ),
        "nav_label": "演示链接",
        "alt_href": "../",
        "alt_lang": "en",
        "alt_label": "English",
        "test_title": "生成的回归测试",
        "copy_idle": "复制测试",
        "copy_done": "已复制",
        "test_note": (
            "在旧版（<code>old.mjs</code>）上通过，在新版（<code>new.mjs</code>）上因实际值 "
            "<code>1</code> 与期望值 <code>2</code> 不同而失败。"
        ),
        "foot_note": "由 DiffSeed CLI 直接生成",
    },
}


def replace_once(text, target, replacement):
    count = text.count(target)
    if count != 1:
        raise ValueError(f"Expected marker once, found {count}: {target!r}")
    return text.replace(target, replacement, 1)


def normalize_regression_test(test_code, out_dir):
    candidate = CANDIDATE.resolve()
    resolved_out = out_dir.resolve()
    if candidate.drive.casefold() != resolved_out.drive.casefold():
        emitted = candidate.as_posix()
    else:
        emitted = os.path.relpath(candidate, resolved_out).replace(os.sep, "/")
        if not emitted.startswith((".", "/")):
            emitted = "./" + emitted
    old_literal = json.dumps(emitted, ensure_ascii=True)
    new_literal = json.dumps(CANONICAL_CANDIDATE, ensure_ascii=True)
    return replace_once(test_code, old_literal, new_literal)


def enhance_page(page, test_code, lang):
    copy = COPY[lang]
    head_block = (
        f"<title>{html.escape(copy['title'])}</title>"
        f'<meta name="description" content="{html.escape(copy["description"], quote=True)}">'
        f'<link rel="icon" type="image/svg+xml" href="{FAVICON_HREF}">'
    )
    page = replace_once(page, "<title>DiffSeed</title>", head_block)
    page = replace_once(page, "</style>", EXTRA_CSS + "</style>")

    header_block = (
        '<div class="header-meta">'
        '<code id="subject"></code>'
        f'<nav class="site-nav" aria-label="{html.escape(copy["nav_label"], quote=True)}">'
        f'<a class="nav-pill" href="{copy["alt_href"]}" hreflang="{copy["alt_lang"]}">'
        f'{html.escape(copy["alt_label"])}</a>'
        f'<a class="nav-pill nav-repo" href="{REPO_URL}" target="_blank" rel="noopener noreferrer">'
        "GitHub &#8599;</a>"
        "</nav>"
        "</div></header>"
    )
    page = replace_once(page, '<code id="subject"></code></header>', header_block)

    test_slab = (
        '<div class="slab">'
        '<div class="row">'
        f'<div class="test-head"><h2>{html.escape(copy["test_title"])}</h2>'
        '<code class="note">regression.test.mjs</code></div>'
        f'<button class="dark" id="copyTest" type="button" '
        f'data-idle="{html.escape(copy["copy_idle"], quote=True)}" '
        f'data-done="{html.escape(copy["copy_done"], quote=True)}">'
        f'{html.escape(copy["copy_idle"])}</button>'
        "</div>"
        f'<pre id="regressionTest">{html.escape(test_code.rstrip(chr(10)), quote=False)}</pre>'
        '<textarea id="fallbackTest" aria-label="regression.test.mjs" hidden readonly></textarea>'
        f'<p class="test-hint">{copy["test_note"]}</p>'
        "</div>\n"
    )
    details_marker = '<details><summary id="rawTitle"></summary><pre id="all"></pre></details>'
    page = replace_once(page, details_marker, test_slab + details_marker)

    footer_block = (
        '<footer id="limits"></footer>\n'
        '<div class="site-foot">'
        f'<span>{html.escape(copy["foot_note"])}</span>'
        f'<a href="{REPO_URL}" target="_blank" rel="noopener noreferrer">github.com/antares-ethan/diffseed</a>'
        f'<a href="{copy["alt_href"]}" hreflang="{copy["alt_lang"]}">{html.escape(copy["alt_label"])}</a>'
        "</div>"
    )
    page = replace_once(page, '<footer id="limits"></footer>', footer_block)
    page = replace_once(page, "</body></html>", COPY_TEST_SCRIPT + "</body></html>")
    return page


def check_clean(page_bytes, lang, forbidden):
    if b"@@DATA@@" in page_bytes:
        raise ValueError("Unreplaced @@DATA@@ placeholder in demo output")
    if REPO_URL.encode("ascii") not in page_bytes:
        raise ValueError("Missing GitHub repository link")
    alt_href = COPY[lang]["alt_href"].encode("ascii")
    if f'href="{alt_href.decode("ascii")}"'.encode("ascii") not in page_bytes:
        raise ValueError("Missing relative language switch link")
    for secret in forbidden:
        for variant in {secret, secret.replace("\\", "/")}:
            if variant and variant.encode("utf-8") in page_bytes:
                raise ValueError(f"Path leaked into Pages output: {variant}")


def build(out_dir):
    if out_dir.exists() or out_dir.is_symlink():
        raise ValueError("Output exists. Choose a new directory.")
    outputs = {".nojekyll": b""}
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        forbidden = [str(work), str(work.resolve()), str(ROOT), str(ROOT.resolve())]
        for lang, rel in (("en", "index.html"), ("zh", "zh/index.html")):
            demo_dir = work / f"demo-{lang}"
            run(
                [sys.executable, str(CLI), "demo", "--lang", lang, "--out", str(demo_dir)],
                check=True,
                capture_output=True,
                text=True,
            )
            raw_html = (demo_dir / "index.html").read_text(encoding="utf-8")
            raw_test = (demo_dir / "regression.test.mjs").read_text(encoding="utf-8")
            clean_test = normalize_regression_test(raw_test, demo_dir)
            page_bytes = enhance_page(raw_html, clean_test, lang).encode("utf-8")
            check_clean(page_bytes, lang, forbidden)
            outputs[rel] = page_bytes
    out_dir.mkdir(parents=True)
    total = 0
    for rel, data in outputs.items():
        dest = out_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        total += len(data)
        print(f"{hashlib.sha256(data).hexdigest()}  {len(data):6d}  {rel}")
    print(f"Total: {total} bytes across {len(outputs)} files in {out_dir}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "artifacts" / "site",
        help="New output directory for the GitHub Pages artifact",
    )
    args = parser.parse_args()
    build(args.out)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        print(f"build_pages: {error}", file=sys.stderr)
        sys.exit(2)
