#!/usr/bin/env python3
"""
Master build orchestrator:
  1. Stage 1: input/<lang>/*.{md,txt} -> output/html/<lang>/ (Base HTML + images)
  2. Stage 2: HTML manifest -> output/latex/<lang>/ (Amazon KDP Paperback & Hardcover .tex/.pdf)
  3. Stage 3: HTML manifest -> output/epub/ (Kindle EPUB 3 + NCX)
"""

import argparse
from build_html import build_html
from build_latex import build_latex
from build_epub import build_epub


def main():
    parser = argparse.ArgumentParser(description="Build HTML, LaTeX KDP, and EPUB book editions.")
    parser.add_argument("--lang", help="Build only a specific language code (e.g., es, en)")
    parser.add_argument("--compile-pdf", action="store_true", help="Also compile KDP LaTeX files to PDF via pdflatex")
    args = parser.parse_args()

    print("=== Stage 1/3: Building Base HTML Edition ===")
    build_html(target_lang=args.lang)

    print("\n=== Stage 2/3: Building Amazon KDP LaTeX Editions ===")
    build_latex(target_lang=args.lang, compile_pdfs=args.compile_pdf)

    print("\n=== Stage 3/3: Building Kindle EPUB 3 Editions ===")
    build_epub(target_lang=args.lang)

    print("\nDone! All requested book editions are ready in output/.")


if __name__ == "__main__":
    main()
