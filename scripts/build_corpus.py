# ruff: noqa: E501
"""Turns pages and issues of the Zephyr project into plain text files in corpus/.

    uv run python scripts/build_corpus.py DOCS_FOLDER ISSUES_JSONL

DOCS_FOLDER is `doc/` of a Zephyr checkout at the tag in corpus/SOURCE.md. The committed
corpus was made with this script, so you only need it to use another version.
"""

import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).parents[1] / "corpus"
RULE = re.compile(r"^([=\-~^\"'#*+.`:])\1{2,}\s*$")
DROP = ("image", "figure", "toctree", "doxygengroup", "doxygenfunction", "doxygenstruct", "graphviz",
        "contents", "only", "raw", "include", "digraph", "zephyr:code-sample-listing", "uml",
        "doxygendefine", "doxygentypedef", "doxygenenum", "kroki")  # fmt: skip
KEEP_OPTIONS = re.compile(r"^\s*:[\w-]+:.*$")


def inline(text: str) -> str:
    text = re.sub(r":[\w:+-]+:`([^`<]+?)\s*<[^>`]+>`", r"\1", text)  # :ref:`text <target>`
    text = re.sub(r":[\w:+-]+:`~?([^`]+)`", r"\1", text)  # :c:func:`k_sleep`
    text = re.sub(r"`([^`<]+?)\s*<[^>`]+>`_{1,2}", r"\1", text)
    text = re.sub(r"``([^`]+)``", r"\1", text)
    text = re.sub(r"\|(\w+)\|", r"\1", text)
    return re.sub(r"\*\*([^*]+)\*\*", r"\1", text)


def plain(rst: str) -> str:
    """Headings become `# Heading`. Pictures, link targets and API listings go away."""
    lines, out, i = rst.splitlines(), [], 0
    levels: list[str] = []
    while i < len(lines):
        line = lines[i]
        after = lines[i + 1] if i + 1 < len(lines) else ""
        if RULE.match(line) and i + 2 < len(lines) and RULE.match(lines[i + 2]) and after.strip():
            i += 1  # a rule above the heading too
            continue
        if (
            line.strip()
            and not line[0].isspace()
            and RULE.match(after)
            and len(after) >= len(line) - 1
        ):
            mark = after[0]
            if mark not in levels:
                levels.append(mark)
            out += ["", "#" * (levels.index(mark) + 1) + " " + inline(line.strip()), ""]
            i += 2
            continue
        if re.match(r"^\s*\.\. _[^:]+:", line):
            i += 1
            continue
        if m := re.match(r"^(\s*)\.\. ([\w:-]+)::\s*(.*)$", line):
            indent, name, rest = len(m[1]), m[2], m[3]
            i += 1
            body = []
            while i < len(lines) and (
                not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > indent
            ):
                body.append(lines[i])
                i += 1
            if name in DROP:
                continue
            body = [b for b in body if not KEEP_OPTIONS.match(b)]
            if name in ("note", "warning", "important", "tip", "attention", "caution", "hint"):
                out.append(f"{name.capitalize()}: {inline(rest)}")
            elif rest and name not in ("code-block", "code", "literalinclude"):
                out.append(inline(rest))
            out += [b if name in ("code-block", "code") else inline(b) for b in body]
            continue
        if line.startswith(".. "):  # a comment
            i += 1
            while i < len(lines) and (
                lines[i].startswith("   ")
                or (not lines[i].strip() and i + 1 < len(lines) and lines[i + 1].startswith("   "))
            ):
                i += 1
            continue
        if not RULE.match(line):
            out.append(inline(line.rstrip()))
        i += 1
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip() + "\n"


def issue(x: dict) -> str:
    """Issues are written by people, so names and addresses are taken out."""

    def clean(text):
        text = re.sub(r"<!--.*?-->", "", text or "", flags=re.S)
        text = re.sub(r"(?<![\w.])@[\w-]+", "someone", text)
        # Links to profiles and forks name people too. The project's own links stay.
        text = re.sub(
            r"(github(?:usercontent)?\.com/)(?!zephyrproject-rtos)[\w-]+", r"\1someone", text
        )
        text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[address]", text)
        text = re.sub(r"!\[[^\]]*\]\([^)]*\)|<img[^>]*>", "", text)
        text = re.sub(r"/(?:home|Users)/[\w.-]+", "/home/user", text)
        text = re.sub(r"^#+ *", "", text.replace("\r", ""), flags=re.M)
        return re.sub(r"\n{3,}", "\n\n", text).strip()

    parts = [f"# Issue {x['number']}: {x['title']}", "", clean(x["body"])[:3000]]
    for c in x["comments"]:
        parts += ["", "## Reply", "", clean(c)[:1500]]
    return "\n".join(parts) + "\n"


def main() -> None:
    docs, issues = Path(sys.argv[1]), Path(sys.argv[2])
    for old in [*OUT.glob("docs/**/*.md"), *OUT.glob("issues/*.md")]:
        old.unlink()
    n = 0
    for f in sorted(docs.rglob("*.rst")):
        text = plain(f.read_text())
        if len(text.split()) < 60:
            continue
        to = OUT / "docs" / f.relative_to(docs).with_suffix(".md")
        to.parent.mkdir(parents=True, exist_ok=True)
        to.write_text(text)
        n += 1
    (OUT / "issues").mkdir(exist_ok=True)
    rows = [json.loads(line) for line in issues.read_text().splitlines()]
    for x in rows:
        (OUT / "issues" / f"{x['number']}.md").write_text(issue(x))
    words = sum(len(f.read_text().split()) for f in OUT.glob("**/*.md"))
    print(f"{n} pages, {len(rows)} issues, {words} words")


if __name__ == "__main__":
    main()
