#!/usr/bin/env python3
"""界面文案体检：把界面源码里会被用户读到的文字列出来，标出超出长度阈值的条目。

判据在 `ui-copy/SKILL.md`：解释性文字默认不该存在，一两句以上的说明基本都该删或进
tooltip。本脚本不做语义判断，只负责把候选文案摊在眼前，外加一条长度红线。

扫描范围：
    .axaml .xaml    Text= Content= Header= Watermark= PlaceholderText= Title=
                    Description= Caption= Label= Footer= ToolTip.Tip=，以及元素文本节点
    .html .htm .jsx .tsx .vue .svelte
                    标签之间的文本节点，以及 aria-label= title= placeholder= alt= label=
    .json .resx     语言资源。XAML 里写 `{loc:Tr xxx}` 的项目，中文全在这里

目录递归时只认名字像语言资源的 .json（`language-*`、`strings*`、`locales*`、`i18n*`），
避免把配置与数据文件当成文案。显式传入的 .json 一律扫。

自动跳过：空值、无中文的文案（英文界面不查）、以 `{` 开头的绑定或静态资源引用。

报告分三组，按 key 判断归属：
    **说明类**：`*.subtitle` `*.hint` `*.footer` `*.tip` `*.description` 这类 key，无论长短
        全部列出来逐条确认。这类文案默认就不该存在。
    **必要类**：`validation.*` `*.failed` `*.warning` `*.confirm` `*.no*` `*.empty` 这类，
        校验、错误、空状态与后果提示必须写清楚，不按长度报。
    **其他**：按 `--max-chars` 报。带 `{0}` 占位符的不按长度判，它的长度由运行时数据
        决定。

用法：
    python audit_ui_copy.py src/
    python audit_ui_copy.py --diff HEAD~1 .        # 只看这次提交新增的文案
    python audit_ui_copy.py --lang zh src/         # 只扫中文语言资源
    python audit_ui_copy.py --max-chars 20 .       # 放宽长度阈值

有说明类或超长时退出码 1，可以当提交前的一道关。Python 3.7 以上，无第三方依赖。
"""

import argparse
import html
import json
import re
import subprocess
import sys
from collections import namedtuple
from pathlib import Path

Hit = namedtuple("Hit", "path line kind text")

MARKUP_EXTS = {".axaml", ".xaml", ".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte"}
RESOURCE_EXTS = {".json", ".resx"}
LOCALE_NAME = re.compile(r"^(language|strings|locales?|i18n)", re.I)
SKIP_DIRS = {".git", "bin", "obj", "node_modules", ".vs", ".idea", "dist", "build"}

XAML_ATTRS = (
    "Text",
    "Content",
    "Header",
    "Watermark",
    "PlaceholderText",
    "Title",
    "Description",
    "Caption",
    "Label",
    "Footer",
    "ToolTip.Tip",
)
HTML_ATTRS = ("aria-label", "title", "placeholder", "alt", "label")

CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
TEXT_NODE = re.compile(r">([^<>{}]{1,400})<")
RESX_ENTRY = re.compile(r'<data\s+name="([^"]+)"[^>]*>(.*?)</data>', re.S)
RESX_VALUE = re.compile(r"<value>(.*?)</value>", re.S)

EXPLAIN_KEY = re.compile(
    r"(^|[._]|[a-z])(Subtitle|Hint|Footer|Tip|Note|Description|Desc|Help|Intro|Banner|Explain|Guide)($|[._\d]|[A-Z])",
    re.I,
)
REQUIRED_KEY = re.compile(
    r"(^|[._]|[a-z])(Validation|Error|Failed|Failure|Warning|Confirm|Required|Duplicate|Toast|"
    r"NotFound|NotReady|No(?=[A-Z])|Empty|Invalid|Missing|Unknown|Busy)($|[._\d]|[A-Z])",
    re.I,
)


def _attr_pattern(name):
    # 前面不能接标识符字符或点，否则 ToolTip.Tip 会被当成 Tip
    return re.compile(r"(?<![\w.])" + re.escape(name) + r'\s*=\s*"([^"\n]*)"')


ATTR_PATTERNS = [(name, _attr_pattern(name)) for name in XAML_ATTRS + HTML_ATTRS]


def _is_copy(text):
    stripped = text.strip()
    if not stripped:
        return False
    if stripped.startswith("{"):
        return False
    return bool(CJK.search(stripped))


def _line_of(src, pos):
    return src.count("\n", 0, pos) + 1


def scan_file(path):
    """返回该文件里所有用户可见文案。"""
    path = Path(path)
    if path.suffix.lower() == ".json":
        return scan_json(path)
    if path.suffix.lower() == ".resx":
        return scan_resx(path)

    src = path.read_text(encoding="utf-8", errors="replace")
    hits = []
    for name, pattern in ATTR_PATTERNS:
        for match in pattern.finditer(src):
            value = match.group(1)
            if not _is_copy(value):
                continue
            hits.append(Hit(str(path), _line_of(src, match.start()), name, value.strip()))
    for match in TEXT_NODE.finditer(src):
        value = match.group(1)
        if not _is_copy(value):
            continue
        hits.append(Hit(str(path), _line_of(src, match.start(1)), "text", value.strip()))
    return hits


def _line_of_key(src, key):
    found = re.search(r'"' + re.escape(key) + r'"\s*:', src)
    return _line_of(src, found.start()) if found else 1


def scan_json(path):
    src = Path(path).read_text(encoding="utf-8", errors="replace")
    try:
        data = json.loads(src)
    except ValueError:
        print("跳过（JSON 解析失败）：%s" % path, file=sys.stderr)
        return []
    if not isinstance(data, dict):
        return []
    hits = []
    for key, value in data.items():
        if not isinstance(value, str) or not _is_copy(value):
            continue
        hits.append(Hit(str(path), _line_of_key(src, key), key, value.strip()))
    return hits


def scan_resx(path):
    src = Path(path).read_text(encoding="utf-8", errors="replace")
    hits = []
    for entry in RESX_ENTRY.finditer(src):
        value = RESX_VALUE.search(entry.group(2))
        if not value:
            continue
        text = html.unescape(value.group(1))
        if not _is_copy(text):
            continue
        hits.append(
            Hit(str(path), _line_of(src, entry.start()), entry.group(1), text.strip())
        )
    return hits


def _is_resource(path):
    return path.suffix.lower() in RESOURCE_EXTS and LOCALE_NAME.match(path.name)


def collect_files(paths):
    files = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            for child in sorted(path.rglob("*")):
                if not child.is_file():
                    continue
                if any(part in SKIP_DIRS for part in child.parts):
                    continue
                if (
                    child.suffix.lower() not in MARKUP_EXTS
                    and not _is_resource(child)
                ):
                    continue
                files.append(child)
        elif path.is_file() and (
            path.suffix.lower() in MARKUP_EXTS
            or path.suffix.lower() in RESOURCE_EXTS
        ):
            files.append(path)
        else:
            print("跳过（不是界面文件）：%s" % raw, file=sys.stderr)
    return files


def changed_lines(ref, paths):
    """按 `git diff -U0` 取新增行，返回 {相对仓库根的路径: 行号集合}。"""
    result = {}
    proc = subprocess.run(
        ["git", "diff", "--unified=0", ref, "--"] + [str(p) for p in paths],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise SystemExit("git diff 失败：%s" % proc.stderr.strip())
    current = None
    for raw in proc.stdout.splitlines():
        if raw.startswith("+++ b/"):
            current = raw[6:].strip()
            result.setdefault(current, set())
        elif raw.startswith("@@") and current:
            found = re.search(r"\+(\d+)(?:,(\d+))?", raw)
            if not found:
                continue
            start = int(found.group(1))
            count = int(found.group(2) or 1)
            result[current].update(range(start, start + count))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="界面文案体检")
    parser.add_argument("paths", nargs="+", help="界面源码目录或文件")
    parser.add_argument(
        "--max-chars",
        type=int,
        default=12,
        help="文案超过这个字符数就报出来（默认 12）",
    )
    parser.add_argument(
        "--diff",
        metavar="REF",
        help="只看该 ref 以来新增的行，例如 HEAD~1",
    )
    parser.add_argument(
        "--lang",
        metavar="NAME",
        help="只扫文件名含该子串的语言资源，例如 zh",
    )
    parser.add_argument(
        "--show-all",
        action="store_true",
        help="列出全部候选文案",
    )
    args = parser.parse_args(argv)

    files = collect_files(args.paths)
    if args.lang:
        files = [
            path
            for path in files
            if path.suffix.lower() not in RESOURCE_EXTS or args.lang in path.name
        ]
    if not files:
        print("没有找到界面文件。")
        return 0

    added = changed_lines(args.diff, args.paths) if args.diff else None

    hits = []
    for path in files:
        for hit in scan_file(path):
            if added is not None:
                key = path.as_posix()
                if key not in added and str(path) not in added:
                    continue
                if hit.line not in added.get(key, added.get(str(path), set())):
                    continue
            hits.append(hit)

    hits.sort(key=lambda h: (h.path, h.line))

    def group(hit):
        if EXPLAIN_KEY.search(hit.kind):
            return "explain"
        if REQUIRED_KEY.search(hit.kind):
            return "required"
        return "other"

    explain = [h for h in hits if group(h) == "explain"]
    long_hits = [
        h
        for h in hits
        if group(h) not in ("explain", "required")
        and "{" not in h.text
        and len(h.text) > args.max_chars
    ]

    scope = "新增行" if args.diff else "全部"
    print("扫描 %d 个文件，%s候选文案 %d 条" % (len(files), scope, len(hits)))

    def show(title, items):
        if not items:
            return
        print("")
        print("%s（%d 条）" % (title, len(items)))
        for hit in items:
            shown = hit.text if len(hit.text) <= 60 else hit.text[:60] + "…"
            marks = []
            if group(hit) == "explain" and hit.text.count("。") >= 2:
                marks.append("连用句号，合成一句")
            suffix = "  ← " + "；".join(marks) if marks else ""
            print(
                "  %s:%d  [%s]  %d 字  %s%s"
                % (hit.path, hit.line, hit.kind, len(hit.text), shown, suffix)
            )

    if args.show_all:
        show("全部候选", hits)
    else:
        show("说明类，逐条确认留不留", explain)
        show("超过 %d 字" % args.max_chars, long_hits)

    if explain or long_hits:
        print("")
        print("说明类默认删或压成一句；超长的先想能不能挪进 tooltip。判据见 ui-copy/SKILL.md。")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
