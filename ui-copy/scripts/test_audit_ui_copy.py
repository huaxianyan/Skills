#!/usr/bin/env python3
"""界面文案体检的回归测试，临时文件由 TemporaryDirectory 清理。"""

import sys
import tempfile
import unittest
from pathlib import Path

import audit_ui_copy as audit


AXAML = """<Window Title="收艇记账">
  <StackPanel>
    <TextBlock Text="截图识别收艇掉落，计价入账。" />
    <TextBlock Text="刷新" />
    <TextBlock Text="{Binding Subtitle}" />
    <TextBlock>把收艇截图拖到这里</TextBlock>
    <Button Content="读取剪贴板" ToolTip.Tip="从剪贴板读一张图" />
    <TextBlock Text="Refresh" />
  </StackPanel>
</Window>
"""

HTML = """<section>
  <h2>收艇记录</h2>
  <p>每一笔收艇的明细，逐条核对、删除。</p>
  <img src="a.png" alt="图标">
  <button aria-label="删除这一条记录，删掉后无法恢复">删除</button>
</section>
"""


class AuditTests(unittest.TestCase):
    def scan(self, name, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / name
            path.write_text(text, encoding="utf-8")
            return audit.scan_file(path)

    def texts(self, hits):
        return [hit.text for hit in hits]

    def test_xaml_attributes_and_text_nodes(self):
        hits = self.scan("Main.axaml", AXAML)
        found = self.texts(hits)
        self.assertIn("截图识别收艇掉落，计价入账。", found)
        self.assertIn("把收艇截图拖到这里", found)
        self.assertIn("从剪贴板读一张图", found)

    def test_short_and_ascii_are_scanned_not_filtered(self):
        # 长度是报告阶段的判断，扫描阶段只过滤绑定和纯英文
        hits = self.scan("Main.axaml", AXAML)
        found = self.texts(hits)
        self.assertIn("刷新", found)
        self.assertNotIn("{Binding Subtitle}", found)
        self.assertNotIn("Refresh", found)

    def test_html_text_and_aria(self):
        hits = self.scan("index.html", HTML)
        found = self.texts(hits)
        self.assertIn("收艇记录", found)
        self.assertIn("每一笔收艇的明细，逐条核对、删除。", found)
        self.assertIn("删除这一条记录，删掉后无法恢复", found)
        # 按钮文字同样是用户可见文案，只是短，由报告阶段按阈值决定要不要提
        self.assertIn("删除", found)
        # alt 也是替代文本，扫到之后由人判断有没有意义
        self.assertIn("图标", found)

    def test_line_numbers(self):
        hits = self.scan("Main.axaml", AXAML)
        by_text = {hit.text: hit.line for hit in hits}
        self.assertEqual(by_text["截图识别收艇掉落，计价入账。"], 3)
        self.assertEqual(by_text["把收艇截图拖到这里"], 6)

    def test_json_language_resource(self):
        source = (
            "{\n"
            '  "app.title": "收艇记账",\n'
            '  "characters.addHint": "收艇收益按日志里写的角色名归属，每个角色各记各的。",\n'
            '  "app.count": 3\n'
            "}\n"
        )
        hits = self.scan("language-zh-Hans.json", source)
        by_key = {hit.kind: hit for hit in hits}
        self.assertEqual(by_key["app.title"].line, 2)
        self.assertTrue(by_key["characters.addHint"].text.startswith("收艇收益"))
        self.assertNotIn("app.count", by_key)

    def test_directory_skips_plain_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "language-zh-Hans.json").write_text('{"a": "文字"}', encoding="utf-8")
            (root / "appsettings.json").write_text('{"a": "文字"}', encoding="utf-8")
            (root / "View.axaml").write_text('<TextBlock Text="文字" />', encoding="utf-8")
            names = sorted(path.name for path in audit.collect_files([root]))
        self.assertEqual(names, ["View.axaml", "language-zh-Hans.json"])

    def test_resx_entries(self):
        source = (
            "<root>\n"
            '  <data name="Title" xml:space="preserve"><value>收艇记账</value></data>\n'
            '  <data name="Hint" xml:space="preserve"><value>截图识别收艇掉落，计价入账。</value></data>\n'
            "</root>\n"
        )
        hits = self.scan("Strings.resx", source)
        by_key = {hit.kind: hit.text for hit in hits}
        self.assertEqual(by_key["Hint"], "截图识别收艇掉落，计价入账。")
        self.assertEqual(by_key["Title"], "收艇记账")

    def test_threshold_boundary(self):
        twelve = "一" * 12
        thirteen = "一" * 13
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.axaml"
            path.write_text(
                '<TextBlock Text="%s" />\n<TextBlock Text="%s" />\n' % (twelve, thirteen),
                encoding="utf-8",
            )
            hits = audit.scan_file(path)
        long_texts = [hit.text for hit in hits if len(hit.text) > 12]
        self.assertEqual(long_texts, [thirteen])


if __name__ == "__main__":
    unittest.main()
