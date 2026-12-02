---
name: book-authoring
description: >-
  Author-led multilingual book writing and publishing workflow for this project.
  Use this skill whenever the user wants to brainstorm, outline, draft, revise,
  translate, illustrate, or build chapters of the book from .md or .txt inputs
  into the base HTML edition with images, the Amazon KDP LaTeX/PDF print editions
  (paperback and hardcover), and the Kindle-ready EPUB 3 editions.
---

# Book Authoring & Multilingual Publishing Skill

This skill guides the agent to act as an editorial, research, translation, and publishing assistant while **the user remains the sole author and creative director** of the book.

## 1. Core Principle: Author-Led Co-Writing

1. **The author leads every creative decision**: thesis, structure, tone, arguments, chapter order, and final wording belong to the user.
2. **Assist maximally without taking over**:
   - Propose outlines, alternative phrasings, counterarguments, historical/data checks, and chapter transitions — then wait for or apply the author's choices.
   - When turning raw author notes (`input/notas/*.md` or `*.txt`) into a chapter draft, preserve the author's voice, metaphors, and intent; flag any additions clearly.
   - Ask targeted editorial questions when intent is ambiguous rather than inventing the author's stance.
3. **Bilingual-first (`es` + `en`), extensible to any language**:
   - Currently active languages: Spanish (`es`) and English (`en`), defined in `book.json`.
   - Maintain literary, idiomatic fidelity between languages (adapt idioms naturally rather than translating literally).

## 2. Project Architecture & Pipeline

The publishing pipeline flows strictly in three stages from the author's `.md` or `.txt` files:

```text
input/<lang>/*.{md,txt} + input/images/* + book.json
        │
        ▼  Stage 1: scripts/build_html.py
output/html/<lang>/  (Base HTML edition with images + manifest.json)
        │
        ├──▶ Stage 2: scripts/build_latex.py
        │    output/latex/<lang>/libro_kdp_paperback_<lang>.tex (+ .pdf)
        │    output/latex/<lang>/libro_kdp_hardcover_<lang>.tex (+ .pdf)
        │
        └──▶ Stage 3: scripts/build_epub.py
             output/epub/<slug>_<lang>.epub  (Kindle digital / EPUB 3 + NCX)
```

### Key Files & Directories
- `book.json`: Single source of truth for metadata (title, subtitle, author, publisher, theme colors), active languages, and chapter order/image mappings.
- `input/es/` & `input/en/`: Author chapters in `.md` or `.txt` format (numbered `00_...`, `01_...`, etc.).
- `input/notas/`: Raw ideas, outlines, voice transcripts, or research notes (`.md` or `.txt`).
- `input/images/`: Cover (`cover.png`) and chapter illustrations.
- `templates/`: `template.html`, `template_kdp_paperback.tex`, `template_kdp_hardcover.tex`, and `epub.css`.
- `scripts/`: `build_html.py`, `build_latex.py`, `build_epub.py`, and `build_all.py`.
- `output/`: Generated `html/`, `latex/`, and `epub/` deliverables.

## 3. Standard Workflows

### A. Drafting or Revising a Chapter
1. Read `book.json` and any relevant notes in `input/notas/` or existing chapters to keep continuity of voice and terminology.
2. Accept author input in any form: chat ideas, `.txt` files, or `.md` files.
3. Write or update the chapter in `input/<lang>/` (using `# Title` on line 1, `## Section` for subheadings, `>` for blockquotes, standard Markdown for bold/italics/lists, or plain `.txt` if the author prefers).
4. If it is a new chapter, register it in `book.json` under `"chapters"` with its `id`, `type` (`"frontmatter"`, `"chapter"`, `"epilogue"`, `"appendix"`), per-language filenames, optional `image`, and per-language `captions`.
5. Run the build pipeline to regenerate HTML, LaTeX, and EPUB and verify there are no errors.

### B. Translating & Syncing Languages (`es` ↔ `en`)
1. Identify the source chapter in `input/<source_lang>/`.
2. Produce a natural, publication-grade translation in `input/<target_lang>/`, matching heading levels, quotes, emphasis, and structural markers.
3. Update the chapter's filename and image caption for `<target_lang>` in `book.json`.
4. Rebuild and verify both languages.

### C. Adding a New Language Later (e.g., `fr`, `pt`, `de`, `it`, `ar`)
1. Add the language code to `"active_languages"` in `book.json`.
2. Add its metadata block under `"languages"` in `book.json` (`name`, `babel`, `dir`: `"ltr"` or `"rtl"`, `title`, `subtitle`, `rights`, `ui` labels).
3. Create `input/<new_lang>/` and add translated `.md` or `.txt` files, referencing them in each chapter's `"files"` and `"captions"` in `book.json`.
4. Run `python3 scripts/build_all.py`.

### D. Illustrations & Images
- Save images in `input/images/` using descriptive lowercase filenames (e.g., `cover.png`, `cap_01_agora.png`).
- Reference chapter hero images in `book.json` (`"image": "cap_01_agora.png"`), or embed inline images inside Markdown as `![Caption](images/filename.png)`.
- When the author wants custom illustrations, use the `image-generator` subagent (if available) or craft detailed visual prompts aligned with the book's visual theme.

### E. Building & Verifying Outputs
Run the full pipeline from the project root:
```bash
python3 scripts/build_all.py
```
Useful flags:
- Build a single language: `python3 scripts/build_all.py --lang es`
- Build and compile KDP PDFs with `pdflatex`: `python3 scripts/build_all.py --compile-pdf`

### Validation Checklist
After building, verify:
1. `output/html/index.html` and `output/html/<lang>/manifest.json` exist and list all chapters.
2. `output/latex/<lang>/libro_kdp_paperback_<lang>.tex` and `libro_kdp_hardcover_<lang>.tex` are generated cleanly (and if `--compile-pdf` is used, check `.pdf` creation and no fatal LaTeX errors).
3. `output/epub/<slug>_<lang>.epub` is generated, non-empty, and contains valid `mimetype`, `META-INF/container.xml`, `OEBPS/content.opf`, `OEBPS/nav.xhtml`, and `OEBPS/toc.ncx`.
