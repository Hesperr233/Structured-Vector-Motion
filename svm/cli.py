from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import sys
import sysconfig
from collections.abc import Sequence
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, TextIO

from ._directory_publication import publish_directory
from .artifacts import ArtifactKind, ArtifactStore
from .document import validate_document
from .evaluator import DocumentError, Evaluator, Quality, canonical_bytes
from .proposals import AdapterRequest, ProposalAcceptor
from .renderers import SVGRenderer, SVGRenderOptions
from .revisions import RevisionStore, SetOperationParameterChange, Transaction
from .scene import build_evaluated_scene

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


def _schema_path() -> Path:
    source_path = REPOSITORY_ROOT / "schema" / "svm-document-v0.1.schema.json"
    installed_path = (
        Path(sysconfig.get_path("data"))
        / "share"
        / "structured-vector-motion"
        / "schema"
        / "svm-document-v0.1.schema.json"
    )
    for candidate in (source_path, installed_path):
        if candidate.is_file():
            return candidate
    raise CliError("Cannot locate svm-document-v0.1.schema.json")


class CliError(ValueError):
    pass


def _write_json(value: Any, stream: TextIO) -> None:
    json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True)
    stream.write("\n")


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise CliError(f"Cannot read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise CliError(
            f"Invalid JSON in {path} at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc


def _validate_schema(document: Any) -> None:
    try:
        import jsonschema
    except ImportError as exc:
        raise CliError("JSON Schema validation requires the 'jsonschema' package") from exc
    schema = _read_json(_schema_path())
    try:
        jsonschema.validate(document, schema)
    except jsonschema.ValidationError as exc:
        location = ".".join(str(part) for part in exc.absolute_path) or "<root>"
        raise CliError(f"Schema validation failed at {location}: {exc.message}") from exc


def load_and_validate(path: Path) -> dict[str, Any]:
    document = _read_json(path)
    _validate_schema(document)
    try:
        validate_document(document)
    except (DocumentError, KeyError, TypeError) as exc:
        raise CliError(f"Semantic validation failed: {exc}") from exc
    return document


def _quality(value: str) -> Quality:
    return Quality(value.upper())


def _geometry_backend(name: str | None) -> Any:
    if name is None:
        return None
    if name != "shapely":
        raise CliError(f"Unknown geometry backend {name!r}")
    try:
        from .backends.shapely_geometry import ShapelyGeometryBackend
    except ImportError as exc:
        raise CliError("Shapely geometry backend requires the 'geometry' extra") from exc
    return ShapelyGeometryBackend()


def _parse_assignment(expression: str) -> tuple[str, str, Any]:
    if "=" not in expression:
        raise CliError(
            f"Invalid assignment {expression!r}; expected op:<id>.<parameter>=<json-value>"
        )
    target, raw_value = expression.split("=", 1)
    if "." not in target:
        raise CliError(f"Invalid assignment target {target!r}; expected op:<id>.<parameter>")
    operation_id, parameter = target.rsplit(".", 1)
    if not operation_id.startswith("op:") or not parameter:
        raise CliError(f"Invalid assignment target {target!r}")
    try:
        value = json.loads(raw_value)
    except json.JSONDecodeError as exc:
        raise CliError(f"Assignment value must be JSON: {raw_value!r}") from exc
    return operation_id, parameter, value


def _runtime_report(evaluator: Evaluator, include_values: bool) -> dict[str, Any]:
    operations: dict[str, Any] = {}
    for operation_id in evaluator._topological_order():
        node = evaluator.runtime[operation_id]
        outputs: dict[str, Any] = {}
        for name, value in (node.outputs or {}).items():
            output = {"value_id": value.value_id}
            if include_values:
                output["payload"] = value.payload
            outputs[name] = output
        operations[operation_id] = {
            "state": node.state.value,
            "evaluated_quality": node.evaluated_quality.value if node.evaluated_quality else None,
            "backend_identity": node.backend_identity,
            "evaluation_key": node.evaluation_key,
            "outputs": outputs,
            "error": node.error,
        }
    return {"operations": operations}


def command_validate(args: argparse.Namespace) -> dict[str, Any]:
    document = load_and_validate(args.document)
    return {
        "valid": True,
        "document_id": document["document_id"],
        "schema_version": document["schema_version"],
        "semantics_version": document["semantics_version"],
    }


def command_inspect(args: argparse.Namespace) -> dict[str, Any]:
    document = load_and_validate(args.document)
    evaluator = Evaluator(document)
    operations = []
    for operation_id in evaluator._topological_order():
        operation = evaluator.operations[operation_id]
        definition = evaluator.registry.definition(operation["type"])
        operations.append(
            {
                "id": operation_id,
                "type": operation["type"],
                "dependencies": sorted(evaluator.dependencies[operation_id]),
                "inputs": {
                    name: value_type.value for name, value_type in definition.inputs.items()
                },
                "outputs": {
                    name: value_type.value
                    for name, value_type in definition.output_signature(operation).items()
                },
                "quality_sensitive": definition.quality_sensitive,
                "capability": definition.capability,
                "algorithm_identity": definition.algorithm_identity,
            }
        )
    return {
        "document_id": document["document_id"],
        "references": copy.deepcopy(document["references"]),
        "entities": copy.deepcopy(document["entities"]),
        "groups": copy.deepcopy(document.get("groups", [])),
        "operations": operations,
        "output_bindings": copy.deepcopy(document["construction"]["output_bindings"]),
        "render_stack": copy.deepcopy(document["presentation"]["render_stack"]),
        "styles": copy.deepcopy(document["presentation"].get("styles", [])),
        "structural_relations": copy.deepcopy(document.get("structural_relations", [])),
    }


def command_evaluate(args: argparse.Namespace) -> dict[str, Any]:
    document = load_and_validate(args.document)
    evaluator = Evaluator(document, geometry_backend=_geometry_backend(args.geometry_backend))
    evaluator.evaluate_all(args.quality)
    report = _runtime_report(evaluator, args.include_values)
    report.update(
        {
            "document_id": document["document_id"],
            "quality": args.quality.value,
        }
    )
    return report


def command_mutate(args: argparse.Namespace) -> dict[str, Any]:
    document = load_and_validate(args.document)
    assignments = [_parse_assignment(expression) for expression in args.set_values]
    changes = tuple(
        SetOperationParameterChange(operation_id, parameter, value)
        for operation_id, parameter, value in assignments
    )
    transaction_digest = hashlib.sha256(canonical_bytes(assignments)).hexdigest()[:16]
    transaction = Transaction(
        transaction_id=f"transaction:cli-mutate:{transaction_digest}",
        changes=changes,
        message="CLI parameter mutation",
    )
    store = RevisionStore.create(document)
    base_revision_id = store.head
    if base_revision_id is None:
        raise CliError("Revision Store did not create an initial head")
    revision = store.commit(base_revision_id, transaction)
    mutated = store.get_document(revision.revision_id)
    if args.output:
        args.output.write_text(
            json.dumps(mutated, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return {
            "written": str(args.output),
            "base_revision_id": base_revision_id,
            "revision_id": revision.revision_id,
            "transaction_id": transaction.transaction_id,
        }
    return mutated


def command_reevaluate(args: argparse.Namespace) -> dict[str, Any]:
    document = load_and_validate(args.document)
    assignments = [_parse_assignment(expression) for expression in args.set_values]
    if not assignments and not args.invalidate:
        raise CliError("reevaluate requires at least one --set or --invalidate")

    # Validate the entire prospective mutation before touching the live runtime.
    candidate = Evaluator(copy.deepcopy(document))
    for operation_id, parameter, value in assignments:
        candidate.set_parameter(operation_id, parameter, value)

    evaluator = Evaluator(document, geometry_backend=_geometry_backend(args.geometry_backend))
    evaluator.evaluate_all(args.from_quality)
    before = {
        operation_id: {name: value.value_id for name, value in (node.outputs or {}).items()}
        for operation_id, node in evaluator.runtime.items()
    }
    invalidated: set[str] = set()
    for operation_id, parameter, value in assignments:
        invalidated.update(evaluator.set_parameter(operation_id, parameter, value))
    for operation_id in args.invalidate:
        invalidated.update(evaluator.invalidate(operation_id))

    evaluator.evaluate_all(args.quality)
    after = {
        operation_id: {name: value.value_id for name, value in (node.outputs or {}).items()}
        for operation_id, node in evaluator.runtime.items()
    }
    changed = sorted(
        operation_id
        for operation_id in evaluator.operations
        if before[operation_id] != after[operation_id]
    )
    report = _runtime_report(evaluator, args.include_values)
    report.update(
        {
            "document_id": document["document_id"],
            "from_quality": args.from_quality.value,
            "quality": args.quality.value,
            "invalidated": sorted(invalidated),
            "changed_values": changed,
        }
    )
    return report


def command_render_svg(args: argparse.Namespace) -> dict[str, Any]:
    document = load_and_validate(args.document)
    evaluator = Evaluator(document, geometry_backend=_geometry_backend(args.geometry_backend))
    scene = build_evaluated_scene(document, evaluator, Quality.FINAL)
    options = SVGRenderOptions(
        width=args.width,
        height=args.height,
        view_box=tuple(args.view_box),
        fill=args.fill,
        stroke=args.stroke,
        stroke_width=args.stroke_width,
    )
    svg = SVGRenderer(options).render(scene)
    svg_bytes = svg.encode("utf-8")
    args.output.write_bytes(svg_bytes)
    return {
        "written": str(args.output),
        "document_id": document["document_id"],
        "quality": Quality.FINAL.value,
        "entities": len(scene.entities),
        "bytes": len(svg_bytes),
    }


def command_import_svg(args: argparse.Namespace) -> dict[str, Any]:
    try:
        from .adapters import SVGImportAdapter
    except ImportError as exc:
        raise CliError("SVG import requires the 'svg' optional dependency") from exc
    document = load_and_validate(args.document)
    try:
        source_bytes = args.svg.read_bytes()
    except OSError as exc:
        raise CliError(f"Cannot read {args.svg}: {exc}") from exc
    artifact_store = ArtifactStore()
    artifact = artifact_store.import_bytes(
        source_bytes,
        media_type="image/svg+xml",
        kind=ArtifactKind.REFERENCE,
        provenance={"source_name": args.svg.name},
    )
    store = RevisionStore.create(document)
    base_revision_id = store.head
    if base_revision_id is None:
        raise CliError("Revision Store did not create an initial head")
    request = AdapterRequest.from_store(
        store,
        base_revision_id,
        ("document",),
        artifact_ids=(artifact.artifact_id,),
        options={"namespace": args.namespace} if args.namespace else {},
    )
    proposal = SVGImportAdapter().propose(request, artifact_store)
    revision = ProposalAcceptor().accept(store, proposal, artifact_store)
    imported = store.get_document(revision.revision_id)
    output_bytes = (
        json.dumps(imported, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
    args.output.write_bytes(output_bytes)
    return {
        "written": str(args.output),
        "artifact_id": artifact.artifact_id,
        "proposal_id": proposal.proposal_id,
        "revision_id": revision.revision_id,
        "imported_entities": len(imported["entities"]) - len(document["entities"]),
        "bytes": len(output_bytes),
    }


def command_trace_bitmap(args: argparse.Namespace) -> dict[str, Any]:
    from .adapters import BitmapTraceAdapter

    document = load_and_validate(args.document)
    try:
        source_bytes = args.bitmap.read_bytes()
    except OSError as exc:
        raise CliError(f"Cannot read {args.bitmap}: {exc}") from exc
    artifact_store = ArtifactStore()
    artifact = artifact_store.import_bytes(
        source_bytes,
        media_type="image/png",
        kind=ArtifactKind.REFERENCE,
        provenance={"source_name": args.bitmap.name},
    )
    store = RevisionStore.create(document)
    base_revision_id = store.head
    if base_revision_id is None:
        raise CliError("Revision Store did not create an initial head")
    options = {
        "threshold": args.threshold,
        "invert": args.invert,
        "turd_size": args.turd_size,
        "turn_policy": args.turn_policy,
        "alpha_max": args.alpha_max,
        "optimize_curve": not args.no_optimize_curve,
        "optimization_tolerance": args.optimization_tolerance,
        "path_tolerance": args.path_tolerance,
        "fill_rule": args.fill_rule,
    }
    if args.namespace:
        options["namespace"] = args.namespace
    request = AdapterRequest.from_store(
        store,
        base_revision_id,
        ("document",),
        artifact_ids=(artifact.artifact_id,),
        options=options,
    )
    proposal = BitmapTraceAdapter().propose(request, artifact_store)
    revision = ProposalAcceptor().accept(store, proposal, artifact_store)
    traced = store.get_document(revision.revision_id)
    output_bytes = (json.dumps(traced, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode(
        "utf-8"
    )
    args.output.write_bytes(output_bytes)
    return {
        "written": str(args.output),
        "artifact_id": artifact.artifact_id,
        "proposal_id": proposal.proposal_id,
        "revision_id": revision.revision_id,
        "traced_paths": proposal.report.metrics["traced_paths"],
        "structured_entities": proposal.report.metrics["structured_entities"],
        "bytes": len(output_bytes),
    }


def command_retrace_bitmap(args: argparse.Namespace) -> dict[str, Any]:
    from .adapters import BitmapReconcileAdapter

    document = load_and_validate(args.document)
    try:
        source_bytes = args.bitmap.read_bytes()
    except OSError as exc:
        raise CliError(f"Cannot read {args.bitmap}: {exc}") from exc
    artifact_store = ArtifactStore()
    artifact = artifact_store.import_bytes(
        source_bytes,
        media_type="image/png",
        kind=ArtifactKind.REFERENCE,
        provenance={"source_name": args.bitmap.name},
    )
    store = RevisionStore.create(document)
    base_revision_id = store.head
    if base_revision_id is None:
        raise CliError("Revision Store did not create an initial head")
    options = {
        "namespace": args.namespace,
        "threshold": args.threshold,
        "invert": args.invert,
        "turd_size": args.turd_size,
        "turn_policy": args.turn_policy,
        "alpha_max": args.alpha_max,
        "optimize_curve": not args.no_optimize_curve,
        "optimization_tolerance": args.optimization_tolerance,
        "path_tolerance": args.path_tolerance,
        "fill_rule": args.fill_rule,
    }
    if args.match_score_threshold is not None:
        options["match_score_threshold"] = args.match_score_threshold
    if args.match_iou_threshold is not None:
        options["match_iou_threshold"] = args.match_iou_threshold
    request = AdapterRequest.from_store(
        store,
        base_revision_id,
        tuple(args.entity),
        artifact_ids=(artifact.artifact_id,),
        options=options,
    )
    proposal = BitmapReconcileAdapter().propose(request, artifact_store)
    if proposal.preview is None:
        raise CliError("Reconciliation Adapter did not produce a preview")
    result: dict[str, Any] = {
        "accepted": False,
        "artifact_id": artifact.artifact_id,
        "proposal_id": proposal.proposal_id,
        "base_revision_id": proposal.base_revision_id,
        "metrics": proposal.report.metrics,
        "preview": {
            "entity_diffs": [
                {
                    "status": item.status,
                    "entity_id": item.entity_id,
                    "proposed_entity_id": item.proposed_entity_id,
                    "match_score": (
                        {
                            "iou": item.match_score.iou,
                            "centroid": item.match_score.centroid,
                            "area": item.match_score.area,
                            "contour": item.match_score.contour,
                            "composite": item.match_score.composite,
                        }
                        if item.match_score is not None
                        else None
                    ),
                    "before_bounds": item.before_bounds,
                    "after_bounds": item.after_bounds,
                }
                for item in proposal.preview.entity_diffs
            ],
            "proposed_render_stack": proposal.preview.proposed_render_stack,
        },
    }
    if args.accept:
        if args.output is None:
            raise CliError("retrace-bitmap --accept requires --output")
        revision = ProposalAcceptor().accept(store, proposal, artifact_store)
        reconciled = store.get_document(revision.revision_id)
        args.output.write_text(
            json.dumps(reconciled, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        result.update(
            {
                "accepted": True,
                "revision_id": revision.revision_id,
                "written": str(args.output),
            }
        )
    return result


def command_analyze_bitmap(args: argparse.Namespace) -> dict[str, Any]:
    from .adapters import OpenCVAnalysisAdapter

    document = load_and_validate(args.document)
    try:
        source_bytes = args.bitmap.read_bytes()
    except OSError as exc:
        raise CliError(f"Cannot read {args.bitmap}: {exc}") from exc
    artifacts = ArtifactStore()
    source = artifacts.import_bytes(
        source_bytes,
        media_type="image/png",
        kind=ArtifactKind.REFERENCE,
        provenance={"source_name": args.bitmap.name},
    )
    store = RevisionStore.create(document)
    base_revision_id = store.head
    if base_revision_id is None:
        raise CliError("Revision Store did not create an initial head")
    request = AdapterRequest.from_store(
        store,
        base_revision_id,
        ("document",),
        artifact_ids=(source.artifact_id,),
        options={
            "threshold": args.threshold,
            "foreground": args.foreground,
            "connectivity": 8,
        },
    )
    proposal = OpenCVAnalysisAdapter().propose(request, artifacts)
    if proposal.preview is None:
        raise CliError("OpenCV Analysis Adapter did not produce a preview")
    result: dict[str, Any] = {
        "accepted": False,
        "proposal_id": proposal.proposal_id,
        "base_revision_id": proposal.base_revision_id,
        "source_artifact_id": source.artifact_id,
        "derived_artifacts": [
            {
                "artifact_id": artifact.artifact_id,
                "content_hash": artifact.content_hash,
                "media_type": artifact.media_type,
            }
            for artifact in proposal.preview_artifacts
        ],
        "metrics": proposal.report.metrics,
        "structural_candidates": [
            {
                "candidate_id": candidate.candidate_id,
                "bounds": candidate.bounds,
                "pixel_area": candidate.pixel_area,
                "centroid": candidate.centroid,
                "component_digest": candidate.component_digest,
            }
            for candidate in proposal.preview.structural_candidates
        ],
    }
    if args.derived_dir is not None:
        args.derived_dir.mkdir(parents=True, exist_ok=True)
        filenames = ("binary-mask.png", "component-analysis.json")
        written = []
        for preview, filename in zip(proposal.preview_artifacts, filenames, strict=True):
            target = args.derived_dir / filename
            target.write_bytes(artifacts.get(preview.artifact_id).content)
            written.append(str(target))
        result["written_derived_artifacts"] = written
    if args.accept:
        if args.output is None:
            raise CliError("analyze-bitmap --accept requires --output")
        revision = ProposalAcceptor().accept(store, proposal, artifacts)
        accepted = store.get_document(revision.revision_id)
        args.output.write_text(
            json.dumps(accepted, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        result.update(
            {
                "accepted": True,
                "revision_id": revision.revision_id,
                "written": str(args.output),
            }
        )
    return result


def command_promote_components(args: argparse.Namespace) -> dict[str, Any]:
    from .adapters import ComponentPromotionAdapter

    document = load_and_validate(args.document)
    try:
        analysis_bytes = args.analysis.read_bytes()
    except OSError as exc:
        raise CliError(f"Cannot read {args.analysis}: {exc}") from exc
    content_hash = f"sha256:{hashlib.sha256(analysis_bytes).hexdigest()}"
    artifact_id = f"artifact:{content_hash[7:]}"
    references = [
        reference for reference in document["references"] if reference["id"] == artifact_id
    ]
    if len(references) != 1:
        raise CliError(
            "component-analysis bytes must match an Artifact already accepted by the Document"
        )
    reference = references[0]
    metadata = reference["import_metadata"]
    artifacts = ArtifactStore()
    analysis = artifacts.import_bytes(
        analysis_bytes,
        media_type=reference["media_type"],
        kind=ArtifactKind(metadata["artifact_kind"]),
        provenance=metadata.get("provenance", {}),
        locator=None if reference["uri"] == artifact_id else reference["uri"],
    )
    store = RevisionStore.create(document)
    base_revision_id = store.head
    if base_revision_id is None:
        raise CliError("Revision Store did not create an initial head")
    options: dict[str, Any] = {"candidate_ids": args.candidate}
    if args.namespace:
        options["namespace"] = args.namespace
    proposal = ComponentPromotionAdapter().propose(
        AdapterRequest.from_store(
            store,
            base_revision_id,
            ("document",),
            artifact_ids=(analysis.artifact_id,),
            options=options,
        ),
        artifacts,
    )
    if proposal.preview is None:
        raise CliError("Component Promotion Adapter did not produce a preview")
    result: dict[str, Any] = {
        "accepted": False,
        "proposal_id": proposal.proposal_id,
        "base_revision_id": proposal.base_revision_id,
        "analysis_artifact_id": analysis.artifact_id,
        "metrics": proposal.report.metrics,
        "entity_diffs": [
            {
                "status": diff.status,
                "proposed_entity_id": diff.proposed_entity_id,
                "after_bounds": diff.after_bounds,
            }
            for diff in proposal.preview.entity_diffs
        ],
        "structural_relations": [
            {
                "relation_id": relation.relation_id,
                "type": relation.relation_type,
                "status": relation.status,
                "source": relation.source,
                "target": relation.target,
                "evidence_artifact_id": relation.evidence_artifact_id,
            }
            for relation in proposal.preview.structural_relations
        ],
    }
    if args.accept:
        if args.output is None:
            raise CliError("promote-components --accept requires --output")
        revision = ProposalAcceptor().accept(store, proposal, artifacts)
        promoted = store.get_document(revision.revision_id)
        args.output.write_text(
            json.dumps(promoted, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        result.update(
            {
                "accepted": True,
                "revision_id": revision.revision_id,
                "written": str(args.output),
            }
        )
    return result


def command_ingest_video(args: argparse.Namespace) -> dict[str, Any]:
    from .video_ingestion import MAX_VIDEO_BYTES, VideoIngestionError, VideoSampling, ingest_video

    output = Path(args.output_directory)
    if os.path.lexists(output):
        raise CliError("Video output directory must not already exist")
    fps = None
    if args.source_fps is not None:
        parts = args.source_fps.split("/")
        if len(parts) != 2:
            raise CliError("source-fps must be NUMERATOR/DENOMINATOR")
        fps = (int(parts[0]), int(parts[1]))
    with Path(args.video).open("rb") as stream:
        content = stream.read(MAX_VIDEO_BYTES + 1)
    if len(content) > MAX_VIDEO_BYTES:
        raise VideoIngestionError("Video input exceeds the 32 MiB limit")
    artifacts = ArtifactStore()
    source = artifacts.import_bytes(content, media_type="video/x-msvideo")
    result = ingest_video(
        artifacts,
        source.document_reference(),
        VideoSampling(tuple(args.frame_index), args.ticks_per_second, fps),
    )
    files = {"source.avi": source, "frame-manifest.json": result.manifest}
    files.update(
        {f"{frame.content_hash.removeprefix('sha256:')}.png": frame for frame in result.frames}
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".svm-video-", dir=output.parent) as temporary:
        staging = Path(temporary) / "bundle"
        staging.mkdir()
        for name, artifact in files.items():
            (staging / name).write_bytes(artifact.content)
        for name, artifact in files.items():
            with (staging / name).open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if f"sha256:{digest}" != artifact.content_hash:
                raise CliError(f"Staged video file does not match its Artifact: {name}")
        try:
            publish_directory(staging, output)
        except FileExistsError as exc:
            raise CliError("Video output directory must not already exist") from exc
    return {
        "manifest": result.manifest.document_reference(),
        "output_directory": str(output),
        "occurrences": list(result.occurrences),
        "frame_count": len(result.frames),
    }


def command_demo_phase1(args: argparse.Namespace) -> dict[str, Any]:
    from .phase1_demo import load_config, run_demo

    root = Path(__file__).resolve().parents[1]
    config = load_config(root, args.config)
    return run_demo(root, config, Path(args.output_directory), replace=args.replace)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="svm", description="SVM v0.1 reference CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    video = subparsers.add_parser(
        "ingest-video", help="extract explicit controlled AVI/FFV1 frames"
    )
    video.add_argument("video")
    video.add_argument("--frame-index", type=int, action="append", required=True)
    video.add_argument("--ticks-per-second", type=int, required=True)
    video.add_argument(
        "--source-fps", help="optional exact AVI FPS assertion: numerator/denominator"
    )
    video.add_argument("--output-directory", required=True)
    video.set_defaults(handler=command_ingest_video)

    demo = subparsers.add_parser(
        "demo-phase1",
        help="run the Controlled Video -> Editable SVM v0 demonstration",
    )
    demo.add_argument("--config", help="optional demo configuration locator")
    demo.add_argument("--output-directory", required=True)
    demo.add_argument(
        "--replace",
        action="store_true",
        help="explicitly replace an existing demo output directory",
    )
    demo.set_defaults(handler=command_demo_phase1)

    validate = subparsers.add_parser("validate", help="validate schema and semantics")
    validate.add_argument("document", type=Path)
    validate.set_defaults(handler=command_validate)

    inspect = subparsers.add_parser("inspect", help="inspect entities and Operation signatures")
    inspect.add_argument("document", type=Path)
    inspect.set_defaults(handler=command_inspect)

    evaluate = subparsers.add_parser("evaluate", help="evaluate all Operations")
    evaluate.add_argument("document", type=Path)
    evaluate.add_argument("--quality", type=_quality, default=Quality.PREVIEW)
    evaluate.add_argument("--include-values", action="store_true")
    evaluate.add_argument("--geometry-backend", choices=("shapely",))
    evaluate.set_defaults(handler=command_evaluate)

    mutate = subparsers.add_parser("mutate", help="atomically change Operation parameters")
    mutate.add_argument("document", type=Path)
    mutate.add_argument("--set", dest="set_values", action="append", required=True)
    mutate.add_argument("--output", type=Path)
    mutate.set_defaults(handler=command_mutate)

    reevaluate = subparsers.add_parser(
        "reevaluate", help="evaluate, invalidate or mutate, then reevaluate"
    )
    reevaluate.add_argument("document", type=Path)
    reevaluate.add_argument("--set", dest="set_values", action="append", default=[])
    reevaluate.add_argument("--invalidate", action="append", default=[])
    reevaluate.add_argument("--from-quality", type=_quality, default=Quality.PREVIEW)
    reevaluate.add_argument("--quality", type=_quality, default=Quality.PREVIEW)
    reevaluate.add_argument("--include-values", action="store_true")
    reevaluate.add_argument("--geometry-backend", choices=("shapely",))
    reevaluate.set_defaults(handler=command_reevaluate)

    render_svg = subparsers.add_parser(
        "render-svg", help="evaluate at FINAL quality and render an SVG"
    )
    render_svg.add_argument("document", type=Path)
    render_svg.add_argument("--output", type=Path, required=True)
    render_svg.add_argument("--width", type=int, default=1024)
    render_svg.add_argument("--height", type=int, default=1024)
    render_svg.add_argument(
        "--view-box",
        type=float,
        nargs=4,
        metavar=("MIN_X", "MIN_Y", "WIDTH", "HEIGHT"),
        default=(-2.0, -2.0, 4.0, 4.0),
    )
    render_svg.add_argument("--fill", default="none")
    render_svg.add_argument("--stroke", default="#000000")
    render_svg.add_argument("--stroke-width", type=float, default=0.01)
    render_svg.add_argument("--geometry-backend", choices=("shapely",))
    render_svg.set_defaults(handler=command_render_svg)

    import_svg = subparsers.add_parser(
        "import-svg", help="import a deterministic flat SVG through the Adapter boundary"
    )
    import_svg.add_argument("document", type=Path, help="base SVM Document")
    import_svg.add_argument("svg", type=Path, help="source SVG Artifact")
    import_svg.add_argument("--output", type=Path, required=True)
    import_svg.add_argument("--namespace")
    import_svg.set_defaults(handler=command_import_svg)

    trace_bitmap = subparsers.add_parser(
        "trace-bitmap", help="trace a PNG through the deterministic Adapter boundary"
    )
    trace_bitmap.add_argument("document", type=Path, help="base SVM Document")
    trace_bitmap.add_argument("bitmap", type=Path, help="source PNG Artifact")
    trace_bitmap.add_argument("--output", type=Path, required=True)
    trace_bitmap.add_argument("--namespace")
    trace_bitmap.add_argument("--threshold", type=int, default=128)
    trace_bitmap.add_argument("--invert", action="store_true")
    trace_bitmap.add_argument("--turd-size", type=int, default=2)
    trace_bitmap.add_argument(
        "--turn-policy",
        choices=("black", "white", "left", "right", "minority", "majority"),
        default="minority",
    )
    trace_bitmap.add_argument("--alpha-max", type=float, default=1.0)
    trace_bitmap.add_argument("--no-optimize-curve", action="store_true")
    trace_bitmap.add_argument("--optimization-tolerance", type=float, default=0.2)
    trace_bitmap.add_argument("--path-tolerance", type=float, default=0.25)
    trace_bitmap.add_argument("--fill-rule", choices=("nonzero", "evenodd"), default="nonzero")
    trace_bitmap.set_defaults(handler=command_trace_bitmap)

    retrace_bitmap = subparsers.add_parser(
        "retrace-bitmap", help="preview and optionally accept trace Entity reconciliation"
    )
    retrace_bitmap.add_argument("document", type=Path, help="accepted SVM Document")
    retrace_bitmap.add_argument("bitmap", type=Path, help="replacement PNG Artifact")
    retrace_bitmap.add_argument("--entity", action="append", required=True)
    retrace_bitmap.add_argument("--namespace", default="reconciled")
    retrace_bitmap.add_argument(
        "--match-score-threshold",
        type=float,
        help="minimum composite match score (default: 0.65)",
    )
    retrace_bitmap.add_argument(
        "--match-iou-threshold",
        type=float,
        help="unsupported legacy option; use --match-score-threshold",
    )
    retrace_bitmap.add_argument("--accept", action="store_true")
    retrace_bitmap.add_argument("--output", type=Path)
    retrace_bitmap.add_argument("--threshold", type=int, default=128)
    retrace_bitmap.add_argument("--invert", action="store_true")
    retrace_bitmap.add_argument("--turd-size", type=int, default=2)
    retrace_bitmap.add_argument(
        "--turn-policy",
        choices=("black", "white", "left", "right", "minority", "majority"),
        default="minority",
    )
    retrace_bitmap.add_argument("--alpha-max", type=float, default=1.0)
    retrace_bitmap.add_argument("--no-optimize-curve", action="store_true")
    retrace_bitmap.add_argument("--optimization-tolerance", type=float, default=0.2)
    retrace_bitmap.add_argument("--path-tolerance", type=float, default=0.25)
    retrace_bitmap.add_argument("--fill-rule", choices=("nonzero", "evenodd"), default="nonzero")
    retrace_bitmap.set_defaults(handler=command_retrace_bitmap)

    analyze_bitmap = subparsers.add_parser(
        "analyze-bitmap", help="preview deterministic OpenCV connected-component analysis"
    )
    analyze_bitmap.add_argument("document", type=Path, help="base SVM Document")
    analyze_bitmap.add_argument("bitmap", type=Path, help="source PNG Artifact")
    analyze_bitmap.add_argument("--threshold", type=int, default=128)
    analyze_bitmap.add_argument("--foreground", choices=("dark", "light"), default="dark")
    analyze_bitmap.add_argument("--derived-dir", type=Path)
    analyze_bitmap.add_argument("--accept", action="store_true")
    analyze_bitmap.add_argument("--output", type=Path)
    analyze_bitmap.set_defaults(handler=command_analyze_bitmap)

    promote_components = subparsers.add_parser(
        "promote-components",
        help="preview and optionally promote accepted component-analysis candidates",
    )
    promote_components.add_argument("document", type=Path, help="base SVM Document")
    promote_components.add_argument(
        "analysis", type=Path, help="accepted component-analysis Artifact bytes"
    )
    promote_components.add_argument("--candidate", action="append", required=True)
    promote_components.add_argument("--namespace")
    promote_components.add_argument("--accept", action="store_true")
    promote_components.add_argument("--output", type=Path)
    promote_components.set_defaults(handler=command_promote_components)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        result = args.handler(args)
        _write_json(result, sys.stdout)
        return 0
    except (CliError, DocumentError, KeyError, OSError, ValueError) as exc:
        _write_json({"error": str(exc), "type": type(exc).__name__}, sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
