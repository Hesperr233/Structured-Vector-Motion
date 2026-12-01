import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from . import armor_validation
from .armor_validation import rectangle_bands, validate


class ArmorValidationTest(unittest.TestCase):
    def test_bands_preserve_separate_runs_in_each_row(self):
        mask = np.array([[1, 1, 0, 1], [1, 1, 0, 1], [0, 1, 0, 1]], dtype=np.uint8)
        rectangles, iou = rectangle_bands(mask, step=2)
        self.assertEqual(rectangles, [(0, 0, 2, 2), (3, 0, 1, 2), (1, 2, 1, 1), (3, 2, 1, 1)])
        self.assertEqual(iou, 1.0)

    def test_refuses_a_different_file_without_publishing(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            input_file = parent / "unmatched.mp4"
            input_file.write_bytes(b"unmatched")
            output = parent / "candidate"
            with self.assertRaisesRegex(ValueError, "Source SHA-256 does not match"):
                validate(input_file, output)
            self.assertFalse(output.exists())


class ArmorValidationIOTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.input_file = self.root / "synthetic.mp4"
        self.output = self.root / "candidate"
        self.input_file.write_bytes(b"Synthetic input bytes for the Armor mock decoder\n")
        self.source_hash = hashlib.sha256(self.input_file.read_bytes()).hexdigest()
        labels = self.root / "labels.json"
        labels.write_text(
            json.dumps(
                {
                    "source_sha256": self.source_hash,
                    "source_frame_range": [0, 2],
                    "anchor_polygon": [[940, 480], [1060, 480], [1060, 560], [940, 560]],
                    "motion_keyframes": [0, 1, 2],
                    "manual_landmarks": {str(tick): [[960, 500]] for tick in range(3)},
                    "edit": {"tick": 1, "delta_x": 24},
                }
            ),
            encoding="utf-8",
        )
        self.enterContext(patch.object(armor_validation, "LABELS", labels))
        self.frame = np.zeros((armor_validation.HEIGHT, armor_validation.WIDTH, 3), dtype=np.uint8)
        for y in range(487, 555, 9):
            for x in range(947, 1055, 9):
                self.frame[y : y + 4, x : x + 4] = 255
        self.enterContext(patch.object(armor_validation, "decode", self.decode_snapshot))

    def decode_snapshot(self, path, start, stop):
        self.assertNotEqual(path, self.input_file)
        self.snapshot = path
        self.decoder_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(self.decoder_hash, self.source_hash)
        for tick in range(start, stop + 1):
            yield tick, self.frame

    def assert_temporary_files_removed(self):
        self.assertFalse(self.snapshot.parent.exists())
        self.assertEqual(list(self.root.glob(".armor-validation-*")), [])

    def test_reports_and_authors_the_bytes_used_by_the_mock_decoder(self):
        original = self.input_file.read_bytes()
        replacement = b"Synthetic replacement at the original path"

        def replace_original(path, start, stop):
            self.input_file.write_bytes(replacement)
            try:
                yield from self.decode_snapshot(path, start, stop)
            finally:
                self.input_file.write_bytes(original)

        with patch.object(armor_validation, "decode", replace_original):
            report = validate(self.input_file, self.output)

        self.assertEqual(self.input_file.read_bytes(), original)
        self.assertEqual(report["source_sha256"], self.decoder_hash)
        self.assertEqual(report["editing"]["source_artifact_id"], f"artifact:{self.decoder_hash}")
        self.assertEqual(json.loads((self.output / "report.json").read_bytes()), report)
        self.assertEqual(
            {path.name for path in self.output.iterdir()},
            {
                "before.svm.json",
                "after.svm.json",
                "before.svg",
                "after.svg",
                "comparison.png",
                "report.json",
            },
        )
        for name in ("before", "after"):
            document = json.loads((self.output / f"{name}.svm.json").read_bytes())
            self.assertEqual(
                document["references"][0]["content_hash"], f"sha256:{self.decoder_hash}"
            )
        png = np.frombuffer((self.output / "comparison.png").read_bytes(), np.uint8)
        self.assertEqual(cv2.imdecode(png, cv2.IMREAD_COLOR).shape, (282, 1110, 3))
        self.assert_temporary_files_removed()
        print(
            f"Synthetic Armor original SHA-256 {self.source_hash}\n"
            f"Mock decoder snapshot SHA-256 {self.decoder_hash}"
        )

    def test_decoder_failure_leaves_no_snapshot_or_outputs(self):
        def fail_during_decode(path, start, stop):
            yield from self.decode_snapshot(path, start, start)
            raise ValueError("Injected decoder failure")

        with (
            patch.object(armor_validation, "decode", fail_during_decode),
            self.assertRaisesRegex(ValueError, "Injected decoder failure"),
        ):
            validate(self.input_file, self.output)

        self.assertFalse(self.output.exists())
        self.assert_temporary_files_removed()

    def test_png_encoding_failure_leaves_no_outputs(self):
        def fail_png(extension, image):
            self.assertFalse(self.output.exists())
            return False, None

        with (
            patch.object(cv2, "imencode", fail_png),
            self.assertRaisesRegex(ValueError, "Could not write the comparison image"),
        ):
            validate(self.input_file, self.output)

        self.assertFalse(self.output.exists())
        self.assertEqual(hashlib.sha256(self.input_file.read_bytes()).hexdigest(), self.source_hash)
        self.assert_temporary_files_removed()

    def test_partial_write_failures_leave_no_outputs(self):
        write_bytes = Path.write_bytes

        for filename in ("comparison.png", "report.json"):
            with self.subTest(filename=filename):

                def fail_write(path, data, failing_name=filename):
                    if path.name == failing_name:
                        self.assertFalse(self.output.exists())
                        self.assertTrue((path.parent / "after.svg").is_file())
                        write_bytes(path, b"partial write")
                        raise OSError("Injected write failure")
                    return write_bytes(path, data)

                with (
                    patch.object(Path, "write_bytes", fail_write),
                    self.assertRaisesRegex(OSError, "Injected write failure"),
                ):
                    validate(self.input_file, self.output)

                self.assertFalse(self.output.exists())
                self.assert_temporary_files_removed()

    def test_late_empty_destination_is_preserved(self):
        publish_directory = armor_validation.publish_directory

        def create_concurrent_destination(staged, output):
            output.mkdir()
            publish_directory(staged, output)

        with (
            patch.object(armor_validation, "publish_directory", create_concurrent_destination),
            self.assertRaises(FileExistsError),
        ):
            validate(self.input_file, self.output)

        self.assertTrue(self.output.is_dir())
        self.assertEqual(list(self.output.iterdir()), [])
        self.assert_temporary_files_removed()
