from __future__ import annotations

import argparse
import base64
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}

INSTALL_HINT = """Missing optional auto-label dependency.
Install optional dependencies first:

  python -m pip install -r requirements-autolabel.txt

If you need CUDA acceleration, install the PyTorch wheel that matches your CUDA version before running the command above.
"""


@dataclass(frozen=True)
class LabelSpec:
    name: str
    prompt: str


@dataclass(frozen=True)
class Detection:
    label: str
    score: float
    box: list[float]


@dataclass(frozen=True)
class AutoLabelSettings:
    image_dir: Path
    output_dir: Path | None
    labels: list[LabelSpec]
    recursive: bool
    dino_model: str
    sam_checkpoint: Path
    sam_model_type: str
    device: str
    box_threshold: float
    text_threshold: float
    min_mask_area: float
    max_images: int
    overwrite: bool
    write_empty: bool
    include_image_data: bool
    dry_run: bool


def load_config(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def split_label_values(values: list[str] | None) -> list[str] | None:
    if not values:
        return None
    labels: list[str] = []
    for value in values:
        labels.extend(part.strip() for part in value.split(",") if part.strip())
    return labels


def parse_label_specs(raw: Any) -> list[LabelSpec]:
    if raw is None:
        return []
    if isinstance(raw, str):
        raw = [part.strip() for part in raw.split(",") if part.strip()]

    specs: list[LabelSpec] = []
    for item in raw:
        if isinstance(item, str):
            name = item.strip()
            if name:
                specs.append(LabelSpec(name=name, prompt=name))
            continue
        if isinstance(item, dict):
            name = str(item.get("name", "")).strip()
            prompt = str(item.get("prompt", name)).strip()
            if name and prompt:
                specs.append(LabelSpec(name=name, prompt=prompt))
            continue
        raise ValueError(f"Unsupported label item: {item!r}")
    return specs


def path_from_setting(value: Any, default: Path | None = None) -> Path | None:
    if value in (None, ""):
        return default
    return Path(str(value))


def choose_bool(cli_value: bool | None, config: dict[str, Any], key: str, default: bool) -> bool:
    if cli_value is not None:
        return cli_value
    return bool(config.get(key, default))


def build_settings(parser: argparse.ArgumentParser, args: argparse.Namespace, config: dict[str, Any]) -> AutoLabelSettings:
    image_dir = path_from_setting(args.image_dir or config.get("image_dir"))
    if image_dir is None:
        parser.error("Missing required path: --image-dir or config field 'image_dir'")
    sam_checkpoint = path_from_setting(args.sam_checkpoint or config.get("sam_checkpoint"))
    if sam_checkpoint is None:
        parser.error("Missing required path: --sam-checkpoint or config field 'sam_checkpoint'")

    labels = parse_label_specs(split_label_values(args.labels) or config.get("labels"))
    if not labels:
        parser.error("At least one label is required. Use --labels or config field 'labels'.")

    return AutoLabelSettings(
        image_dir=image_dir,
        output_dir=path_from_setting(args.output_dir or config.get("output_dir")),
        labels=labels,
        recursive=choose_bool(args.recursive, config, "recursive", True),
        dino_model=args.dino_model or str(config.get("dino_model", "IDEA-Research/grounding-dino-tiny")),
        sam_checkpoint=sam_checkpoint,
        sam_model_type=args.sam_model_type or str(config.get("sam_model_type", "vit_b")),
        device=args.device or str(config.get("device", "auto")),
        box_threshold=args.box_threshold if args.box_threshold is not None else float(config.get("box_threshold", 0.35)),
        text_threshold=(
            args.text_threshold if args.text_threshold is not None else float(config.get("text_threshold", 0.25))
        ),
        min_mask_area=args.min_mask_area if args.min_mask_area is not None else float(config.get("min_mask_area", 64)),
        max_images=args.max_images if args.max_images is not None else int(config.get("max_images", 0)),
        overwrite=choose_bool(args.overwrite, config, "overwrite", False),
        write_empty=choose_bool(args.write_empty, config, "write_empty", False),
        include_image_data=choose_bool(args.include_image_data, config, "include_image_data", False),
        dry_run=bool(args.dry_run),
    )


def iter_images(image_dir: Path, recursive: bool) -> list[Path]:
    paths = image_dir.rglob("*") if recursive else image_dir.iterdir()
    return sorted(path for path in paths if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES)


def label_prompt(labels: list[LabelSpec]) -> str:
    return ". ".join(spec.prompt.rstrip(".") for spec in labels) + "."


def map_detection_label(raw_label: Any, labels: list[LabelSpec]) -> str:
    text = str(raw_label).strip().strip(".")
    lowered = text.lower()
    for spec in labels:
        if spec.prompt.lower() in lowered or spec.name.lower() in lowered:
            return spec.name
    if len(labels) == 1:
        return labels[0].name
    return text or "object"


def tensor_to_list(value: Any) -> list[Any]:
    if hasattr(value, "detach"):
        return value.detach().cpu().tolist()
    if hasattr(value, "tolist"):
        return value.tolist()
    return list(value)


def load_optional_dependencies():
    try:
        import cv2  # type: ignore[import-not-found]
        import torch  # type: ignore[import-not-found]
        from segment_anything import SamPredictor, sam_model_registry  # type: ignore[import-not-found]
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(INSTALL_HINT) from exc
    return cv2, torch, SamPredictor, sam_model_registry, AutoModelForZeroShotObjectDetection, AutoProcessor


def resolve_device(torch: Any, requested: str) -> str:
    if requested == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"
    return requested


def post_process_grounding(processor: Any, outputs: Any, inputs: Any, image: Image.Image, box_threshold: float, text_threshold: float):
    target_sizes = [(image.height, image.width)]
    try:
        return processor.post_process_grounded_object_detection(
            outputs,
            input_ids=inputs.get("input_ids"),
            threshold=box_threshold,
            text_threshold=text_threshold,
            target_sizes=target_sizes,
        )[0]
    except TypeError:
        return processor.post_process_grounded_object_detection(
            outputs,
            inputs.get("input_ids"),
            box_threshold=box_threshold,
            text_threshold=text_threshold,
            target_sizes=target_sizes,
        )[0]


def detect_objects(
    image: Image.Image,
    labels: list[LabelSpec],
    processor: Any,
    model: Any,
    torch: Any,
    device: str,
    box_threshold: float,
    text_threshold: float,
) -> list[Detection]:
    inputs = processor(images=image, text=label_prompt(labels), return_tensors="pt").to(device)
    with torch.no_grad():
        outputs = model(**inputs)
    result = post_process_grounding(processor, outputs, inputs, image, box_threshold, text_threshold)

    boxes = tensor_to_list(result.get("boxes", []))
    scores = tensor_to_list(result.get("scores", []))
    raw_labels = result.get("text_labels") or result.get("labels") or ["object"] * len(boxes)
    raw_labels = tensor_to_list(raw_labels) if not isinstance(raw_labels, list) else raw_labels

    detections: list[Detection] = []
    for index, box in enumerate(boxes):
        detections.append(
            Detection(
                label=map_detection_label(raw_labels[index] if index < len(raw_labels) else "object", labels),
                score=float(scores[index]) if index < len(scores) else 0.0,
                box=[float(value) for value in box],
            )
        )
    return detections


def segment_boxes(image_array: np.ndarray, detections: list[Detection], predictor: Any, torch: Any, device: str) -> list[np.ndarray]:
    if not detections:
        return []
    predictor.set_image(image_array)
    boxes = torch.tensor([det.box for det in detections], dtype=torch.float, device=device)
    transformed_boxes = predictor.transform.apply_boxes_torch(boxes, image_array.shape[:2])
    masks, _, _ = predictor.predict_torch(
        point_coords=None,
        point_labels=None,
        boxes=transformed_boxes,
        multimask_output=False,
    )
    return [masks[index, 0].detach().cpu().numpy().astype(bool) for index in range(masks.shape[0])]


def mask_to_polygons(mask: np.ndarray, cv2: Any, min_area: float) -> list[list[list[float]]]:
    binary = (mask.astype("uint8") * 255)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    polygons: list[list[list[float]]] = []
    for contour in contours:
        area = float(cv2.contourArea(contour))
        if area < min_area:
            continue
        perimeter = float(cv2.arcLength(contour, True))
        epsilon = max(1.0, perimeter * 0.002)
        approx = cv2.approxPolyDP(contour, epsilon, True).reshape(-1, 2)
        if len(approx) < 3:
            continue
        polygons.append([[float(x), float(y)] for x, y in approx])
    return polygons


def json_path_for(image_path: Path, settings: AutoLabelSettings) -> Path:
    if settings.output_dir is None:
        return image_path.with_suffix(".json")
    try:
        relative = image_path.relative_to(settings.image_dir)
    except ValueError:
        relative = Path(image_path.name)
    return (settings.output_dir / relative).with_suffix(".json")


def image_path_for_labelme(image_path: Path, json_path: Path) -> str:
    return os.path.relpath(image_path, start=json_path.parent).replace(os.sep, "/")


def image_data_for_labelme(image_path: Path, include_image_data: bool) -> str | None:
    if not include_image_data:
        return None
    return base64.b64encode(image_path.read_bytes()).decode("utf-8")


def build_labelme_json(
    image_path: Path,
    json_path: Path,
    width: int,
    height: int,
    shapes: list[dict[str, Any]],
    include_image_data: bool,
) -> dict[str, Any]:
    return {
        "version": "5.5.0",
        "flags": {},
        "shapes": shapes,
        "imagePath": image_path_for_labelme(image_path, json_path),
        "imageData": image_data_for_labelme(image_path, include_image_data),
        "imageHeight": height,
        "imageWidth": width,
    }


def create_shapes(detections: list[Detection], masks: list[np.ndarray], cv2: Any, min_mask_area: float) -> list[dict[str, Any]]:
    shapes: list[dict[str, Any]] = []
    for detection, mask in zip(detections, masks):
        for polygon in mask_to_polygons(mask, cv2, min_mask_area):
            shapes.append(
                {
                    "label": detection.label,
                    "points": polygon,
                    "group_id": None,
                    "description": f"score={detection.score:.4f}",
                    "shape_type": "polygon",
                    "flags": {},
                    "mask": None,
                }
            )
    return shapes


def load_models(settings: AutoLabelSettings, deps: tuple[Any, ...]):
    _, torch, SamPredictor, sam_model_registry, AutoModelForZeroShotObjectDetection, AutoProcessor = deps
    device = resolve_device(torch, settings.device)
    processor = AutoProcessor.from_pretrained(settings.dino_model)
    dino_model = AutoModelForZeroShotObjectDetection.from_pretrained(settings.dino_model).to(device)
    dino_model.eval()

    sam = sam_model_registry[settings.sam_model_type](checkpoint=str(settings.sam_checkpoint))
    sam.to(device=device)
    predictor = SamPredictor(sam)
    return device, processor, dino_model, predictor


def run_auto_label(settings: AutoLabelSettings) -> dict[str, int]:
    if not settings.image_dir.exists():
        raise FileNotFoundError(f"Image directory does not exist: {settings.image_dir}")
    if not settings.sam_checkpoint.exists() and not settings.dry_run:
        raise FileNotFoundError(f"SAM checkpoint does not exist: {settings.sam_checkpoint}")
    if settings.output_dir is not None:
        settings.output_dir.mkdir(parents=True, exist_ok=True)

    images = iter_images(settings.image_dir, settings.recursive)
    if settings.max_images > 0:
        images = images[: settings.max_images]
    print(f"Images selected: {len(images)}")
    print("Labels: " + ", ".join(f"{spec.name} ({spec.prompt})" for spec in settings.labels))
    if settings.dry_run:
        return {"processed": 0, "skipped": 0, "written": 0, "empty": 0}

    deps = load_optional_dependencies()
    cv2, torch = deps[0], deps[1]
    device, processor, dino_model, predictor = load_models(settings, deps)
    print(f"Device: {device}")

    processed = 0
    skipped = 0
    written = 0
    empty = 0
    for index, image_path in enumerate(images, 1):
        json_path = json_path_for(image_path, settings)
        if json_path.exists() and not settings.overwrite:
            skipped += 1
            print(f"[{index}/{len(images)}] skip existing: {json_path}")
            continue

        image = Image.open(image_path).convert("RGB")
        detections = detect_objects(
            image=image,
            labels=settings.labels,
            processor=processor,
            model=dino_model,
            torch=torch,
            device=device,
            box_threshold=settings.box_threshold,
            text_threshold=settings.text_threshold,
        )
        image_array = np.asarray(image)
        masks = segment_boxes(image_array, detections, predictor, torch, device)
        shapes = create_shapes(detections, masks, cv2, settings.min_mask_area)

        if not shapes and not settings.write_empty:
            empty += 1
            print(f"[{index}/{len(images)}] no shapes: {image_path}")
            continue

        json_path.parent.mkdir(parents=True, exist_ok=True)
        payload = build_labelme_json(
            image_path=image_path,
            json_path=json_path,
            width=image.width,
            height=image.height,
            shapes=shapes,
            include_image_data=settings.include_image_data,
        )
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        processed += 1
        written += 1
        print(f"[{index}/{len(images)}] wrote {len(shapes)} shape(s): {json_path}")

    summary = {"processed": processed, "skipped": skipped, "written": written, "empty": empty}
    print("Summary: " + json.dumps(summary, ensure_ascii=False))
    return summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Auto-label cropped imagery and write LabelMe JSON files.")
    parser.add_argument("--config", type=Path, help="Optional JSON config path.")
    parser.add_argument("--image-dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--labels", nargs="+", help="Labels or comma-separated labels, e.g. building road water.")
    parser.add_argument("--dino-model")
    parser.add_argument("--sam-checkpoint", type=Path)
    parser.add_argument("--sam-model-type", choices=["vit_h", "vit_l", "vit_b"])
    parser.add_argument("--device", help="auto, cpu, cuda, cuda:0, etc.")
    parser.add_argument("--box-threshold", type=float)
    parser.add_argument("--text-threshold", type=float)
    parser.add_argument("--min-mask-area", type=float)
    parser.add_argument("--max-images", type=int)
    parser.add_argument("--recursive", dest="recursive", action="store_true", default=None)
    parser.add_argument("--no-recursive", dest="recursive", action="store_false")
    parser.add_argument("--overwrite", dest="overwrite", action="store_true", default=None)
    parser.add_argument("--write-empty", dest="write_empty", action="store_true", default=None)
    parser.add_argument("--include-image-data", dest="include_image_data", action="store_true", default=None)
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    config = load_config(args.config)
    settings = build_settings(parser, args, config)
    try:
        run_auto_label(settings)
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
