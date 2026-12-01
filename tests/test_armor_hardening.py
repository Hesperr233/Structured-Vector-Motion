"""Armor validation hardening regression: snapshot binding and atomic publication.

Covers the local armor proxy validator (`research/studio-motion-reconstruction/
armor_validation.py`) against a public, deterministic synthetic clip. Nothing
here validates real armor footage: the clip is synthesized in-process, the
annotation labels are generated from the same deterministic geometry, and the
only recorded truth is the synthetic translation.

Coverage added on top of the existing ``test_armor_validation`` module:

1. Snapshot consistency: the validator binds its report and authored artifacts
   to the bytes of the initial bounded read; replacing the original path's
   content during the run is detected and never published.
2. Success path: full decode, feature tracking, UNKNOWN rejection, manual
   landmark error accounting, output bundle, report digests, and complete
   re-read after success.
3. Atomic publication: an injected comparison/report write failure must not
   leave a residual formal success directory.
"""

import ctypes
import hashlib
import importlib
import json
import os
import shutil
import tempfile
import unittest
from functools import cache
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

armor = importlib.import_module("research.studio-motion-reconstruction.armor_validation")
bounded_read = importlib.import_module("research.studio-motion-reconstruction.run").bounded_read

REPO_ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT, FPS = armor.WIDTH, armor.HEIGHT, armor.FPS
N_FRAMES = 25
STEP_PX = 1
PLATE_X, PLATE_Y, PLATE_W, PLATE_H = 940, 460, 296, 176
BLOCK = 8
EDIT_TICK, EDIT_DELTA = 16, 24
MANUAL_TICKS = (0, 8, 16, 24)
MANUAL_LOCAL_POINTS = ((20, 20), (148, 88), (276, 152))
KEYFRAMES = (0, 8, 16, 24)
BG, HIGH, LOW = 40, 215, 55

SCRATCH: Path | None = None


def setUpModule():
    global SCRATCH
    SCRATCH = ascii_scratch("svm-pr3-armor-")


def tearDownModule():
    if SCRATCH is not None:
        shutil.rmtree(SCRATCH, ignore_errors=True)
    shutil.rmtree(REPO_ROOT.parent / ".svm-pr3-hardening-scratch", ignore_errors=True)


def ascii_scratch(prefix: str) -> Path:
    """Create a scratch directory whose path OpenCV's file I/O can address."""
    path = Path(tempfile.mkdtemp(prefix=prefix))
    if path.as_posix().isascii():
        return path
    if os.name == "nt":
        buffer = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.kernel32.GetShortPathNameW(str(path), buffer, 1024):
            short = Path(buffer.value)
            if short.as_posix().isascii():
                return short
    fallback_root = REPO_ROOT.parent / ".svm-pr3-hardening-scratch"
    fallback_root.mkdir(exist_ok=True)
    fallback = Path(tempfile.mkdtemp(prefix=prefix, dir=fallback_root))
    shutil.rmtree(path, ignore_errors=True)
    return fallback


def plate_frame(index: int, plate: bool, step: int) -> np.ndarray:
    frame = np.full((HEIGHT, WIDTH, 3), BG, np.uint8)
    if not plate:
        return frame
    rng = np.random.default_rng(20261130)
    pattern = rng.integers(0, 2, size=(PLATE_H // BLOCK, PLATE_W // BLOCK), dtype=np.uint8)
    tile = np.where(pattern == 1, HIGH, LOW).astype(np.uint8)
    patch = np.repeat(np.repeat(tile, BLOCK, axis=0), BLOCK, axis=1)[:, :, None]
    frame[
        PLATE_Y : PLATE_Y + PLATE_H, PLATE_X + step * index : PLATE_X + step * index + PLATE_W
    ] = np.repeat(patch, 3, axis=2)
    return frame


def write_clip(path: Path, frames: int, plate_until: int, step: int) -> None:
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (WIDTH, HEIGHT))
    if not writer.isOpened():
        raise AssertionError("The deterministic mp4v writer is unavailable in this environment")
    try:
        for index in range(frames):
            writer.write(plate_frame(index, index < plate_until, step))
    finally:
        writer.release()


def build_labels(video: Path, frames: int, step: int, manual_error: int = 0) -> dict:
    polygon = [
        [PLATE_X, PLATE_Y],
        [PLATE_X + PLATE_W, PLATE_Y],
        [PLATE_X + PLATE_W, PLATE_Y + PLATE_H],
        [PLATE_X, PLATE_Y + PLATE_H],
    ]
    manual = {}
    for tick in MANUAL_TICKS:
        if tick >= frames:
            continue
        manual[str(tick)] = [[x + step * tick + manual_error, y] for x, y in MANUAL_LOCAL_POINTS]
    return {
        "source_sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
        "source_frame_range": [0, frames - 1],
        "anchor_polygon": polygon,
        "motion_keyframes": [tick for tick in KEYFRAMES if tick < frames],
        "manual_landmarks": manual,
        "edit": {"tick": EDIT_TICK if EDIT_TICK < frames else frames - 1, "delta_x": EDIT_DELTA},
    }


@cache
def fixtures(kind: str) -> tuple[Path, Path]:
    """Build (or reuse) the deterministic synthetic clip and matching labels."""
    assert SCRATCH is not None
    if kind == "success":
        video = SCRATCH / "synthetic-armor.mp4"
        write_clip(video, N_FRAMES, N_FRAMES, STEP_PX)
        labels = build_labels(video, N_FRAMES, STEP_PX)
    elif kind == "unknown":
        video = SCRATCH / "synthetic-vanishing.mp4"
        write_clip(video, 8, 3, 6)
        labels = build_labels(video, 8, 6)
    else:
        raise AssertionError(kind)
    labels_path = SCRATCH / f"labels-{kind}.json"
    labels_path.write_text(json.dumps(labels), encoding="utf-8")
    return video, labels_path


def validate_with_labels(video: Path, output: Path, labels_path: Path) -> dict:
    with patch.object(armor, "LABELS", labels_path):
        return armor.validate(video, output)


class ArmorSnapshotConsistencyTest(unittest.TestCase):
    def test_source_replacement_after_snapshot_is_detected_and_never_published(self):
        video, labels_path = fixtures("success")
        work_video = SCRATCH / "replaced-input.mp4"
        shutil.copyfile(video, work_video)
        output = SCRATCH / "replaced-output"
        real_author = armor.author

        def replace_source_during_run(source, labels, observations, mask):
            result = real_author(source, labels, observations, mask)
            # 原始路径后续内容发生变化（measurement 完成后、最终核验前）。
            work_video.write_bytes(b"tampered after measurement")
            return result

        with (
            patch.object(armor, "LABELS", labels_path),
            patch.object(armor, "author", replace_source_during_run),
            self.assertRaisesRegex(ValueError, "Source bytes changed during measurement"),
        ):
            armor.validate(work_video, output)
        self.assertFalse(output.exists(), "A mutated source must not publish any output")

    def test_report_and_artifacts_bind_to_the_processed_bytes(self):
        video, labels_path = fixtures("success")
        output = SCRATCH / "binding-output"
        report = validate_with_labels(video, output, labels_path)
        source_sha = hashlib.sha256(video.read_bytes()).hexdigest()
        self.assertEqual(report["source_sha256"], source_sha)
        self.assertEqual(
            report["labels_sha256"], hashlib.sha256(labels_path.read_bytes()).hexdigest()
        )
        # Authored reference artifact identity equals the processed snapshot bytes.
        self.assertEqual(report["editing"]["source_artifact_id"], "artifact:" + source_sha)

    def test_bounded_read_never_reads_beyond_the_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "big.bin"
            path.write_bytes(b"\x00" * 65536)
            budget = 4096
            observed = []

            class CountingReader:
                def __init__(self, stream):
                    self._stream = stream

                def read(self, size):
                    data = self._stream.read(size)
                    observed.append(len(data))
                    return data

                def __enter__(self):
                    self._stream.__enter__()
                    return self

                def __exit__(self, *args):
                    return self._stream.__exit__(*args)

            real_open = Path.open

            def counting_open(self, *args, **kwargs):
                return CountingReader(real_open(self, *args, **kwargs))

            with patch.object(Path, "open", counting_open):
                with self.assertRaisesRegex(ValueError, "exceeds the .*-byte budget"):
                    bounded_read(path, budget)
            self.assertLessEqual(sum(observed), budget + 1)
            self.assertGreater(sum(observed), 0)
            self.assertLess(sum(observed), path.stat().st_size)
            self.assertEqual(len(bounded_read(path, 65536)), 65536)


class ArmorSuccessPathTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.video, cls.labels_path = fixtures("success")

    def test_full_success_bundle_report_and_complete_reread(self):
        output = SCRATCH / "success-output"
        report = validate_with_labels(self.video, output, self.labels_path)
        # 完整解码 + 特征跟踪：连续、无 UNKNOWN，且指标满足公开阈值。
        self.assertEqual(report["unknown_ticks"], [])
        self.assertEqual(report["sampled_frames"], N_FRAMES)
        self.assertLessEqual(report["manual_landmark_max_px"], 2.0)
        self.assertLessEqual(report["holdout_p90_max_px"], 2.0)
        self.assertGreaterEqual(report["editing"]["proxy_iou_against_anchor_polygon"], 0.97)
        self.assertLessEqual(report["editing"]["authored_sample_error_max_px"], 2.0)
        self.assertTrue(report["editing"]["undo_and_json_reload_match_svg"])
        self.assertEqual(report["editing"]["edited_ticks_inclusive"], [9, 23])
        # 输出 Bundle 完整且可完整读取。
        for name in ("before.svm.json", "after.svm.json"):
            document = json.loads((output / name).read_bytes())
            self.assertEqual(document["schema_version"], "0.1")
            self.assertEqual(len(document["animation"]["content"]), report["editing"]["tracks"])
        for name in ("before.svg", "after.svg"):
            svg = (output / name).read_text(encoding="utf-8")
            self.assertIn("<svg", svg)
        comparison = cv2.imread(str(output / "comparison.png"))
        self.assertEqual(comparison.shape, (282, 1110, 3))
        self.assertEqual(json.loads((output / "report.json").read_bytes()), report)
        # 成功后完整读取：源字节与报告摘要仍然一致。
        self.assertEqual(
            hashlib.sha256(self.video.read_bytes()).hexdigest(), report["source_sha256"]
        )

    def test_discontinuous_track_is_rejected_as_unknown(self):
        video, labels_path = fixtures("unknown")
        output = SCRATCH / "unknown-output"
        with (
            patch.object(armor, "LABELS", labels_path),
            self.assertRaisesRegex(ValueError, "Armor track is discontinuous at ticks"),
        ):
            armor.validate(video, output)
        self.assertFalse(output.exists())

    def test_manual_landmark_error_beyond_two_px_is_rejected(self):
        shifted_path = SCRATCH / "labels-shifted.json"
        labels = json.loads(self.labels_path.read_text(encoding="utf-8"))
        # Shift only the tick-8 marks: manual error is measured against the
        # tick-0 base, so a uniform shift of every tick would cancel out.
        for point in labels["manual_landmarks"]["8"]:
            point[0] += 10
        shifted_path.write_text(json.dumps(labels), encoding="utf-8")
        output = SCRATCH / "manual-output"
        with (
            patch.object(armor, "LABELS", shifted_path),
            self.assertRaisesRegex(ValueError, "Manual landmark disagreement exceeds 2 px"),
        ):
            armor.validate(self.video, output)
        self.assertFalse(output.exists())

    def test_measure_reports_unknown_without_trackable_features(self):
        anchor = np.full((HEIGHT, WIDTH), 128, np.uint8)
        image = np.full((HEIGHT, WIDTH), 128, np.uint8)
        points = np.array([[[640.0, 360.0]]], dtype=np.float32)
        self.assertEqual(armor.measure(anchor, image, points)["status"], "UNKNOWN")


class ArmorAtomicPublicationTest(unittest.TestCase):
    """No residual formal SUCCESS directory after a failed publication."""

    @classmethod
    def setUpClass(cls):
        cls.video, cls.labels_path = fixtures("success")

    def test_comparison_write_failure_leaves_no_success_output(self):
        output = SCRATCH / "comparison-failure-output"
        with (
            patch.object(armor, "LABELS", self.labels_path),
            patch.object(armor.cv2, "imencode", return_value=(False, None)),
            self.assertRaisesRegex(ValueError, "Could not write the comparison image"),
        ):
            armor.validate(self.video, output)
        self.assertFalse((output / "report.json").exists())
        # 契约：不得残留正式 SUCCESS 目录（顺序发布基线会残留半成品目录）。
        self.assertFalse(output.exists(), "A failed publication left a residual output directory")

    def test_report_write_failure_leaves_no_success_output(self):
        output = SCRATCH / "report-failure-output"
        real_write = Path.write_bytes

        def failing_write(target: Path, data):
            if target.name == "report.json":
                raise OSError("injected report write failure")
            return real_write(target, data)

        with (
            patch.object(armor, "LABELS", self.labels_path),
            patch.object(Path, "write_bytes", failing_write),
            self.assertRaisesRegex(OSError, "injected report write failure"),
        ):
            armor.validate(self.video, output)
        self.assertFalse((output / "report.json").exists())
        self.assertFalse(output.exists(), "A failed publication left a residual output directory")


if __name__ == "__main__":
    unittest.main()
