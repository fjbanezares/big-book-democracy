# Big Book of Democracy — Entorno de Escritura y Publicación Multilingüe

Este proyecto está estructurado para escribir tu libro con máxima asistencia editorial y generar automáticamente, a partir de tus archivos `.md` o `.txt`:

1. **Edición Base HTML con imágenes** (`output/html/`) — navegable, responsive y multilingüe.
2. **Ediciones LaTeX para Amazon KDP Papel** (`output/latex/`) — Tapa Blanda (A5) y Tapa Dura (5.5 × 8.5 in), listas para compilar a PDF.
3. **Edición EPUB 3 para Kindle Digital** (`output/epub/`) — compatible con Kindle (incluye `nav.xhtml` + `toc.ncx` y modo oscuro).

## Estructura de carpetas

```text
big-book-democracy/
├── .agents/skills/book-authoring/SKILL.md  # Skill de Antigravity para asistirte
├── book.json                               # Metadatos, idiomas activos, capítulos e imágenes
├── input/
│   ├── es/                                 # Capítulos en español (.md o .txt)
│   ├── en/                                 # Capítulos en inglés (.md o .txt)
│   ├── notas/                              # Ideas sueltas, esquemas, notas de voz (.md o .txt)
│   └── images/                             # Portada (cover.png) e ilustraciones
├── templates/                              # Plantillas HTML, LaTeX KDP y CSS de EPUB
├── scripts/                                # Motores de generación (HTML -> LaTeX -> EPUB)
└── output/
    ├── html/                               # Web / base HTML por idioma
    ├── latex/                              # Archivos .tex y .pdf para Amazon KDP
    └── epub/                               # Archivos .epub para Kindle digital
```

## Cómo generar todas las salidas

```bash
# Generar HTML, LaTeX KDP y EPUB para todos los idiomas activos (es, en)
python3 scripts/build_all.py

# Solo un idioma
python3 scripts/build_all.py --lang es

# Generar todo y además compilar los PDFs de Amazon KDP con pdflatex
python3 scripts/build_all.py --compile-pdf
```
