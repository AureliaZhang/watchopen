import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("watchopen_package", ROOT / "scripts/package-release.py")
PACKAGE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PACKAGE)


class PublicPackageTests(unittest.TestCase):
    def source(self, root):
        (root / "README.md").write_text("source")
        (root / "LICENSE").write_text("GPL")

    def test_runtime_identity_and_reference_data_are_excluded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.source(root)
            for relative in ["identity/offline-mfi/identity.pk8", ".runtime/verification.json",
                             "logs/session.jsonl", ".bootstrap/source.apk", "references/private.txt"]:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("private test data")
            paths = PACKAGE.selected_files(root)
            self.assertEqual({p.name for p in paths}, {"README.md", "LICENSE"})

    def test_secret_inside_source_directory_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.source(root)
            (root / "scripts").mkdir()
            (root / "scripts/secret.pem").write_text("private test data")
            with self.assertRaises(ValueError):
                PACKAGE.selected_files(root)

    def test_symlink_and_embedded_private_key_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.source(root)
            (root / "scripts").mkdir()
            path = root / "scripts/key.py"
            path.write_text("-----BEGIN PRIVATE KEY-----\n" + "A" * 40 + "\n-----END PRIVATE KEY-----")
            with self.assertRaises(ValueError):
                PACKAGE.selected_files(root)
            path.unlink()
            path.symlink_to(root / "README.md")
            with self.assertRaises(ValueError):
                PACKAGE.selected_files(root)

    def test_zip_preserves_executable_mode_and_has_checksum(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.source(root)
            launch = root / "打开WatchOpen.command"
            launch.write_text("#!/bin/bash\n")
            launch.chmod(0o755)
            output = root / "dist/source.zip"
            PACKAGE.package(root, output)
            with zipfile.ZipFile(output) as archive:
                entry = archive.getinfo("watchopen/打开WatchOpen.command")
                self.assertEqual((entry.external_attr >> 16) & 0o777, 0o755)
            self.assertTrue(output.with_suffix(".zip.sha256").exists())
