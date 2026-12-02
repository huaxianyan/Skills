#!/usr/bin/env python3
"""检查 GitHub Release 页面正文是否够短，并链接到该版本的完整文档。

发布说明与完整文档是两件东西：

- **页面正文**：只在线，简述这一版改了什么、要不要动作。一段概述、新功能与
  问题修复分节、一条指向完整文档的链接。
- **完整文档**：``docs/release-notes/v<版本>.md``，写多详细都可以，不受本脚本约束。

所以本脚本默认用 ``--tag`` 从 GitHub 拉线上正文来查，而不是去查仓库里那份完整文档。
需要离线校验时用 ``--body`` 指一个本地正文文件。

用法：
    python verify_release_notes.py --tag v0.2.0
    python verify_release_notes.py --body body.md
    python verify_release_notes.py --tag v0.2.0 --repo owner/repo --forbidden '## 迁移指南'

Python 3.7 以上，无第三方依赖（``--tag`` 需要已登录的 ``gh``）。
"""

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import argparse
import re
import sys
from pathlib import Path

# 新功能与问题修复分开描述，至少出现其中一节
FEATURE_HEADINGS = ("## 新功能", "## 新特性", "## 新增功能")
FIX_HEADINGS = ("## 问题修复", "## 修复", "## Bug 修复", "## 缺陷修复")
DEFAULT_FORBIDDEN_HEADINGS = (
    "## 使用说明",
    "## 真机验收",
    "## 构建与兼容范围",
    "## 兼容边界",
)
# 身份节至多出现一个，通常由工作流追加
IDENTITY_HEADINGS = ("## 版本信息", "## 构建信息")
# 指向仓库内某个标签下的文档，例如 /blob/v0.2.0/docs/architecture.md
DEFAULT_LINK_PATTERN = r"/blob/v[^/\s]+/"
DEFAULT_NOTES_DIR = "docs/release-notes"
DEFAULT_MAX_LINES = 40


def fetch_body(tag, repo=None):
    """从线上 Release 取正文。返回 (text, error)。"""
    command = ["gh", "release", "view", tag, "--json", "body", "-q", ".body"]
    if repo:
        command += ["--repo", repo]
    try:
        completed = subprocess.run(command, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return None, "gh is not installed; install it or pass --body <file>"
    if completed.returncode != 0:
        detail = (completed.stderr or "").strip()
        return None, "gh release view %s failed: %s" % (tag, detail)
    return completed.stdout, None


def without_fenced_code(lines):
    """保留行号，排除围栏代码中的示例标题和条目。"""
    result = []
    fence_char = None
    fence_length = 0
    for line in lines:
        match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence_char is None:
            if match:
                fence_char = match.group(1)[0]
                fence_length = len(match.group(1))
                result.append("")
            else:
                result.append(line)
        else:
            if (match and match.group(1)[0] == fence_char
                    and len(match.group(1)) >= fence_length
                    and not match.group(2).strip()):
                fence_char = None
            result.append("")
    return result


def section_body(lines, headings):
    """取第一个命中的节标题下面的正文行。找不到返回 None。"""
    for index, line in enumerate(lines):
        if line.strip() in headings:
            stripped = line.strip()
            level = len(stripped) - len(stripped.lstrip("#"))
            body = []
            for follow in lines[index + 1:]:
                stripped = follow.strip()
                if re.match(r"^#{1,6}\s", stripped):
                    heading_level = len(stripped) - len(stripped.lstrip("#"))
                    if heading_level <= level:
                        break
                    continue
                if stripped:
                    body.append(stripped)
            return body
    return None


def check(path, feature_headings, fix_headings, forbidden, identity, link_re, max_lines,
          label=None):
    errors = []
    shown = label or str(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return ["%s: cannot read (%s)" % (shown, exc)]

    lines = text.splitlines()
    if not lines:
        return ["%s: file is empty" % shown]

    line_count = len(lines)
    lines = without_fenced_code(lines)
    if lines[0].startswith("# "):
        errors.append(
            "%s: must not start with an H1 heading; drop the product/version title line" % shown)
    for heading in forbidden:
        if any(line.strip() == heading for line in lines):
            errors.append(
                "%s: must not contain the section %r; details belong in docs/"
                % (shown, heading))
    identity_hits = [line.strip() for line in lines if line.strip() in identity]
    if len(identity_hits) > 1:
        errors.append(
            "%s: keep only one version/build identity section, found %r"
            % (shown, identity_hits))

    # 新功能与问题修复分开描述，至少出现其中一节
    feature_body = section_body(lines, feature_headings)
    fix_body = section_body(lines, fix_headings)
    if feature_body is None and fix_body is None:
        errors.append(
            "%s: missing both the feature section %r and the fix section %r; "
            "describe new features and bug fixes separately"
            % (shown, feature_headings[0], fix_headings[0]))
    for headings in (feature_headings, fix_headings):
        # 检查每个出现的分类标题，避免只检查第一个而漏掉空节。
        for heading in headings:
            body = section_body(lines, (heading,))
            if body is not None and not any(
                    re.match(r"^[-*+]\s+\S", line) for line in body):
                errors.append("%s: section %r must contain an update list item"
                              % (shown, heading))

    if not link_re.search(text):
        errors.append(
            "%s: missing a link to the detailed record (expected a /blob/v<tag>/ URL)" % shown)
    if line_count > max_lines:
        errors.append(
            "%s: %d lines exceeds the %d-line brevity limit" % (shown, line_count, max_lines))
    return errors


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="check versioned release notes",
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("notes", nargs="*", help="page body files to check")
    parser.add_argument("--tag", help="release tag; its live body on GitHub is checked")
    parser.add_argument("--repo", help="owner/repo for --tag (default: current repo)")
    parser.add_argument("--body", help="read the page body from a local file instead of GitHub")
    parser.add_argument("--max-lines", type=int, default=DEFAULT_MAX_LINES,
                        help="line limit (default: %(default)s)")
    parser.add_argument("--feature-heading", action="append", default=[],
                        help="extra feature section heading, repeatable "
                             "(defaults: %s)" % ", ".join(FEATURE_HEADINGS))
    parser.add_argument("--fix-heading", action="append", default=[],
                        help="extra fix section heading, repeatable "
                             "(defaults: %s)" % ", ".join(FIX_HEADINGS))
    parser.add_argument("--link-pattern", default=DEFAULT_LINK_PATTERN,
                        help="regex the detail link must match (default: %(default)s)")
    parser.add_argument("--forbidden", action="append", default=[],
                        help="extra forbidden section heading, repeatable")
    args = parser.parse_args()

    targets = []
    temporary = []
    for item in args.notes:
        targets.append((item, Path(item)))
    if args.body:
        targets.append(("--body %s" % args.body, Path(args.body)))
    if args.tag:
        text, error = fetch_body(args.tag, args.repo)
        if error:
            print(error, file=sys.stderr)
            return 2
        handle, temp_path = tempfile.mkstemp(suffix=".md", prefix="release-body-")
        with open(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
        temporary.append(temp_path)
        targets.append(("%s (live body)" % args.tag, Path(temp_path)))
    if not targets:
        print("give a page body file, --body <file>, or --tag <tag>", file=sys.stderr)
        return 2

    try:
        link_re = re.compile(args.link_pattern)
    except re.error as exc:
        print("invalid --link-pattern: %s" % exc, file=sys.stderr)
        return 2

    forbidden = list(DEFAULT_FORBIDDEN_HEADINGS)
    for item in args.forbidden:
        if item not in forbidden:
            forbidden.append(item)

    feature_headings = list(FEATURE_HEADINGS)
    for item in args.feature_heading:
        if item not in feature_headings:
            feature_headings.append(item)
    fix_headings = list(FIX_HEADINGS)
    for item in args.fix_heading:
        if item not in fix_headings:
            fix_headings.append(item)

    errors = []
    try:
        for label, path in targets:
            if not path.is_file():
                errors.append("%s: file does not exist" % label)
                continue
            errors.extend(check(path, feature_headings, fix_headings, forbidden,
                                IDENTITY_HEADINGS, link_re, args.max_lines, label=label))
    finally:
        for item in temporary:
            try:
                Path(item).unlink()
            except OSError:
                pass

    if errors:
        print("release note format check failed:", file=sys.stderr)
        for error in errors:
            print("- %s" % error, file=sys.stderr)
        return 1
    print("verified across %d target(s)" % len(targets))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
