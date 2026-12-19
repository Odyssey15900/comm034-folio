from io import BytesIO
from unittest import TestCase
from zipfile import ZipFile
from pathlib import Path
from infra.publish import pack


class ReleaseTest(TestCase):
    def test_deployment_contents(self):
        target = BytesIO()
        stamp = pack(target)
        self.assertEqual(ZipFile(target).read("build.txt").decode(), stamp)
        names = set(ZipFile(target).namelist())
        self.assertTrue({"function_app.py", "app.py", "host.json", "schema.sql",
                         "templates/report.html", "static/folio.js"} <= names)
        self.assertTrue(all(x.endswith((".py", ".html", ".css", ".js", ".svg",
                                        ".sql", ".json", "build.txt", "requirements.txt")) for x in names))
        self.assertTrue((Path(__file__).parents[1] / "infra/data/main.tf").is_file())
