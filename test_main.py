import tempfile
import unittest
from pathlib import Path
from main import build, render_markdown, slug


class DocsTests(unittest.TestCase):
    def test_render_and_escape(self):
        result = render_markdown('# Title\n\n<script>x</script>\n\n- first\n- second\n\n```py\nx < 3\n```')
        self.assertIn('<h1>Title</h1>', result)
        self.assertIn('&lt;script&gt;', result)
        self.assertIn('<ul><li>first</li><li>second</li></ul>', result)
        self.assertIn('x &lt; 3', result)
        self.assertNotIn('<script>', result)

    def test_build_and_existing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "docs"
            source.mkdir()
            (source / "Intro.md").write_text('# Введение\n\nHello.', encoding="utf-8")
            result = build(source, root / "site")
            self.assertEqual(result["pages"], 1)
            self.assertIn('pages/intro.html', (root / "site/index.html").read_text(encoding="utf-8"))
            self.assertIn('Введение', (root / "site/pages/intro.html").read_text(encoding="utf-8"))
            with self.assertRaises(FileExistsError):
                build(source, root / "site")

    def test_collisions_and_output_location(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "docs"
            source.mkdir()
            (source / "A b.md").write_text("# One", encoding="utf-8")
            (source / "A-b.md").write_text("# Two", encoding="utf-8")
            output = Path(directory) / "site"
            with self.assertRaises(ValueError):
                build(source, output)
            self.assertFalse(output.exists())
            with self.assertRaises(ValueError):
                build(source, source / "site")

    def test_bad_fence_and_slug(self):
        with self.assertRaises(ValueError):
            render_markdown("```\nunclosed")
        for name in ["!!!", "con", "lpt1"]:
            with self.assertRaises(ValueError):
                slug(name)


if __name__ == "__main__":
    unittest.main()
