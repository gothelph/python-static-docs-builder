"""Build a small static documentation site from a limited Markdown subset."""
import argparse
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

STYLE = """
body{max-width:960px;margin:40px auto;padding:0 24px;font:17px/1.65 system-ui;color:#172338;background:#f7f9fc}
nav{display:flex;flex-wrap:wrap;gap:16px;padding:18px 0;border-bottom:1px solid #cdd5df}
a{color:#1756a9}main{background:white;padding:28px;margin-top:24px;border-radius:12px}
pre{overflow:auto;padding:18px;background:#edf2f8;border-radius:8px}h1,h2,h3{line-height:1.25}
"""


def render_markdown(text):
    blocks, paragraph, items, code = [], [], [], []
    in_code = False

    def flush_paragraph():
        if paragraph:
            blocks.append("<p>" + html.escape(" ".join(paragraph)) + "</p>")
            paragraph.clear()

    def flush_list():
        if items:
            blocks.append("<ul>" + "".join("<li>" + html.escape(item) + "</li>" for item in items) + "</ul>")
            items.clear()

    for line in text.splitlines():
        if in_code:
            if line.strip() == "```":
                blocks.append("<pre><code>" + html.escape("\n".join(code)) + "</code></pre>")
                code.clear()
                in_code = False
            else:
                code.append(line)
            continue
        if re.fullmatch(r"```[A-Za-z0-9_-]*\s*", line):
            flush_paragraph()
            flush_list()
            in_code = True
        elif match := re.fullmatch(r"(#{1,6})\s+(.+)", line):
            flush_paragraph()
            flush_list()
            level = len(match[1])
            blocks.append(f"<h{level}>{html.escape(match[2])}</h{level}>")
        elif line.startswith("- "):
            flush_paragraph()
            items.append(line[2:])
        elif not line.strip():
            flush_paragraph()
            flush_list()
        else:
            flush_list()
            paragraph.append(line.strip())
    if in_code:
        raise ValueError("unclosed fenced code block")
    flush_paragraph()
    flush_list()
    return "\n".join(blocks)


def slug(stem):
    ascii_name = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode().lower()
    result = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")
    reserved = {"con", "prn", "aux", "nul"} | {f"{prefix}{i}" for prefix in ("com", "lpt") for i in range(1, 10)}
    if not result or result in reserved or len(result) > 80:
        raise ValueError(f"filename {stem!r} has an empty, reserved or too long slug")
    return result


def page(title, content, navigation):
    return ("<!doctype html>\n<html lang=\"ru\"><head><meta charset=\"utf-8\">"
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)}</title><style>{STYLE}</style></head>"
            f"<body><nav>{navigation}</nav><main>{content}</main></body></html>\n")


def build(source, output):
    source, output = Path(source).resolve(), Path(output).resolve()
    if not source.is_dir():
        raise ValueError("source must be a directory")
    if output.is_relative_to(source):
        raise ValueError("output must be outside the source directory")
    if output.exists():
        raise FileExistsError("output directory must not exist")
    inputs = sorted((path for path in source.iterdir() if path.suffix.lower() == ".md"), key=lambda p: p.name.casefold())
    if not 1 <= len(inputs) <= 50:
        raise ValueError("provide 1..50 top-level .md files")
    pages, seen = [], set()
    for path in inputs:
        if path.is_symlink() or not path.is_file():
            raise ValueError("Markdown inputs must be regular files, not symlinks")
        name = slug(path.stem)
        if name in seen:
            raise ValueError(f"duplicate output slug: {name}")
        seen.add(name)
        with path.open("rb") as file:
            data = file.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            raise ValueError(f"{path.name} exceeds 1 MiB")
        text = data.decode("utf-8-sig")
        if "\x00" in text:
            raise ValueError("Markdown must not contain NUL")
        title = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), path.stem)
        pages.append((name, title, render_markdown(text)))
    # Validate and render every input before creating any output.
    home_links = "".join(f'<a href="pages/{name}.html">{html.escape(title)}</a>' for name, title, _ in pages)
    inner_links = '<a href="../index.html">Главная</a>' + "".join(
        f'<a href="{name}.html">{html.escape(title)}</a>' for name, title, _ in pages)
    rendered = {"index.html": page("Документация", "<h1>Документация</h1><p>Выберите страницу в меню.</p>", home_links)}
    rendered.update({f"pages/{name}.html": page(title, body, inner_links) for name, title, body in pages})
    output.mkdir()
    (output / "pages").mkdir()
    for relative, content in rendered.items():
        with (output / relative).open("x", encoding="utf-8", newline="\n") as file:
            file.write(content)
    return {"output": str(output), "pages": len(pages), "files": sorted(rendered)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(build(args.source, args.output), ensure_ascii=False, indent=2))
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
