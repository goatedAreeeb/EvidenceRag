import io
import tempfile
import unittest
import zipfile
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from evidencerag.core import ValidationError, sha256
from evidencerag.ingest import sources


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory(dir="."))
        self.path = Path(folder) / "scifact.zip"
        self.enterContext(patch.object(sources, "ARCHIVE", self.path))
        self.client = self.enterContext(patch.object(sources.urllib.request, "build_opener"))
        self.open = self.client.return_value.open

    def test_verified_download_only_uses_known_members_and_is_idempotent(self):
        memory = io.BytesIO()
        fixture = sources.Source.load("fixture")
        with zipfile.ZipFile(memory, "w") as archive:
            for name, data in sources.read_source(fixture).items():
                archive.writestr(f"scifact/{name}", data)
            archive.writestr("../untrusted", b"ignore")
        raw = memory.getvalue()
        self.open.return_value = io.BytesIO(raw)
        spec = replace(
            sources.Source.load("scifact"), files=fixture.files, archive_sha256=sha256(raw)
        )
        with patch.object(sources.Source, "load", return_value=spec):
            self.assertEqual(sources.fetch(), spec)
            self.assertEqual(sources.fetch(), spec)
        self.open.assert_called_once_with(sources.URL, timeout=15)
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_invalid_existing_archive_is_never_replaced(self):
        self.path.write_bytes(b"private")
        with self.assertRaisesRegex(ValidationError, "SHA-256"):
            sources.fetch()
        self.assertEqual(self.path.read_bytes(), b"private")
        self.open.assert_not_called()

    def test_bad_download_or_timeout_leaves_no_partial_archive(self):
        self.open.side_effect = [io.BytesIO(b"bad"), TimeoutError("private")]
        for _ in range(2):
            with self.assertRaises(ValidationError) as err:
                sources.fetch()
            self.assertNotIn("private", str(err.exception))
            self.assertFalse(self.path.exists())

    def test_excess_data_or_time_is_rejected(self):
        self.open.return_value = io.BytesIO(b"bad")
        with (
            patch.object(sources, "MAX_ARCHIVE", 2),
            self.assertRaisesRegex(ValidationError, "time or size"),
        ):
            sources.fetch()
        self.open.return_value = io.BytesIO(b"bad")
        with (
            patch.object(sources.time, "monotonic", side_effect=[0, 91]),
            self.assertRaisesRegex(ValidationError, "time or size"),
        ):
            sources.fetch()
        self.assertFalse(self.path.exists())

    def test_loader_stays_offline_if_missing(self):
        with self.assertRaisesRegex(ValidationError, "missing"):
            sources.read_source(sources.Source.load("scifact"))
        self.open.assert_not_called()
