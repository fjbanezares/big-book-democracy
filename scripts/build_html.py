#!/usr/bin/env python3
"""
Stage 1: Build the unified multilingual HTML edition (Libro del Karma architecture).
- Single HTML file per chapter containing all active languages toggled via JS/CSS.
- Single independent sidebar menu populated dynamically by shared/script.js (never duplicated).
- Only active language flags shown (e.g. ES & EN for now; scales automatically from book.json).
- Subtle Linktree footer instead of draft notices.
- Also writes per-language manifests in output/html/manifests/<lang>.json for LaTeX & EPUB stages.
"""

import argparse
import html as html_lib
import json
import os
import re
import shutil
import markdown

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK_CONFIG_PATH = os.path.join(BASE_DIR, "book.json")
INPUT_DIR = os.path.join(BASE_DIR, "input")
IMAGES_SRC_DIR = os.path.join(INPUT_DIR, "images")
TEMPLATE_HTML_PATH = os.path.join(BASE_DIR, "templates", "template.html")
TEMPLATE_CSS_PATH = os.path.join(BASE_DIR, "templates", "shared_style.css")
TEMPLATE_LINKTREE_PATH = os.path.join(BASE_DIR, "templates", "linktree.html")
OUTPUT_HTML_ROOT = os.path.join(BASE_DIR, "output", "html")


def load_config():
    with open(BOOK_CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def read_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def write_text(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def parse_source_file(filepath):
    """Parse a .md or .txt file into (title, body_html)."""
    raw = read_text(filepath).replace("\r\n", "\n").strip()
    ext = os.path.splitext(filepath)[1].lower()
    lines = raw.split("\n")

    title = os.path.splitext(os.path.basename(filepath))[0]
    body_md = raw

    if lines:
        first_line = lines[0].strip()
        if first_line.startswith("# "):
            title = first_line[2:].strip()
            body_md = "\n".join(lines[1:]).strip()
        elif ext == ".txt" and first_line:
            title = first_line
            body_md = "\n".join(lines[1:]).strip()

    if ext == ".txt":
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body_md) if p.strip()]
        body_md = "\n\n".join(paragraphs)

    body_html = markdown.markdown(body_md, extensions=["extra"])
    return title, body_html


def copy_images(dest_images_dir):
    os.makedirs(dest_images_dir, exist_ok=True)
    if not os.path.exists(IMAGES_SRC_DIR):
        return
    for name in os.listdir(IMAGES_SRC_DIR):
        src = os.path.join(IMAGES_SRC_DIR, name)
        if os.path.isfile(src) and not name.startswith("."):
            shutil.copy2(src, os.path.join(dest_images_dir, name))


def build_shared_css(config, active_langs):
    theme = config.get("theme", {})
    css = read_text(TEMPLATE_CSS_PATH)

    lang_rules = ",\n".join(f"body:not(.lang-{code}) .{code}" for code in active_langs)
    lang_visibility_css = f"{lang_rules} {{\n    display: none !important;\n}}"

    replacements = {
        "{{COLOR_BG}}": theme.get("bg", "#0b0b0b"),
        "{{COLOR_CARD_BG}}": theme.get("card_bg", "#141414"),
        "{{COLOR_TEXT}}": theme.get("text", "#f0f0f0"),
        "{{COLOR_ACCENT}}": theme.get("accent", "#c5a059"),
        "{{COLOR_ACCENT_HOVER}}": theme.get("accent_hover", "#e0bc7a"),
        "{{LANG_VISIBILITY_CSS}}": lang_visibility_css,
    }
    for k, v in replacements.items():
        css = css.replace(k, v)

    write_text(os.path.join(OUTPUT_HTML_ROOT, "shared", "style.css"), css)


def build_shared_script(config, active_langs, chapters_meta):
    default_lang = config.get("default_language", active_langs[0])
    slug = config.get("slug", "book")

    nav_entries = []
    # First entry: Library home
    lib_entry = {"icon": "☰", "href": "index.html"}
    for lang in active_langs:
        lib_entry[lang] = config["languages"][lang]["ui"].get("library", "Library")
    nav_entries.append(lib_entry)

    for ch in chapters_meta:
        entry = {"icon": ch["icon"], "href": ch["html_file"]}
        for lang in active_langs:
            entry[lang] = ch["nav_labels"].get(lang) or ch["titles"].get(lang) or ch["id"]
        nav_entries.append(entry)

    lang_info = {
        lang: {
            "flag": config["languages"][lang].get("flag", ""),
            "label": config["languages"][lang].get("name", lang.upper()),
            "dir": config["languages"][lang].get("dir", "ltr"),
        }
        for lang in active_langs
    }

    lang_regex = "|".join(re.escape(l) for l in active_langs)

    js = f"""/* ═══════════════════════════════════════════════════════
   SINGLE SOURCE OF TRUTH FOR SIDEBAR & MULTILINGUAL SWITCH
   Generated automatically from book.json
   ═══════════════════════════════════════════════════════ */
const BOOK_CHAPTERS = {json.dumps(nav_entries, ensure_ascii=False, indent=2)};

const LANG_INFO = {json.dumps(lang_info, ensure_ascii=False, indent=2)};

const STORAGE_LANG_KEY = {json.dumps(slug + "_lang")};
const STORAGE_SIDEBAR_KEY = {json.dumps(slug + "_sidebar_collapsed")};
const DEFAULT_LANG = {json.dumps(default_lang)};

document.addEventListener('DOMContentLoaded', () => {{
    renderSidebarNav();
    initNavigation();
    initLanguage();
    initScroll();
}});

function renderSidebarNav() {{
    const nav = document.querySelector('.sidebar-nav');
    if (!nav) return;

    const itemsHtml = BOOK_CHAPTERS.map(ch => {{
        const spans = Object.keys(LANG_INFO).map(code => {{
            const label = (ch[code] || ch[DEFAULT_LANG] || '').replace(/</g, '&lt;').replace(/>/g, '&gt;');
            return `<span class="${{code}}">${{label}}</span>`;
        }}).join('');
        return `<div class="nav-item"><a class="nav-link" href="${{ch.href}}"><i>${{ch.icon}}</i>${{spans}}</a></div>`;
    }}).join('');

    nav.innerHTML = itemsHtml;
}}

function initNavigation() {{
    const body = document.body;
    const toggleBtns = document.querySelectorAll('.toggle-btn');
    const overlay = document.querySelector('.sidebar-overlay');
    const langTrigger = document.querySelector('.lang-current-trigger');
    const langMenu = document.querySelector('.lang-dropdown-menu');

    const isCollapsed = localStorage.getItem(STORAGE_SIDEBAR_KEY) === 'true';
    if (window.innerWidth > 1024 && isCollapsed) {{
        body.classList.add('sidebar-collapsed');
    }}

    toggleBtns.forEach(btn => {{
        btn.addEventListener('click', (e) => {{
            e.stopPropagation();
            if (window.innerWidth <= 1024) {{
                body.classList.toggle('sidebar-open');
            }} else {{
                body.classList.toggle('sidebar-collapsed');
                localStorage.setItem(STORAGE_SIDEBAR_KEY, body.classList.contains('sidebar-collapsed'));
            }}
        }});
    }});

    if (langTrigger && langMenu) {{
        langTrigger.addEventListener('click', (e) => {{
            e.stopPropagation();
            langMenu.classList.toggle('show');
        }});
    }}

    document.addEventListener('click', () => {{
        if (langMenu) langMenu.classList.remove('show');
    }});

    if (overlay) {{
        overlay.addEventListener('click', () => {{
            body.classList.remove('sidebar-open');
        }});
    }}

    updateActiveNavLink();
}}

function updateActiveNavLink() {{
    const currentFile = window.location.pathname.split('/').pop() || 'index.html';
    document.querySelectorAll('.nav-link').forEach(link => {{
        const hrefBase = (link.getAttribute('href') || '').split('?')[0];
        link.classList.toggle('active', hrefBase === currentFile);
    }});
}}

function initLanguage() {{
    const urlParams = new URLSearchParams(window.location.search);
    let lang = urlParams.get('lang') || localStorage.getItem(STORAGE_LANG_KEY) || DEFAULT_LANG;
    if (!LANG_INFO[lang]) lang = DEFAULT_LANG;
    setLanguage(lang);
}}

function setLanguage(lang) {{
    if (!LANG_INFO[lang]) lang = DEFAULT_LANG;
    document.body.className = document.body.className.replace(/\\blang-({lang_regex})\\b/g, '').trim() + ` lang-${{lang}}`;
    document.documentElement.lang = lang;
    document.documentElement.dir = LANG_INFO[lang].dir || 'ltr';
    localStorage.setItem(STORAGE_LANG_KEY, lang);

    const trigger = document.querySelector('.lang-current-trigger');
    if (trigger) {{
        trigger.innerHTML = `<span class="flag">${{LANG_INFO[lang].flag}}</span> <span>${{LANG_INFO[lang].label}}</span>`;
    }}

    document.querySelectorAll('.lang-opt').forEach(opt => {{
        opt.classList.toggle('active', opt.getAttribute('data-lang') === lang);
    }});

    const links = document.querySelectorAll('.nav-link, .logo-link, .chapter-card, .library-quick-link, .pager-link, .linktree-subtle a');
    links.forEach(link => {{
        const href = link.getAttribute('href');
        if (!href || href.startsWith('#') || href.startsWith('http://') || href.startsWith('https://') || href.startsWith('mailto:')) return;
        const base = href.split('?')[0];
        link.setAttribute('href', `${{base}}?lang=${{lang}}`);
    }});
}}

function initScroll() {{
    const progress = document.querySelector('.scroll-progress');
    if (!progress) return;
    const handleScroll = () => {{
        const winH = document.documentElement.scrollHeight - document.documentElement.clientHeight;
        const pct = winH > 0 ? (window.scrollY / winH) * 100 : 0;
        progress.style.width = `${{pct}}%`;
    }};
    window.addEventListener('scroll', handleScroll);
    handleScroll();
}}
"""
    write_text(os.path.join(OUTPUT_HTML_ROOT, "shared", "script.js"), js)


def make_lang_spans(config, active_langs, extractor):
    return "".join(
        f'<span class="{code}">{html_lib.escape(extractor(code))}</span>'
        for code in active_langs
    )


def make_lang_options(config, active_langs):
    opts = []
    for code in active_langs:
        cfg = config["languages"][code]
        opts.append(
            f'<div class="lang-opt" data-lang="{code}" onclick="setLanguage(\'{code}\')">'
            f'<span class="flag">{cfg.get("flag", "")}</span> {html_lib.escape(cfg.get("name", code))}</div>'
        )
    return "\n                    ".join(opts)


def make_linktree_block(config, active_langs):
    lt_url = config.get("linktree_url", "linktree.html")
    lines = []
    for code in active_langs:
        ui = config["languages"][code]["ui"]
        prefix = html_lib.escape(ui.get("linktree_prefix", ""))
        label = html_lib.escape(ui.get("linktree_label", "Linktree"))
        lines.append(f'<p class="{code}">{prefix} <a href="{lt_url}">{label}</a>.</p>')
    return "\n            ".join(lines)


def build_library_index(config, active_langs, chapters_meta):
    default_lang = config.get("default_language", active_langs[0])
    default_cfg = config["languages"][default_lang]

    book_titles = make_lang_spans(config, active_langs, lambda c: config["languages"][c]["title"])
    book_subtitles = make_lang_spans(config, active_langs, lambda c: config["languages"][c].get("subtitle", ""))
    lang_options = make_lang_options(config, active_langs)
    linktree_block = make_linktree_block(config, active_langs)

    cards = []
    for ch in chapters_meta:
        title_spans = make_lang_spans(config, active_langs, lambda c, ch=ch: ch["titles"].get(c, ch["id"]))
        cards.append(
            f'<a class="chapter-card" href="{ch["html_file"]}">\n'
            f'    <div class="chapter-card-num">{html_lib.escape(str(ch["icon"]))}</div>\n'
            f'    <div class="chapter-card-title">{title_spans}</div>\n'
            f'</a>'
        )

    index_html = f"""<!DOCTYPE html>
<html lang="{default_lang}">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{html_lib.escape(default_cfg["title"])}</title>
    <link rel="stylesheet" href="shared/style.css">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@400;700&family=EB+Garamond:ital,wght@0,400;0,700;1,400&family=Inter:wght@300;400;500;600&display=swap" rel="stylesheet">
</head>

<body class="library-page lang-{default_lang}">
    <div class="scroll-progress"></div>

    <main class="main-content">
        <div class="top-header-controls">
            <div class="lang-selector-elegant">
                <button class="lang-current-trigger" type="button">
                    <span class="flag">{default_cfg.get("flag", "")}</span> <span>{html_lib.escape(default_cfg.get("name", ""))}</span>
                </button>
                <div class="lang-dropdown-menu">
                    {lang_options}
                </div>
            </div>
        </div>

        <section class="library-hero">
            <h1>{book_titles}</h1>
            <p>{book_subtitles}</p>
        </section>

        <section class="library-grid">
            {chr(10).join(cards)}
        </section>

        <div class="linktree-subtle">
            {linktree_block}
        </div>
    </main>

    <script src="shared/script.js"></script>
</body>

</html>
"""
    write_text(os.path.join(OUTPUT_HTML_ROOT, "index.html"), index_html)


def build_linktree_page(config, active_langs):
    default_lang = config.get("default_language", active_langs[0])
    default_cfg = config["languages"][default_lang]
    tpl = read_text(TEMPLATE_LINKTREE_PATH)

    replacements = {
        "{{DEFAULT_LANG}}": default_lang,
        "{{BOOK_TITLE}}": html_lib.escape(default_cfg["title"]),
        "{{DEFAULT_FLAG}}": default_cfg.get("flag", ""),
        "{{DEFAULT_LANG_NAME}}": html_lib.escape(default_cfg.get("name", "")),
        "{{LIBRARY_LABELS_HTML}}": make_lang_spans(config, active_langs, lambda c: config["languages"][c]["ui"].get("library", "Library")),
        "{{LANG_OPTIONS_HTML}}": make_lang_options(config, active_langs),
        "{{BOOK_TITLES_HTML}}": make_lang_spans(config, active_langs, lambda c: config["languages"][c]["title"]),
        "{{BOOK_SUBTITLES_HTML}}": make_lang_spans(config, active_langs, lambda c: config["languages"][c].get("subtitle", "")),
        "{{WEBSITE}}": config.get("website", "#"),
    }
    for k, v in replacements.items():
        tpl = tpl.replace(k, v)
    write_text(os.path.join(OUTPUT_HTML_ROOT, "linktree.html"), tpl)


def build_html(target_lang=None):
    config = load_config()
    active_langs = config.get("active_languages", ["es", "en"])
    default_lang = config.get("default_language", active_langs[0])
    default_cfg = config["languages"][default_lang]

    os.makedirs(OUTPUT_HTML_ROOT, exist_ok=True)
    out_images_dir = os.path.join(OUTPUT_HTML_ROOT, "images")
    copy_images(out_images_dir)

    template = read_text(TEMPLATE_HTML_PATH)
    chapters_cfg = config.get("chapters", [])

    # Parse all chapters across all active languages
    chapters_meta = []
    per_lang_manifests = {lang: [] for lang in active_langs}

    for idx, ch in enumerate(chapters_cfg):
        ch_id = ch["id"]
        html_file = f"{ch_id}.html"
        image_file = ch.get("image", "")
        image_exists = bool(image_file and os.path.exists(os.path.join(out_images_dir, image_file)))

        titles = {}
        bodies = {}
        captions = {}

        for lang in active_langs:
            fname = ch.get("files", {}).get(lang)
            if not fname:
                continue
            fpath = os.path.join(INPUT_DIR, lang, fname)
            if not os.path.exists(fpath):
                print(f"[WARN] Missing source file for '{lang}': {fpath}")
                continue
            title, body_html = parse_source_file(fpath)
            titles[lang] = title
            bodies[lang] = body_html
            captions[lang] = ch.get("captions", {}).get(lang, "") if image_exists else ""

            per_lang_manifests[lang].append({
                "index": idx,
                "id": ch_id,
                "type": ch.get("type", "chapter"),
                "source_file": fname,
                "html_file": html_file,
                "title": title,
                "body_html": body_html,
                "image": image_file if image_exists else "",
                "caption": captions[lang],
            })

        chapters_meta.append({
            "index": idx,
            "id": ch_id,
            "icon": ch.get("icon", str(idx)),
            "html_file": html_file,
            "nav_labels": ch.get("nav_labels", {}),
            "titles": titles,
            "bodies": bodies,
            "image": image_file if image_exists else "",
            "captions": captions,
        })

    # Shared assets (single CSS + single independent sidebar JS)
    build_shared_css(config, active_langs)
    build_shared_script(config, active_langs, chapters_meta)
    build_library_index(config, active_langs, chapters_meta)
    build_linktree_page(config, active_langs)

    library_labels_html = make_lang_spans(
        config, active_langs, lambda c: config["languages"][c]["ui"].get("library", "Library")
    )
    lang_options_html = make_lang_options(config, active_langs)
    linktree_block = make_linktree_block(config, active_langs)

    # Render each unified multilingual chapter HTML
    for idx, ch in enumerate(chapters_meta):
        hero_section = ""
        if ch["image"]:
            cap_spans = make_lang_spans(config, active_langs, lambda c, ch=ch: ch["captions"].get(c, ""))
            has_any_cap = any(ch["captions"].get(c) for c in active_langs)
            figcaption = f"<figcaption>{cap_spans}</figcaption>" if has_any_cap else ""
            alt_text = html_lib.escape(ch["titles"].get(default_lang, ch["id"]))
            hero_section = (
                f'<section class="chapter-header-banner">\n'
                f'    <figure class="chapter-hero-figure">\n'
                f'        <img src="images/{ch["image"]}" alt="{alt_text}">\n'
                f'        {figcaption}\n'
                f'    </figure>\n'
                f'</section>'
            )

        panes = []
        for lang in active_langs:
            if lang not in ch["bodies"]:
                continue
            title_esc = html_lib.escape(ch["titles"][lang])
            panes.append(
                f'<article class="lang-pane {lang}">\n'
                f'    <h1>{title_esc}</h1>\n'
                f'    {ch["bodies"][lang]}\n'
                f'</article>'
            )

        prev_link = ""
        if idx > 0:
            prev_ch = chapters_meta[idx - 1]
            prev_spans = make_lang_spans(
                config,
                active_langs,
                lambda c, p=prev_ch: f"{config['languages'][c]['ui']['prev_chapter']}: {p['nav_labels'].get(c) or p['titles'].get(c, p['id'])}",
            )
            prev_link = f'<a class="pager-link" href="{prev_ch["html_file"]}">← {prev_spans}</a>'

        next_link = ""
        if idx < len(chapters_meta) - 1:
            next_ch = chapters_meta[idx + 1]
            next_spans = make_lang_spans(
                config,
                active_langs,
                lambda c, n=next_ch: f"{config['languages'][c]['ui']['next_chapter']}: {n['nav_labels'].get(c) or n['titles'].get(c, n['id'])}",
            )
            next_link = f'<a class="pager-link" href="{next_ch["html_file"]}">{next_spans} →</a>'

        page_title = f"{ch['titles'].get(default_lang, ch['id'])} | {default_cfg['title']}"

        page_html = template
        replacements = {
            "{{DEFAULT_LANG}}": default_lang,
            "{{PAGE_TITLE}}": html_lib.escape(page_title),
            "{{SHORT_BRAND}}": html_lib.escape(config.get("short_brand", "BOOK")),
            "{{AUTHOR}}": html_lib.escape(config.get("author", "")),
            "{{YEAR}}": html_lib.escape(str(config.get("year", "2026"))),
            "{{LIBRARY_LABELS_HTML}}": library_labels_html,
            "{{DEFAULT_FLAG}}": default_cfg.get("flag", ""),
            "{{DEFAULT_LANG_NAME}}": html_lib.escape(default_cfg.get("name", "")),
            "{{LANG_OPTIONS_HTML}}": lang_options_html,
            "{{HERO_SECTION}}": hero_section,
            "{{MULTILINGUAL_CONTENT}}": "\n".join(panes),
            "{{PREV_LINK}}": prev_link,
            "{{NEXT_LINK}}": next_link,
            "{{LINKTREE_BLOCK}}": linktree_block,
        }
        for k, v in replacements.items():
            page_html = page_html.replace(k, v)

        write_text(os.path.join(OUTPUT_HTML_ROOT, ch["html_file"]), page_html)

    # Write per-language manifests for Stage 2 (LaTeX) and Stage 3 (EPUB)
    for lang in active_langs:
        lang_cfg = config["languages"][lang]
        manifest = {
            "lang": lang,
            "book_title": lang_cfg["title"],
            "subtitle": lang_cfg.get("subtitle", ""),
            "author": config.get("author", ""),
            "year": config.get("year", "2026"),
            "chapters": per_lang_manifests[lang],
        }
        write_text(
            os.path.join(OUTPUT_HTML_ROOT, "manifests", f"{lang}.json"),
            json.dumps(manifest, ensure_ascii=False, indent=2),
        )

    print(
        f"[HTML] Generated unified multilingual site ({', '.join(active_langs)}) "
        f"with {len(chapters_meta)} chapter(s) + dynamic sidebar -> {OUTPUT_HTML_ROOT}"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build unified multilingual HTML book edition.")
    parser.add_argument("--lang", help="Optional (unified HTML always includes all active languages)")
    args = parser.parse_args()
    build_html(args.lang)
