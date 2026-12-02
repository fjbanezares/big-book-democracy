#!/usr/bin/env python3
"""
Stage 2: Build Amazon KDP LaTeX editions (paperback & hardcover) from the base HTML manifest.
Optionally compiles PDFs via pdflatex when --compile-pdf is passed.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
from html.parser import HTMLParser

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK_CONFIG_PATH = os.path.join(BASE_DIR, "book.json")
TEMPLATE_PAPERBACK = os.path.join(BASE_DIR, "templates", "template_kdp_paperback.tex")
TEMPLATE_HARDCOVER = os.path.join(BASE_DIR, "templates", "template_kdp_hardcover.tex")
OUTPUT_HTML_ROOT = os.path.join(BASE_DIR, "output", "html")
OUTPUT_LATEX_ROOT = os.path.join(BASE_DIR, "output", "latex")


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def read_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def write_text(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def escape_latex(text):
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(ch, ch) for ch in text)


def format_quotes(text, lang="es"):
    text = text.replace("“", '"').replace("”", '"')
    if lang == "es":
        return re.sub(r'"([^"]+?)"', r"«\1»", text)
    return re.sub(r'"([^"]+?)"', r"``\1''", text)


class HtmlToLatexConverter(HTMLParser):
    def __init__(self, lang="es"):
        super().__init__()
        self.lang = lang
        self.out = []
        self.link_stack = []

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        if tag == "a":
            href = attrs_dict.get("href", "").strip()
            self.link_stack.append(href)
            if href:
                self.out.append(f"\\href{{{href}}}{{")
        elif tag == "h2":
            self.out.append("\n\n\\needspace{5\\baselineskip}\n\\section*{")
        elif tag == "h3":
            self.out.append("\n\n\\needspace{4\\baselineskip}\n\\subsection*{")
        elif tag == "p":
            self.out.append("\n\n")
        elif tag in ("strong", "b"):
            self.out.append("\\textbf{")
        elif tag in ("em", "i"):
            self.out.append("\\textit{")
        elif tag == "blockquote":
            self.out.append("\n\n\\begin{quote}\n\\itshape ")
        elif tag == "ul":
            self.out.append("\n\n\\begin{itemize}\n")
        elif tag == "ol":
            self.out.append("\n\n\\begin{enumerate}\n")
        elif tag == "li":
            self.out.append("\\item ")
        elif tag == "br":
            self.out.append("\\\\\n")
        elif tag == "hr":
            self.out.append("\n\n\\vspace{0.4cm}\n\\begin{center}\n\\rule{0.35\\textwidth}{0.4pt}\n\\end{center}\n\\vspace{0.4cm}\n\n")
        elif tag == "img":
            src = attrs_dict.get("src", "").replace("images/", "").strip()
            alt = escape_latex(attrs_dict.get("alt", "").strip())
            if src:
                cap = f"\\\\\n\\vspace{{4pt}}\n{{\\small\\itshape {alt}}}" if alt else ""
                self.out.append(
                    f"\n\n\\vspace{{0.4cm}}\n\\begin{{center}}\n\\nopagebreak\n"
                    f"\\includegraphics[width=0.72\\textwidth,cfbox=gray!50 0.5pt 3pt]{{{src}}}{cap}\n"
                    f"\\end{{center}}\n\\vspace{{0.4cm}}\n\n"
                )

    def handle_endtag(self, tag):
        if tag == "a":
            href = self.link_stack.pop() if self.link_stack else ""
            if href:
                self.out.append(f"}}\\footnote{{\\url{{{href}}}}}")
        elif tag in ("h2", "h3", "strong", "b", "em", "i"):
            self.out.append("}")
        elif tag == "p":
            self.out.append("\n\n")
        elif tag == "blockquote":
            self.out.append("\n\\end{quote}\n\n")
        elif tag == "ul":
            self.out.append("\n\\end{itemize}\n\n")
        elif tag == "ol":
            self.out.append("\n\\end{enumerate}\n\n")
        elif tag == "li":
            self.out.append("\n")

    def handle_data(self, data):
        escaped = escape_latex(data)
        self.out.append(format_quotes(escaped, self.lang))

    def get_latex(self):
        text = "".join(self.out)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


def html_to_latex(body_html, lang="es"):
    parser = HtmlToLatexConverter(lang=lang)
    parser.feed(body_html)
    return parser.get_latex()


def sync_images(lang, latex_lang_dir):
    src_images = os.path.join(OUTPUT_HTML_ROOT, "images")
    dst_images = os.path.join(latex_lang_dir, "images")
    os.makedirs(dst_images, exist_ok=True)
    if os.path.exists(src_images):
        for fname in os.listdir(src_images):
            src = os.path.join(src_images, fname)
            if os.path.isfile(src):
                shutil.copy2(src, os.path.join(dst_images, fname))


def compile_pdf(tex_path, workdir):
    pdflatex = shutil.which("pdflatex")
    if not pdflatex:
        print("[WARN] pdflatex not found in PATH; skipping PDF compilation.")
        return False
    for pass_num in (1, 2):
        res = subprocess.run(
            [pdflatex, "-interaction=nonstopmode", os.path.basename(tex_path)],
            cwd=workdir,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
        )
        if res.returncode != 0:
            print(f"[ERROR] pdflatex failed on pass {pass_num} for {tex_path}")
            return False
    print(f"[PDF] Compiled -> {os.path.splitext(tex_path)[0]}.pdf")
    return True


def build_language_latex(config, lang, compile_pdfs=False):
    manifest_path = os.path.join(OUTPUT_HTML_ROOT, "manifests", f"{lang}.json")
    if not os.path.exists(manifest_path):
        raise FileNotFoundError(f"HTML manifest not found: {manifest_path}. Run build_html.py first.")

    manifest = load_json(manifest_path)
    lang_cfg = config["languages"][lang]
    latex_lang_dir = os.path.join(OUTPUT_LATEX_ROOT, lang)
    chap_dir = os.path.join(latex_lang_dir, "capitulos")
    os.makedirs(chap_dir, exist_ok=True)
    sync_images(lang, latex_lang_dir)

    chapter_includes_paperback = []
    chapter_includes_hardcover = []

    for idx, ch in enumerate(manifest["chapters"]):
        title_tex = escape_latex(ch["title"])
        ch_type = ch.get("type", "chapter")

        if ch_type in ("frontmatter", "epilogue", "appendix"):
            header_tex = (
                f"\\chapter*{{{title_tex}}}\n"
                f"\\addcontentsline{{toc}}{{chapter}}{{{title_tex}}}\n"
                f"\\markboth{{{title_tex}}}{{{title_tex}}}\n"
            )
        else:
            clean_title = re.sub(r"^(Capítulo|Chapter)\s+\d+[:\.]?\s*", "", ch["title"], flags=re.IGNORECASE)
            header_tex = f"\\chapter{{{escape_latex(clean_title)}}}\n"

        hero_tex = ""
        if ch.get("image"):
            cap_tex = escape_latex(ch.get("caption", ""))
            cap_line = f"\\\\\n\\vspace{{4pt}}\n{{\\small\\itshape {cap_tex}}}" if cap_tex else ""
            hero_tex = (
                f"\n\\vspace{{0.4cm}}\n\\begin{{center}}\n\\nopagebreak\n"
                f"\\includegraphics[width=0.75\\textwidth,cfbox=gray!60 0.6pt 4pt]{{{ch['image']}}}{cap_line}\n"
                f"\\end{{center}}\n\\vspace{{0.5cm}}\n\n"
            )

        body_tex = html_to_latex(ch["body_html"], lang=lang)
        chap_filename = f"cap_{idx:02d}_{ch['id']}.tex"
        write_text(os.path.join(chap_dir, chap_filename), header_tex + hero_tex + body_tex + "\n")

        chapter_includes_paperback.append(f"\\input{{capitulos/{chap_filename}}}\n\\newpage\n")
        chapter_includes_hardcover.append(f"\\input{{capitulos/{chap_filename}}}\n\\cleardoublepage\n")

    editions = [
        ("paperback", TEMPLATE_PAPERBACK, lang_cfg.get("kdp_paperback_note", ""), "\n".join(chapter_includes_paperback)),
        ("hardcover", TEMPLATE_HARDCOVER, lang_cfg.get("kdp_hardcover_note", ""), "\n".join(chapter_includes_hardcover)),
    ]

    for edition_name, tpl_path, kdp_note, includes_str in editions:
        tpl = read_text(tpl_path)
        replacements = {
            "{{LANG}}": lang_cfg.get("babel", "english"),
            "{{BOOK_TITLE}}": escape_latex(lang_cfg["title"]),
            "{{SUBTITLE}}": escape_latex(lang_cfg.get("subtitle", "")),
            "{{AUTHOR}}": escape_latex(config.get("author", "")),
            "{{YEAR}}": escape_latex(str(config.get("year", "2026"))),
            "{{RIGHTS}}": escape_latex(lang_cfg.get("rights", "")),
            "{{KDP_NOTE}}": escape_latex(kdp_note),
            "{{CONTENT}}": includes_str,
        }
        for k, v in replacements.items():
            tpl = tpl.replace(k, v)

        out_tex = os.path.join(latex_lang_dir, f"libro_kdp_{edition_name}_{lang}.tex")
        write_text(out_tex, tpl)
        print(f"[LaTeX] Generated {edition_name} ({lang}) -> {out_tex}")
        if compile_pdfs:
            compile_pdf(out_tex, latex_lang_dir)


def build_latex(target_lang=None, compile_pdfs=False):
    config = load_json(BOOK_CONFIG_PATH)
    langs = [target_lang] if target_lang else config.get("active_languages", ["es", "en"])
    for lang in langs:
        build_language_latex(config, lang, compile_pdfs=compile_pdfs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build Amazon KDP LaTeX editions from HTML manifest.")
    parser.add_argument("--lang", help="Build only a specific language code (e.g., es, en)")
    parser.add_argument("--compile-pdf", action="store_true", help="Compile .tex files to PDF with pdflatex")
    args = parser.parse_args()
    build_latex(args.lang, compile_pdfs=args.compile_pdf)
