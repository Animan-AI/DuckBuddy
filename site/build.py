#!/usr/bin/env python3
"""Build the DuckBuddy project page (GitHub Pages) into site/_site.

    pip install markdown==3.7 pymdown-extensions==10.16
    python site/build.py            # then open site/_site/index.html, or
    python -m http.server -d site/_site 8000

content/*.md and content/*.html are the pages: a front matter block (title, lead) and then the body,
Markdown or plain HTML. Each goes through template.html; Markdown pages get a table of contents from
their ## headings. The pictures come from docs/media, so the README and the site share one copy.
The workflow .github/workflows/pages.yml runs this on every push to main that touches either.
"""
import re
import shutil
from pathlib import Path

import markdown

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
OUT = HERE / "_site"
MEDIA = ["demo.gif", "wechat-group-2.png", "arch-software-zh.png", "arch-hardware-zh.png"]
IMAGE_URL = "https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r16"
R14_IMAGE_URL = "https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r14"
R8_IMAGE_URL = "https://github.com/Animan-AI/DuckBuddy/releases/tag/opi-image-r8"
LEGACY_IMAGE_URL = "https://pan.baidu.com/s/14wBtz3ptDRZAbFjLD1jfiQ?pwd=njvh"
NAV = [("index", "首页"), ("bom", "物料清单"), ("assembly", "组装说明"), ("tutorial", "新手教程")]


def front_matter(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    return meta, text[m.end():]


def manual_downloads() -> str:
    links = []
    for ext, label, css in (("pdf", "下载 PDF", "btn primary"), ("docx", "下载 Word", "btn")):
        file = f"downloads/duckbuddy-r16-assembly-guide.{ext}"
        mb = (HERE / file).stat().st_size / 1_000_000
        links.append(f'<a class="{css}" href="{file}" download>{label}（{mb:.1f} MB）</a>')
    return f"""<aside id="manual" class="card" aria-label="装机手册下载">
  <p><strong>DuckBuddy 从零装机与调试手册</strong> <span>r16 双机型版，61 页</span></p>
  <p>适用 HD-1910（2S）和 HL-2915（3S）。第 2 页按按钮查图，第 58 页可打印装机记录表。</p>
  <p class="cta">{' '.join(links)}</p>
</aside>"""


def render(path: Path) -> tuple[dict, str, str]:
    meta, body = front_matter(path.read_text(encoding="utf-8").replace("\r\n", "\n"))
    if "{{MANUAL_DOWNLOADS}}" in body:
        body = body.replace("{{MANUAL_DOWNLOADS}}", manual_downloads())
    if path.suffix != ".md":
        return meta, body, ""
    if path.name == "tutorial.md":
        guide = (REPO / "docs" / "robot" / "GETTING-STARTED-CN.md").read_text(encoding="utf-8")
        guide = guide.replace("https://animan-ai.github.io/DuckBuddy/tutorial.html#", "#")
        guide = guide.replace("https://animan-ai.github.io/DuckBuddy/assembly.html", "assembly.html")
        body = body.replace("{{GETTING_STARTED_GUIDE}}", guide.strip(), 1)
    # superfences: code blocks inside list items (a step's command), which fenced_code does not do
    md = markdown.Markdown(extensions=["tables", "pymdownx.superfences", "attr_list", "toc", "sane_lists"],
                           extension_configs={"toc": {"toc_depth": "2-2"}})
    html = md.convert(body)
    # tables scroll sideways on a phone instead of widening the page
    html = html.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    items = "".join(f'<li><a href="#{t["id"]}">{t["name"]}</a></li>'
                    for h1 in md.toc_tokens for t in (h1.get("children") or [h1]) if t["level"] == 2)
    toc = f'<nav class="toc" aria-label="目录"><p>目录</p><ol>{items}</ol></nav>' if items else ""
    return meta, html, toc


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "media").mkdir(parents=True)
    template = (HERE / "template.html").read_text(encoding="utf-8")
    image_link = (f'<a class="btn primary" href="{IMAGE_URL}">GitHub 下载 r16（推荐）</a> '
                  f'<a href="{R14_IMAGE_URL}">r14</a> · '
                  f'<a href="{R8_IMAGE_URL}">r8</a> · '
                  f'<a href="{LEGACY_IMAGE_URL}">百度网盘 r4</a>（提取码 <code>njvh</code>）')
    for page in sorted((HERE / "content").glob("*.*")):
        meta, body, toc = render(page)
        name = page.stem
        current = ' aria-current="page"'
        nav = "".join(f'<a href="{n}.html"{current if n == name else ""}>{label}</a>' for n, label in NAV)
        title = meta.get("title", "DuckBuddy")
        html = (template.replace("{{TITLE}}", title if name == "index" else f"{title} · DuckBuddy")
                .replace("{{DESCRIPTION}}", meta.get("lead", ""))
                .replace("{{NAV}}", nav)
                .replace("{{MAIN_CLASS}}", "home" if meta.get("home") else ("doc has-toc" if toc else "doc"))
                .replace("{{TOC}}", toc)
                .replace("{{BODY}}", body)
                .replace("{{IMAGE_LINK}}", image_link))
        (OUT / f"{name}.html").write_text(html, encoding="utf-8")
    for f in ["style.css", "favicon.svg"]:
        shutil.copy2(HERE / f, OUT / f)
    for f in MEDIA:
        shutil.copy2(REPO / "docs" / "media" / f, OUT / "media" / f)
    shutil.copytree(HERE / "img", OUT / "img")      # the site's own photos (assembly)
    shutil.copytree(HERE / "downloads", OUT / "downloads")
    shutil.copy2(REPO / "hardware/print/DuckBuddy_1910.3mf", OUT / "downloads/DuckBuddy_1910.3mf")
    shutil.copytree(HERE / "film", OUT / "film")
    shutil.copy2(REPO / "docs/media/film/cover.jpg", OUT / "film/share.jpg")
    (OUT / ".nojekyll").write_text("")
    print(f"built {OUT}")


if __name__ == "__main__":
    main()
