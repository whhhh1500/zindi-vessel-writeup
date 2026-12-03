#!/usr/bin/env python3
"""Build the official-format A4 research write-up PDF from WRITEUP.md.

Target (Zindi Evaluation, Research write-ups):
  A4, one column, margins ~3 cm, 10-11 pt serif, near-single spacing,
  bold black headings. Aim 4-6 pages (max 10). Figures and tables count;
  references and a brief appendix are excluded from the page-limit count.
"""
from __future__ import annotations

import html
import re
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MD_PATH = ROOT / "WRITEUP.md"
HTML_PATH = ROOT / "WRITEUP.html"
PDF_PATH = ROOT / "WRITEUP.pdf"
FIG_DIR = ROOT / "figures"
BT = chr(96)  # backtick, kept out of this source so the writer can be inlined


def tex_to_html(s: str) -> str:
    """Convert a TeX math fragment to simple HTML (serif-friendly Unicode)."""

    def repl_sup(m: re.Match) -> str:
        raw = m.group(1)
        if raw == "2":
            return "²"
        if raw == "-p/2":
            return "<sup>-p/2</sup>"
        if raw == "L/10":
            return "<sup>L/10</sup>"
        if re.fullmatch(r"\d+", raw):
            return raw.translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹"))
        inner = tex_to_html(raw)
        return ("<sup style=\"vertical-align:super;font-size:0.65em;line-height:0\">" + inner + "</sup>")

    def repl_sub(m: re.Match) -> str:
        inner = tex_to_html(m.group(1))
        return f"<sub>{inner}</sub>"

    s = s.strip()
    s = s.replace(r"\,", " ")
    s = s.replace(r"\ ", " ")
    s = s.replace(r"\times", "×")
    s = s.replace(r"\ge", "≥")
    s = s.replace(r"\leq", "≤")
    s = s.replace(r"\le", "≤")
    s = s.replace(r"\approx", "≈")
    s = s.replace(r"\ldots", "…")
    s = s.replace(r"\cdots", "⋯")
    s = s.replace(r"\in", "∈")
    s = s.replace(r"\cdot", "·")
    s = s.replace(r"\pm", "±")
    s = s.replace(r"\neq", "≠")
    s = s.replace(r"\infty", "∞")
    s = s.replace(r"\{", "{").replace(r"\}", "}")
    s = s.replace(r"\sqrt{n}", "√<i>n</i>")
    s = re.sub(r"\\sqrt\{([^{}]+)\}", lambda m: f"√{tex_to_html(m.group(1))}", s)
    s = re.sub(r"\\mathrm\{([^{}]+)\}", r"\1", s)
    s = re.sub(r"\\text\{([^{}]+)\}", r"\1", s)
    s = re.sub(r"\\log_\{10\}", "log<sub>10</sub>", s)
    s = s.replace(r"\log", "log")
    s = s.replace(r"\min", "min")
    s = s.replace(r"\max", "max")
    s = re.sub(r"\^\{([^{}]+)\}", repl_sup, s)
    s = re.sub(r"_\{([^{}]+)\}", repl_sub, s)
    s = s.replace("^2", "²")
    s = re.sub(r"\^([A-Za-z0-9+\-]+)", r"<sup style=\"vertical-align:super;font-size:0.65em;line-height:0\">\1</sup>", s)
    s = re.sub(r"_([A-Za-z0-9+\-]+)", r"<sub>\1</sub>", s)
    parts = re.split(r"(<[^>]+>)", s)
    out = []
    for part in parts:
        if part.startswith("<"):
            out.append(part)
            continue
        part = html.escape(part, quote=False)
        part = re.sub(r"(?<![A-Za-z])([A-Za-z])(?![A-Za-z])", r"<i>\1</i>", part)
        out.append(part)
    return "".join(out)


def apply_math(text: str) -> str:
    """Replace display/inline TeX and remaining TeX macros in prose."""

    def disp(m: re.Match) -> str:
        return f'<div class="eq">{tex_to_html(m.group(1))}</div>'

    def inl(m: re.Match) -> str:
        return f'<span class="math">{tex_to_html(m.group(1))}</span>'

    text = re.sub(r"\\\[(.+?)\\\]", disp, text, flags=re.S)
    text = re.sub(r"\\\((.+?)\\\)", inl, text, flags=re.S)

    def leftover(m: re.Match) -> str:
        return tex_to_html(m.group(0))

    text = re.sub(
        r"\\(?:times|ge|leq|le|approx|ldots|cdots|in|cdot|pm|neq|infty|,"
        r"|mathrm\{[^{}]+\}|text\{[^{}]+\}|sqrt\{[^{}]+\}|log_\{10\})"
        r"|10\^\{[^{}]+\}|\^\{[^{}]+\}",
        leftover,
        text,
    )
    text = text.replace(r"\times", "×")
    text = text.replace(r"\ge", "≥")
    text = text.replace(r"\ldots", "…")
    text = text.replace(r"\in", "∈")
    text = re.sub(r"\\sqrt\{n\}", "√<i>n</i>", text)
    text = re.sub(r"\\log_\{10\}", "log<sub>10</sub>", text)
    text = re.sub(r"10\^\{([^{}]+)\}", lambda m: f"10<sup>{html.escape(m.group(1))}</sup>", text)
    text = re.sub(r"\^\{([^{}]+)\}", lambda m: f"<sup>{html.escape(m.group(1))}</sup>", text)
    return text


def inline_md(s: str) -> str:
    s = apply_math(s)

    def code(m: re.Match) -> str:
        return f"<code>{html.escape(m.group(1))}</code>"

    s = re.sub(BT + r"([^" + BT + r"]+)" + BT, code, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", s)
    return s


FIGURES = {
    "fig_map_sites.png": ("Figure 1", "fig pair"),
    "fig_site_bars.png": ("Figure 2", "fig pair"),
    "fig_monthly.png": ("Figure 3", "fig pair"),
    "fig_total_vs_vessel.png": ("Figure 4", "fig pair"),
    "fig_cases.png": ("Figure 5", "fig cases"),
    "fig_uncertainty.png": ("Figure 6", "fig mid"),
    "fig_stfrancis_shift.png": ("Figure 7", "fig pair"),
    "fig_coverage.png": ("Figure 8", "fig pair"),
}


def fit_mm(w_px, h_px, max_w, max_h):
    ar = w_px / float(h_px)
    w, h = max_w, max_w / ar
    if h > max_h:
        h = max_h
        w = max_h * ar
    return w, h


BOX_MM = {
    "fig pair": (68.0, 36.0),
    "fig mid": (138.0, 44.0),
    "fig tall": (108.0, 48.0),
    "fig cases": (138.0, 52.0),
}


def figure_parts(path: str, caption: str, klass: str) -> dict:
    src = FIG_DIR / Path(path).name
    if not src.exists():
        raise SystemExit(f"missing figure {src}")
    try:
        from PIL import Image
        w_px, h_px = Image.open(src).size
    except Exception:
        w_px, h_px = 1200, 800
    max_w, max_h = BOX_MM[klass]
    w, h = fit_mm(w_px, h_px, max_w, max_h)
    dpi = 150
    wp = max(1, int(round(w / 25.4 * dpi)))
    hp = max(1, int(round(h / 25.4 * dpi)))
    try:
        from PIL import Image as _Image
        im = _Image.open(src)
        if im.mode == 'RGBA':
            bg = _Image.new('RGB', im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[-1])
            im = bg
        else:
            im = im.convert('RGB')
        im = im.resize((wp, hp), _Image.Resampling.LANCZOS)
        out_dir = Path('/tmp/writeup_figs')
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / src.name
        im.save(out, 'PNG', optimize=True)
        src_use = out
    except Exception:
        src_use = src
        wp = int(round(w * 96 / 25.4))
        hp = int(round(h * 96 / 25.4))
    cap = inline_md(caption)
    if cap and cap[0].islower():
        cap = cap[0].upper() + cap[1:]
    img = (
        '<img src="' + html.escape(src_use.as_uri()) + '" alt="' + html.escape(src.name) + '" '
        f'width="{wp}" height="{hp}" style="width:{w:.1f}mm;height:{h:.1f}mm;max-width:100%;">'
    )
    return {"klass": klass, "img": img, "cap": cap, "pair": klass == "fig pair"}


def figure_block(path: str, caption: str, klass: str) -> str:
    d = figure_parts(path, caption, klass)
    return (
        '<table class="figbox ' + d["klass"] + '" border="0" cellpadding="0" cellspacing="0" width="100%">'
        '<tr><td class="figimg" style="border:none;text-align:center;">' + d["img"] + "</td></tr>"
        '<tr><td class="figcap" style="border:none;">' + d["cap"] + "</td></tr></table>"
    )


def hard_wrap_html(text: str, width: int = 46) -> str:
    out: list[str] = []
    col = 0
    i = 0
    n = len(text)
    while i < n:
        if text[i] == '<':
            j = text.find('>', i)
            out.append(text[i: j + 1] if j >= 0 else text[i:])
            i = n if j < 0 else j + 1
            continue
        if text[i] in ' \n' and col >= width:
            out.append('<br>')
            col = 0
            i += 1
            continue
        out.append(text[i])
        col += 1
        i += 1
    return ''.join(out)


def figrow_html(a: dict, b: dict) -> str:
    cell = (
        'width="50%" valign="top" '
        'style="width:68mm;max-width:68mm;border:none;padding:1mm 2mm;'
        'vertical-align:top;white-space:normal;text-align:left;font-size:8.8pt;"'
    )
    cap_a = hard_wrap_html(a['cap'])
    cap_b = hard_wrap_html(b['cap'])
    pstyle = 'margin:0;width:64mm;max-width:64mm;white-space:normal;text-align:left;'
    return (
        '<table class="figrow" border="0" cellpadding="3" cellspacing="0" width="100%" '
        'style="width:150mm;border:none;border-collapse:collapse;'
        'page-break-inside:avoid;table-layout:fixed;">'
        "<colgroup><col width='50%'><col width='50%'></colgroup>"
        '<tr>'
        '<td ' + cell + ' class="figimg">' + a['img'] + '</td>'
        '<td ' + cell + ' class="figimg">' + b['img'] + '</td>'
        '</tr><tr>'
        '<td ' + cell + ' class="figcap"><p style="' + pstyle + '">' + cap_a + '</p></td>'
        '<td ' + cell + ' class="figcap"><p style="' + pstyle + '">' + cap_b + '</p></td>'
        '</tr></table>'
    )

def render_table(lines: list[str]) -> str:
    rows = []
    for i, line in enumerate(lines):
        cols = [c.strip() for c in line.strip().strip("|").split("|")]
        if i == 1 and all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) for c in cols):
            continue
        tag = "th" if i == 0 else "td"
        def tidy(c):
            c = c.replace(" – ", " to ").replace(" - ", " to ")
            return c
        cells = "".join(f"<{tag}>{inline_md(tidy(c))}</{tag}>" for c in cols)
        rows.append(f"<tr>{cells}</tr>")
    return '<div class="tbl-wrap"><table>' + "".join(rows) + "</table></div>"


def md_to_body(md: str) -> str:
    lines = md.splitlines()
    cleaned = []
    for line in lines:
        if line.startswith("**Status:**"):
            continue
        cleaned.append(line)
    lines = cleaned

    html_parts: list[str] = []
    i = 0
    n = len(lines)
    pending_figs: list[dict] = []

    def flush_figs():
        nonlocal pending_figs
        if not pending_figs:
            return
        i = 0
        while i < len(pending_figs):
            if (
                i + 1 < len(pending_figs)
                and pending_figs[i]["pair"]
                and pending_figs[i + 1]["pair"]
            ):
                html_parts.append(figrow_html(pending_figs[i], pending_figs[i + 1]))
                i += 2
            else:
                d = pending_figs[i]
                html_parts.append(
                    '<table class="figbox ' + d["klass"] + '" border="0" cellpadding="0" cellspacing="0" width="100%">'
                    '<tr><td class="figimg" style="border:none;text-align:center;">' + d["img"] + "</td></tr>"
                    '<tr><td class="figcap" style="border:none;">' + d["cap"] + "</td></tr></table>"
                )
                i += 1
        pending_figs = []

    def flush_para(buf: list[str]):
        if buf:
            flush_figs()
            html_parts.append("<p>" + inline_md(" ".join(buf)) + "</p>")
            buf.clear()

    para: list[str] = []
    while i < n:
        line = lines[i]
        if not line.strip():
            flush_para(para)
            i += 1
            continue
        if line.startswith("# "):
            flush_para(para)
            flush_figs()
            title = inline_md(line[2:].strip())
            title = title.replace("closest-point-of-approach", "closest‑point‑of‑approach").replace("third-octave", "third‑octave")
            html_parts.append(f"<h1>{title}</h1>")
            i += 1
            continue
        if line.startswith("## "):
            flush_para(para)
            flush_figs()
            title = line[3:].strip()
            klass = ' class="refs"' if title.lower().startswith("reference") else ""
            html_parts.append(f"<h2{klass}>{inline_md(title)}</h2>")
            i += 1
            continue
        if line.startswith("**Zindi username:**") or line.startswith("**Challenge:**") or line.startswith("**Draft date:**"):
            para.append(line.rstrip())
            i += 1
            if para and (i >= n or not (lines[i].startswith("**Zindi") or lines[i].startswith("**Challenge") or lines[i].startswith("**Draft") or lines[i].startswith("**Status"))):
                bits = []
                date = ""
                for item in para:
                    if item.startswith("**Draft date:**"):
                        date = re.sub(r"\*\*", "", item.split(":", 1)[1]).strip()
                        date = date.replace("(UTC+8)", "").strip()
                    elif item.startswith("**Zindi username:**"):
                        bits.append("Zindi username: " + re.sub(r"\*\*", "", item.split(":", 1)[1]).strip())
                    elif item.startswith("**Challenge:**"):
                        bits.append(re.sub(r"\*\*", "", item.split(":", 1)[1]).strip())
                by = " · ".join(bits)
                if date:
                    by += f" · {date}"
                html_parts.append(f'<p class="byline">{html.escape(by)}</p>')
                para.clear()
            continue
        if line.strip().startswith(chr(92)+"[") or line.strip().startswith("$$") :
            flush_para(para)
            flush_figs()
            html_parts.append(apply_math(line.strip()))
            i += 1
            continue
        mfig = re.match(
            r"^\*\*(Figure \d+)\.\*\*\s+" + BT + r"([^" + BT + r"]+)" + BT + r"\s+[—-]\s+(.*)$",
            line,
        )
        if mfig:
            flush_para(para)
            num, path, cap = mfig.group(1), mfig.group(2), mfig.group(3)
            name = Path(path).name
            klass = FIGURES.get(name, (num, "fig mid"))[1]
            cap = cap[0].upper() + cap[1:] if cap else cap
            caption = f"<strong>{num}.</strong> {cap}"
            pending_figs.append(figure_parts(path, caption, klass))
            i += 1
            continue
        if line.strip().startswith("|"):
            flush_para(para)
            flush_figs()
            tbl = []
            while i < n and lines[i].strip().startswith("|"):
                tbl.append(lines[i])
                i += 1
            html_parts.append(render_table(tbl))
            continue
        if re.match(r"^\d+\.\s+", line):
            flush_para(para)
            flush_figs()
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i]):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i]))
                i += 1
            html_parts.append(
                "<ol>" + "".join(f"<li>{inline_md(it)}</li>" for it in items) + "</ol>"
            )
            continue
        if re.match(r"^-\s+", line):
            flush_para(para)
            flush_figs()
            items = []
            while i < n and re.match(r"^-\s+", lines[i]):
                items.append(re.sub(r"^-\s+", "", lines[i]))
                i += 1
            html_parts.append(
                "<ul>" + "".join(f"<li>{inline_md(it)}</li>" for it in items) + "</ul>"
            )
            continue
        para.append(line.strip())
        i += 1
    flush_para(para)
    flush_figs()
    return "\n".join(html_parts)


CSS = """
@page { size: A4; margin: 2.9cm; }
html, body { margin: 0; padding: 0; }
body {
  font-family: "Liberation Serif", "Nimbus Roman", "Times New Roman", "Source Serif Pro", "DejaVu Serif", serif;
  font-size: 10.5pt;
  line-height: 1.10;
  color: #000;
  text-align: justify;
  hyphens: auto;
  -webkit-hyphens: auto;
}
h1 {
  font-size: 13.5pt;
  font-weight: bold;
  color: #000;
  text-align: center;
  line-height: 1.25;
  margin: 0 0 3.5pt 0;
  text-indent: 0;
  hyphens: none;
}
h2 {
  font-size: 11pt;
  font-weight: bold;
  color: #000;
  margin: 5.5pt 0 2pt 0;
  text-align: left;
  page-break-after: avoid;
  break-after: avoid;
}
h2.refs { margin-top: 10pt; }
.byline {
  text-align: center;
  font-size: 9.5pt;
  line-height: 1.3;
  margin: 0 0 4pt 0;
  text-indent: 0;
}
p { margin: 0 0 2.4pt 0; }
ul, ol { margin: 0 0 5.5pt 0; padding-left: 1.2em; }
li { margin: 0 0 2.5pt 0; }
code {
  font-family: "Nimbus Mono PS", "Liberation Mono", "DejaVu Sans Mono", monospace;
  font-size: 8.8pt;
}
.eq {
  display: block;
  text-align: center;
  margin: 4pt 0 5pt 0;
  font-size: 10.5pt;
}
.math, .eq i { font-style: italic; }
.tbl-wrap { margin: 3pt 0 5pt 0; page-break-inside: avoid; }
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 7.2pt;
  line-height: 1.2;
  text-align: right;
  hyphens: none;
}
th, td {
  border: 0.3pt solid #222;
  padding: 0.8pt 2pt;
  vertical-align: top;
}
th { font-weight: bold; text-align: center; background: #fff; }
th:first-child, td:first-child { text-align: left; }
table.figbox { width: 100%; border-collapse: collapse; border: 0; margin: 2.5pt 0 3.5pt 0; page-break-inside: avoid; table-layout: fixed; }
table.figbox td { border: 0; padding: 0; text-align: center; vertical-align: top; }
table.figbox td.figcap { text-align: left; font-size: 9pt; line-height: 1.2; padding-top: 2.5pt; }

.figrow { width: 100%; table-layout: fixed; border-collapse: collapse; margin: 2pt 0 3pt 0; page-break-inside: avoid; text-align: left; font-size: 9pt; border: none !important; }
.figrow td { width: 50%; vertical-align: top; padding: 0; border: none !important; text-align: left; overflow: hidden; }
.figrow .figimg { text-align: center; }
.figrow .figcap, table.figbox td.figcap { text-align: left; font-size: 8.8pt; line-height: 1.18; padding-top: 2pt; }
.figrow img, table.figbox img { display: block; margin: 0 auto; }
.tbl-wrap table { table-layout: fixed; }
.tbl-wrap th:nth-child(1), .tbl-wrap td:nth-child(1) { width: 28%; white-space: normal; hyphens: none; }
.tbl-wrap th:nth-child(2), .tbl-wrap td:nth-child(2) { width: 12%; white-space: nowrap; }
.tbl-wrap th:nth-child(3), .tbl-wrap td:nth-child(3) { width: 28%; white-space: nowrap; }
.tbl-wrap th:nth-child(4), .tbl-wrap td:nth-child(4) { width: 12%; white-space: nowrap; }
.tbl-wrap th:nth-child(5), .tbl-wrap td:nth-child(5) { width: 20%; white-space: nowrap; hyphens: none; }

.tbl-wrap td:first-child, .tbl-wrap th:first-child { white-space: normal; }
.fig.pair img, .fig.mid img, .fig.tall img, .fig.cases img { display: block; margin: 0 auto; }
"""


def main() -> int:
    md = MD_PATH.read_text(encoding="utf-8")
    body = md_to_body(md)
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Research write-up — Underwater Vessel Noise Challenge</title>
<style>{CSS}</style>
</head>
<body>
{body}
</body>
</html>
"""
    HTML_PATH.write_text(doc, encoding="utf-8")
    user_inst = Path(f"/tmp/lo-writeup-{os.getpid()}")
    user_inst.mkdir(parents=True, exist_ok=True)
    cmd = [
        "soffice", "--headless", "--norestore", "--nolockcheck", "--nologo",
        f"-env:UserInstallation=file://{user_inst}",
        "--convert-to", "pdf:writer_web_pdf_Export",
        "--outdir", str(ROOT),
        str(HTML_PATH),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    if proc.returncode != 0 or not PDF_PATH.exists():
        sys.stderr.write(proc.stdout + chr(10) + proc.stderr + chr(10))
        return proc.returncode or 1
    info = subprocess.check_output(["pdfinfo", str(PDF_PATH)], text=True)
    print(info)
    print(f"wrote {PDF_PATH} ({PDF_PATH.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
