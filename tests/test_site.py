"""The standalone study page must remain reproducible and work without a server."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from atmosquant import site


class StaticPageTests(unittest.TestCase):
    def test_public_build_is_byte_identical(self):
        compiled = site.compile_page()
        self.assertEqual(compiled, site.PAGE.read_bytes())
        self.assertNotIn(site.MARKER.encode(), compiled)
        self.assertEqual(compiled.count(b'id="evidence"'), 1)

    def test_embedded_strings_cannot_close_script(self):
        values = {"label": "</script><p>深圳</p>"}
        template = '<script type="application/json" id="evidence">' + site.MARKER + '</script>'
        result = site.render(template, values).decode()
        self.assertEqual(result.count("</script>"), 1)
        self.assertEqual(json.loads(result.split(">", 1)[1].split("</script>")[0]), values)
        for invalid in ("", template + template, "<p>" + site.MARKER + "</p>"):
            with self.assertRaises(ValueError):
                site.render(invalid, values)
        with self.assertRaises(ValueError):
            site.render(template, {"value": float("nan")})

    def test_mislabelled_selector_or_calendar_stops_the_build(self):
        raw = (site.DOCS / "walkforward.json").read_bytes()
        for field, bad in (("n", 945), ("folds", 46), ("one_way_bp", 9), ("delay_days", 5)):
            report = json.loads(raw)
            report["studies"][0][field] = bad
            with self.assertRaises(ValueError):
                site.check_labels(report)
        report = json.loads(raw)
        report["studies"][1]["fee_grid"]["20"]["joint"] = 100
        with self.assertRaises(ValueError):
            site.check_labels(report)

    def test_source_disagreement_cannot_replace_the_release(self):
        with TemporaryDirectory() as folder:
            docs = Path(folder)
            (docs / "walkforward.json").write_bytes((site.DOCS / "walkforward.json").read_bytes())
            rows = (site.DOCS / "months.csv").read_text().splitlines()
            (docs / "months.csv").write_text("\n".join(rows[:-1]))
            with self.assertRaises(ValueError):
                site.compile_page(docs)

    def test_failed_replacement_removes_staging_file_only(self):
        with TemporaryDirectory() as folder:
            target = Path(folder) / "history.html"
            target.write_bytes(b"original")
            with patch.object(site.os, "replace", side_effect=OSError("write error")):
                with self.assertRaises(OSError):
                    site.publish(target, b"replacement")
            self.assertEqual(target.read_bytes(), b"original")
            self.assertEqual(list(Path(folder).iterdir()), [target])
            site.publish(target, b"replacement")
            self.assertEqual(target.read_bytes(), b"replacement")


if __name__ == "__main__":
    unittest.main()
