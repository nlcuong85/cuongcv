# Typography Contract

## Required profile

All local CVs, cover letters, and related application documents generated from
this kit must use the same Latin Modern Roman family as the established
Mercedes cover-letter reference in the application archive.

The canonical PDF path is:

- LaTeX source: `application-kit/templates/cover_letter.tex`
- Compiler: `latexmk -xelatex` / `XeLaTeX` for exact Unicode candidate names
- Font: bundled Latin Modern Roman OpenType (`lmroman10-regular.otf`, `lmroman10-bold.otf`)
- Expected PDF fonts: `LMRoman10-Regular` and `LMRoman10-Bold` (the PDF extractor may append `-Identity-H`)

Do not switch application PDFs to Inter, Chrome/Skia, Helvetica, Arial, Georgia,
Times New Roman, or another browser/system font. Latin Modern Roman is the fixed
visual baseline.

## Agent rule

Do not edit the typography package lines in a job-specific output. If a workspace audit
reports a template hash mismatch or an old kit version, retrieve the current MCP
application kit and update only MCP-managed files. Never overwrite profile,
voice, source, job, asset, or application files to fix a typography update.

## Release check

Before calling a cover letter ready, the local agent must confirm:

1. `application-kit/templates/cover_letter.tex` loads `fontspec` and pins the two bundled Latin Modern Roman font files.
2. `python3 scripts/workspace_audit.py --root .` records the managed hashes.
3. `audit_workspace_manifest` reports `workspace_current`.
4. The generated PDF is one A4 page, embeds Latin Modern Roman regular/bold, and is rendered to a PNG preview.
5. The local agent opens the generated PNG preview (and the CV HTML/PDF preview) and confirms that the font, wrapping, spacing, and layout match the Mercedes reference before release.
