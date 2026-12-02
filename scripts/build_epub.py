#!/usr/bin/env python3
"""
Stage 3: Build Kindle-ready EPUB 3 (with EPUB 2 NCX fallback) from the base HTML manifest.
"""

import argparse
import html as html_lib
import json
import mimetypes
import os
import re
import uuid
import zipfile
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK_CONFIG_PATH = os.path.join(BASE_DIR, "book.json")
EPUB_CSS_PATH = os.path.join(BASE_DIR, "templates", "epub.css")
OUTPUT_HTML_ROOT = os.path.join(BASE_DIR, "output", "html")
OUTPUT_EPUB_ROOT = os.path.join(BASE_DIR, "output", "epub")


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def read_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def clean_for_xhtml(html_body):
    text = html_body.replace("&nbsp;", "&#160;")
    text = text.replace('src="images/', 'src="../images/')
    text = re.sub(r"<img\b([^>]*?)(?<!/)>", r"<img\1/>", text)
    text = re.sub(r"<br\s*>", "<br/>", text)
    text = re.sub(r"<hr\s*>", "<hr/>", text)
    return text


def guess_mime(filename):
    mime, _ = mimetypes.guess_type(filename)
    return mime or "image/png"


def build_language_epub(config, lang):
    manifest_path = os.path.join(OUTPUT_HTML_ROOT, "manifests", f"{lang}.json")
    if not os.path.exists(manifest_path):
        raise FileNotFoundError(f"HTML manifest not found: {manifest_path}. Run build_html.py first.")

    os.makedirs(OUTPUT_EPUB_ROOT, exist_ok=True)
    manifest = load_json(manifest_path)
    lang_cfg = config["languages"][lang]
    ui = lang_cfg["ui"]
    css_content = read_text(EPUB_CSS_PATH)

    slug = config.get("slug", "book")
    book_title = lang_cfg["title"]
    subtitle = lang_cfg.get("subtitle", "")
    author = config.get("author", "")
    publisher = config.get("publisher", "")
    year = str(config.get("year", "2026"))
    rights = lang_cfg.get("rights", "")
    text_dir = lang_cfg.get("dir", "ltr")

    book_id = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_DNS, f'{slug}.{lang}')}"
    mod_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    html_images_dir = os.path.join(OUTPUT_HTML_ROOT, "images")
    cover_filename = config.get("cover_image", "cover.png")
    cover_path = os.path.join(html_images_dir, cover_filename)
    has_cover = bool(cover_filename and os.path.exists(cover_path))

    docs = []

    if has_cover:
        docs.append({
            "id": "cover",
            "href": "text/cover.xhtml",
            "title": ui["cover"],
            "is_linear": "yes",
            "in_toc": False,
            "content": f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{lang}" lang="{lang}" dir="{text_dir}">
<head>
    <title>{html_lib.escape(ui['cover'])}</title>
    <link rel="stylesheet" type="text/css" href="../styles/stylesheet.css"/>
</head>
<body class="cover-page">
    <div><img src="../images/{cover_filename}" alt="{html_lib.escape(book_title)}" class="cover-img"/></div>
</body>
</html>""",
        })

    docs.append({
        "id": "titlepage",
        "href": "text/titlepage.xhtml",
        "title": ui["title_page"],
        "is_linear": "yes",
        "in_toc": False,
        "content": f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{lang}" lang="{lang}" dir="{text_dir}">
<head>
    <title>{html_lib.escape(book_title)}</title>
    <link rel="stylesheet" type="text/css" href="../styles/stylesheet.css"/>
</head>
<body>
    <div class="title-page">
        <h1>{html_lib.escape(book_title)}</h1>
        <div class="subtitle">{html_lib.escape(subtitle)}</div>
        <div class="author">{html_lib.escape(author)}</div>
    </div>
</body>
</html>""",
    })

    docs.append({
        "id": "copyright",
        "href": "text/copyright.xhtml",
        "title": ui["copyright"],
        "is_linear": "yes",
        "in_toc": False,
        "content": f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{lang}" lang="{lang}" dir="{text_dir}">
<head>
    <title>{html_lib.escape(ui['copyright'])}</title>
    <link rel="stylesheet" type="text/css" href="../styles/stylesheet.css"/>
</head>
<body>
    <div class="copyright-page">
        <p><strong>{html_lib.escape(book_title)}</strong></p>
        <p><em>{html_lib.escape(subtitle)}</em></p>
        <p>&#169; {html_lib.escape(year)} {html_lib.escape(author)}</p>
        <p>{html_lib.escape(rights)}</p>
    </div>
</body>
</html>""",
    })

    referenced_images = set()
    first_chapter_href = None

    for idx, ch in enumerate(manifest["chapters"]):
        title_esc = html_lib.escape(ch["title"])
        body_xhtml = clean_for_xhtml(ch["body_html"])

        hero_xhtml = ""
        if ch.get("image"):
            referenced_images.add(ch["image"])
            cap_xhtml = f'<p class="caption">{html_lib.escape(ch.get("caption", ""))}</p>' if ch.get("caption") else ""
            hero_xhtml = (
                f'<div class="chapter-illustration">\n'
                f'    <img src="../images/{ch["image"]}" alt="{title_esc}"/>\n'
                f'    {cap_xhtml}\n'
                f'</div>'
            )

        for inline_img in re.findall(r'src="\.\./images/([^"]+)"', body_xhtml):
            referenced_images.add(inline_img)

        doc_id = f"chap_{idx:02d}"
        doc_href = f"text/{doc_id}.xhtml"
        if first_chapter_href is None:
            first_chapter_href = doc_href

        doc_content = f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{lang}" lang="{lang}" dir="{text_dir}">
<head>
    <title>{title_esc}</title>
    <link rel="stylesheet" type="text/css" href="../styles/stylesheet.css"/>
</head>
<body>
    <h1>{title_esc}</h1>
    {hero_xhtml}
    <div class="chapter-body">
        {body_xhtml}
    </div>
</body>
</html>"""

        docs.append({
            "id": doc_id,
            "href": doc_href,
            "title": ch["title"],
            "is_linear": "yes",
            "in_toc": True,
            "content": doc_content,
        })

    first_chapter_href = first_chapter_href or "text/titlepage.xhtml"

    # EPUB 3 Navigation Document
    nav_items = "\n".join(
        f'        <li><a href="{d["href"]}">{html_lib.escape(d["title"])}</a></li>'
        for d in docs
        if d.get("in_toc")
    )
    cover_landmark = f'            <li><a epub:type="cover" href="text/cover.xhtml">{html_lib.escape(ui["cover"])}</a></li>\n' if has_cover else ""
    nav_content = f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{lang}" lang="{lang}" dir="{text_dir}">
<head>
    <title>{html_lib.escape(ui['toc'])}</title>
    <link rel="stylesheet" type="text/css" href="../styles/stylesheet.css"/>
</head>
<body>
    <nav epub:type="toc" id="toc">
        <h1>{html_lib.escape(ui['toc'])}</h1>
        <ol>
{nav_items}
        </ol>
    </nav>
    <nav epub:type="landmarks" hidden="">
        <ol>
{cover_landmark}            <li><a epub:type="toc" href="nav.xhtml">{html_lib.escape(ui['toc'])}</a></li>
            <li><a epub:type="bodymatter" href="{first_chapter_href}">{html_lib.escape(ui['begin_reading'])}</a></li>
        </ol>
    </nav>
</body>
</html>"""

    # EPUB 2 NCX for legacy Kindle compatibility
    ncx_points = []
    for play_order, d in enumerate([doc for doc in docs if doc.get("in_toc")], start=1):
        ncx_points.append(
            f'    <navPoint id="navPoint-{play_order}" playOrder="{play_order}">\n'
            f'      <navLabel><text>{html_lib.escape(d["title"])}</text></navLabel>\n'
            f'      <content src="{d["href"]}"/>\n'
            f'    </navPoint>'
        )
    toc_ncx = f"""<?xml version="1.0" encoding="utf-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
  <head>
    <meta name="dtb:uid" content="{book_id}"/>
    <meta name="dtb:depth" content="1"/>
    <meta name="dtb:totalPageCount" content="0"/>
    <meta name="dtb:maxPageNumber" content="0"/>
  </head>
  <docTitle><text>{html_lib.escape(book_title)}</text></docTitle>
  <docAuthor><text>{html_lib.escape(author)}</text></docAuthor>
  <navMap>
{chr(10).join(ncx_points)}
  </navMap>
</ncx>"""

    # Manifest & Spine
    manifest_items = [
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
        '<item id="css" href="styles/stylesheet.css" media-type="text/css"/>',
    ]
    if has_cover:
        manifest_items.append(
            f'<item id="cover-image" href="images/{cover_filename}" media-type="{guess_mime(cover_filename)}" properties="cover-image"/>'
        )
    for d in docs:
        manifest_items.append(f'<item id="{d["id"]}" href="{d["href"]}" media-type="application/xhtml+xml"/>')

    img_counter = 0
    for img_name in sorted(referenced_images):
        if has_cover and img_name == cover_filename:
            continue
        if os.path.exists(os.path.join(html_images_dir, img_name)):
            manifest_items.append(
                f'<item id="img_{img_counter:03d}" href="images/{img_name}" media-type="{guess_mime(img_name)}"/>'
            )
            img_counter += 1

    spine_items = [f'<itemref idref="{d["id"]}" linear="{d["is_linear"]}"/>' for d in docs]
    cover_meta = '\n    <meta name="cover" content="cover-image"/>' if has_cover else ""
    cover_guide = f'\n    <reference type="cover" title="{html_lib.escape(ui["cover"])}" href="text/cover.xhtml"/>' if has_cover else ""

    content_opf = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" unique-identifier="BookID" version="3.0" xml:lang="{lang}">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="BookID">{book_id}</dc:identifier>
    <dc:title>{html_lib.escape(book_title)}</dc:title>
    <dc:creator>{html_lib.escape(author)}</dc:creator>
    <dc:language>{lang}</dc:language>
    <dc:publisher>{html_lib.escape(publisher)}</dc:publisher>
    <dc:rights>&#169; {html_lib.escape(year)} {html_lib.escape(author)}. {html_lib.escape(rights)}</dc:rights>
    <dc:description>{html_lib.escape(subtitle)}</dc:description>
    <meta property="dcterms:modified">{mod_time}</meta>{cover_meta}
  </metadata>
  <manifest>
    {chr(10).join("    " + item for item in manifest_items).strip()}
  </manifest>
  <spine toc="ncx">
    {chr(10).join("    " + item for item in spine_items).strip()}
  </spine>
  <guide>{cover_guide}
    <reference type="toc" title="{html_lib.escape(ui['toc'])}" href="nav.xhtml"/>
    <reference type="text" title="{html_lib.escape(ui['begin_reading'])}" href="{first_chapter_href}"/>
  </guide>
</package>"""

    epub_path = os.path.join(OUTPUT_EPUB_ROOT, f"{slug}_{lang}.epub")
    with zipfile.ZipFile(epub_path, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr(
            "META-INF/container.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
    <rootfiles>
        <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
    </rootfiles>
</container>""",
            compress_type=zipfile.ZIP_DEFLATED,
        )
        zf.writestr("OEBPS/content.opf", content_opf, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/nav.xhtml", nav_content, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/toc.ncx", toc_ncx, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/styles/stylesheet.css", css_content, compress_type=zipfile.ZIP_DEFLATED)

        for d in docs:
            zf.writestr(f"OEBPS/{d['href']}", d["content"], compress_type=zipfile.ZIP_DEFLATED)

        if has_cover:
            zf.write(cover_path, f"OEBPS/images/{cover_filename}", compress_type=zipfile.ZIP_DEFLATED)

        for img_name in sorted(referenced_images):
            if has_cover and img_name == cover_filename:
                continue
            img_path = os.path.join(html_images_dir, img_name)
            if os.path.exists(img_path):
                zf.write(img_path, f"OEBPS/images/{img_name}", compress_type=zipfile.ZIP_DEFLATED)

    print(f"[EPUB] Generated ({lang}) -> {epub_path} ({os.path.getsize(epub_path)} bytes)")
    return epub_path


def build_epub(target_lang=None):
    config = load_json(BOOK_CONFIG_PATH)
    langs = [target_lang] if target_lang else config.get("active_languages", ["es", "en"])
    for lang in langs:
        build_language_epub(config, lang)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build Kindle-ready EPUB 3 editions from HTML manifest.")
    parser.add_argument("--lang", help="Build only a specific language code (e.g., es, en)")
    args = parser.parse_args()
    build_epub(args.lang)
