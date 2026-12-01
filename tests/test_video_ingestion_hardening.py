"""S11D hardening regression: bounded oversized rejection and atomic publication.

These tests cover the two hardening gaps that the practice line is expected to
close on PR #3:

1. An oversized source must be rejected immediately at the ingestion boundary,
   without constructing a decoder, without publishing any derived artifact,
   without creating the CLI output directory, and without leaving a partial
   manifest anywhere.
2. CLI publication of an extracted bundle must behave atomically: an injected
   write interruption or filesystem failure must never leave a half-written
   final directory, must never touch an existing formal output, and must clean
   every staging location.

The publication-atomicity cases encode the target contract; on a baseline
whose CLI publication is still sequential they fail by design until the
practice line lands the fix.
"""

import json
import shutil
import struct
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from svm.artifacts import ArtifactStore
from svm.cli import main
from svm.video_ingestion import VideoIngestionError, VideoSampling, ingest_video

FIXTURE = Path(__file__).resolve().parents[1] / "examples/038-controlled-video-ingestion"
OVERSIZE = 32 * 1024 * 1024 + (1 << 20)


def oversized_riff(total: int) -> bytes:
    """A RIFF/AVI header claiming ``total`` bytes, padded past the ingest budget."""
    header = b"RIFF" + struct.pack("<I", total - 8) + b"AVI "
    return header + b"\x00" * (total - len(header))


def run_ingest(source: Path, output: Path) -> tuple[int, str]:
    stdout, stderr = StringIO(), StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        code = main(
            [
                "ingest-video",
                str(source),
                "--frame-index",
                "0",
                "--ticks-per-second",
                "12",
                "--output-directory",
                str(output),
            ]
        )
    return code, stderr.getvalue()


class S11DOversizedSourceTest(unittest.TestCase):
    def test_oversized_source_rejected_without_decode_or_publication(self):
        store = ArtifactStore()
        source = store.import_bytes(oversized_riff(OVERSIZE), media_type="video/x-msvideo")

        def no_decoder(*args, **kwargs):
            raise AssertionError("A decoder was constructed for an oversized source")

        with (
            patch("cv2.VideoCapture", side_effect=no_decoder) as capture,
            patch.object(store, "import_bytes", wraps=store.import_bytes) as publish,
            self.assertRaisesRegex(VideoIngestionError, "bounded RIFF AVI container"),
        ):
            ingest_video(store, source.document_reference(), VideoSampling((0, 1), 12))
        capture.assert_not_called()
        # No canonical frame PNG and no frame manifest may be derived.
        publish.assert_not_called()

    def test_cli_rejects_oversized_source_without_output_or_partial_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            source = parent / "oversized.avi"
            source.write_bytes(oversized_riff(OVERSIZE))
            output = parent / "extracted"
            code, stderr = run_ingest(source, output)
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(stderr)["type"], "VideoIngestionError")
            self.assertFalse(output.exists(), "The final output directory must not exist")
            self.assertEqual(
                sorted(path.name for path in parent.iterdir()),
                ["oversized.avi"],
                "No partial manifest or output may remain",
            )


class S11DAtomicPublicationTest(unittest.TestCase):
    """Injected publication failures must never leave half-published state."""

    def test_write_failure_never_publishes_partial_output(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            source = parent / "input.avi"
            shutil.copyfile(FIXTURE / "scene.avi", source)
            official = parent / "official"
            official.mkdir()
            (official / "frame-manifest.json").write_bytes(b"previous formal output")
            (official / "source.avi").write_bytes(source.read_bytes())
            official_before = {path.name for path in official.iterdir()}
            output = parent / "fresh"
            real_write = Path.write_bytes

            for victim in ("source.avi", "frame-manifest.json"):
                with self.subTest(victim=victim):
                    shutil.rmtree(output, ignore_errors=True)

                    def fake_write(target: Path, data, *, victim=victim):
                        if target.is_relative_to(parent) and target.name == victim:
                            real_write(target, data[:8])
                            raise OSError(f"injected write interruption at {target.name}")
                        return real_write(target, data)

                    with patch.object(Path, "write_bytes", fake_write):
                        code, _ = run_ingest(source, output)
                    self.assertEqual(code, 2)
                    # 原有正式输出不受影响。
                    self.assertEqual({path.name for path in official.iterdir()}, official_before)
                    self.assertEqual(
                        (official / "frame-manifest.json").read_bytes(),
                        b"previous formal output",
                    )
                    # 最终目录不存在半成品。
                    self.assertFalse(
                        output.exists(),
                        "A failed publication left a half-written output directory",
                    )
                    # 临时目录正确清理：父目录只保留输入与原有正式输出。
                    self.assertEqual(
                        sorted(path.name for path in parent.iterdir()), ["input.avi", "official"]
                    )


if __name__ == "__main__":
    unittest.main()
