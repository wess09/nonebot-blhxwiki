from __future__ import annotations

import argparse
import json
import shutil
import sys
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
LEGACY_RENDER_HEIGHT = 633
MODELSCOPE_REPO_API = (
    "https://modelscope.cn/api/v1/models/deepghs/anime_person_detection/repo"
)
DEFAULT_ANIME_MODEL_NAME = "person_detect_v1.3_s"
DEFAULT_ANIME_MODEL_DIR = (
    Path("cache") / "models" / "anime_person_detection" / DEFAULT_ANIME_MODEL_NAME
)


@dataclass(frozen=True)
class Box:
    xmin: int
    ymin: int
    xmax: int
    ymax: int
    source: str
    confidence: float = 0.0

    @property
    def area(self) -> int:
        return max(0, self.xmax - self.xmin) * max(0, self.ymax - self.ymin)


def alpha_box(image_path: Path, *, threshold: int = 8) -> Box | None:
    with Image.open(image_path).convert("RGBA") as image:
        alpha = image.getchannel("A")
        mask = alpha.point(lambda value: 255 if value > threshold else 0)
        bbox = mask.getbbox()
    if bbox is None:
        return None
    xmin, ymin, xmax, ymax = bbox
    return Box(xmin, ymin, xmax - 1, ymax - 1, "alpha", 0.0)


def clip_box(box: Box, *, width: int, height: int) -> Box:
    xmin = min(max(0, box.xmin), max(0, width - 1))
    ymin = min(max(0, box.ymin), max(0, height - 1))
    xmax = min(max(0, box.xmax), max(0, width - 1))
    ymax = min(max(0, box.ymax), max(0, height - 1))
    if xmax <= xmin:
        xmax = min(width - 1, xmin + 1)
    if ymax <= ymin:
        ymax = min(height - 1, ymin + 1)
    return Box(xmin, ymin, xmax, ymax, box.source, box.confidence)


def iou(left: tuple[float, float, float, float], right: tuple[float, float, float, float]) -> float:
    lx0, ly0, lx1, ly1 = left
    rx0, ry0, rx1, ry1 = right
    ix0 = max(lx0, rx0)
    iy0 = max(ly0, ry0)
    ix1 = min(lx1, rx1)
    iy1 = min(ly1, ry1)
    iw = max(0.0, ix1 - ix0)
    ih = max(0.0, iy1 - iy0)
    intersection = iw * ih
    if intersection <= 0:
        return 0.0
    left_area = max(0.0, lx1 - lx0) * max(0.0, ly1 - ly0)
    right_area = max(0.0, rx1 - rx0) * max(0.0, ry1 - ry0)
    union = left_area + right_area - intersection
    return intersection / union if union > 0 else 0.0


def nms(
    boxes: list[tuple[float, float, float, float]],
    scores: list[float],
    *,
    threshold: float,
) -> list[int]:
    order = sorted(range(len(boxes)), key=lambda index: scores[index], reverse=True)
    kept: list[int] = []
    while order:
        current = order.pop(0)
        kept.append(current)
        order = [
            index
            for index in order
            if iou(boxes[current], boxes[index]) <= threshold
        ]
    return kept


def detection_score(box: Box, *, image_size: tuple[int, int]) -> float:
    image_width, image_height = image_size
    image_area = max(image_width * image_height, 1)
    box_width = max(box.xmax - box.xmin, 1)
    box_height = max(box.ymax - box.ymin, 1)
    width_ratio = box_width / max(image_width, 1)
    height_ratio = box_height / max(image_height, 1)
    area_ratio = box.area / image_area
    scaled_width = image_width * LEGACY_RENDER_HEIGHT / box_height
    scaled_height = image_height * LEGACY_RENDER_HEIGHT / box_height

    score = box.confidence

    if height_ratio < 0.25:
        score -= (0.25 - height_ratio) * 0.6
    if width_ratio < 0.08:
        score -= (0.08 - width_ratio) * 0.8
    if area_ratio < 0.025:
        score -= (0.025 - area_ratio) * 2.0
    if scaled_width > 1900:
        score -= min((scaled_width - 1900) / 3500, 0.18)
    if scaled_height > 2200:
        score -= min((scaled_height - 2200) / 3500, 0.18)

    return score


def select_best_detection(
    detections: list[Box],
    *,
    image_size: tuple[int, int],
) -> Box | None:
    if not detections:
        return None
    return max(
        detections,
        key=lambda box: (
            detection_score(box, image_size=image_size),
            box.confidence,
            box.area,
        ),
    )


class AnimePersonDetector:
    def __init__(
        self,
        *,
        model_dir: Path,
        model_name: str,
        provider: str,
        model_size: int,
        confidence: float | None,
        iou_threshold: float,
        download_model: bool,
    ) -> None:
        if download_model:
            download_anime_model(model_dir=model_dir, model_name=model_name)
        model_path = model_dir / "model.onnx"
        if not model_path.exists():
            raise FileNotFoundError(
                f"Anime person ONNX model not found: {model_path}. "
                "Run with --download-model first, or place the model there manually."
            )

        import onnxruntime as ort

        provider_name = resolve_onnx_provider(provider, ort.get_available_providers())
        providers = [provider_name]
        if provider_name != "CPUExecutionProvider":
            providers.append("CPUExecutionProvider")
        self._session = ort.InferenceSession(str(model_path), providers=providers)
        self._model_size = model_size
        self._confidence = (
            confidence
            if confidence is not None
            else read_default_confidence(model_dir / "threshold.json")
        )
        self._iou_threshold = iou_threshold

    def detect(self, image_path: Path) -> Box | None:
        import numpy as np

        with Image.open(image_path).convert("RGB") as image:
            original_width, original_height = image.size
            resized = image.resize((self._model_size, self._model_size))
            data = np.asarray(resized).transpose(2, 0, 1)[None].astype(np.float32) / 255.0

        output = self._session.run(["output0"], {"images": data})[0][0]
        rows = output.transpose(1, 0) if output.shape[0] < output.shape[1] else output
        if rows.shape[1] < 5:
            raise RuntimeError(f"Unexpected anime person output shape: {output.shape!r}")

        scores = rows[:, 4:].max(axis=1)
        candidates = rows[scores >= self._confidence]
        candidate_scores = scores[scores >= self._confidence]
        if len(candidates) == 0:
            return None

        boxes: list[tuple[float, float, float, float]] = []
        for cx, cy, width, height, *_ in candidates:
            x0 = cx - width / 2
            y0 = cy - height / 2
            x1 = cx + width / 2
            y1 = cy + height / 2
            boxes.append((x0, y0, x1, y1))

        kept = nms(boxes, candidate_scores.tolist(), threshold=self._iou_threshold)
        detections: list[Box] = []
        for index in kept:
            x0, y0, x1, y1 = boxes[index]
            box = Box(
                round(x0 / self._model_size * original_width),
                round(y0 / self._model_size * original_height),
                round(x1 / self._model_size * original_width),
                round(y1 / self._model_size * original_height),
                "anime-person",
                float(candidate_scores[index]),
            )
            detections.append(
                clip_box(box, width=original_width, height=original_height)
            )

        return select_best_detection(
            detections,
            image_size=(original_width, original_height),
        )


def resolve_onnx_provider(provider: str, available: list[str]) -> str:
    aliases = {
        "dml": "DmlExecutionProvider",
        "directml": "DmlExecutionProvider",
        "dx": "DmlExecutionProvider",
        "cpu": "CPUExecutionProvider",
    }
    provider_name = aliases.get(provider.lower(), provider)
    if provider_name not in available:
        raise RuntimeError(
            f"ONNX provider {provider_name!r} is not available. "
            f"Available providers: {available!r}. "
            "For DirectML, install with: uv pip install --python "
            "cache\\yolo-venv\\Scripts\\python.exe onnxruntime-directml"
        )
    return provider_name


def read_default_confidence(threshold_path: Path) -> float:
    if threshold_path.exists():
        with threshold_path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        value = data.get("threshold")
        if isinstance(value, int | float):
            return float(value)
    return 0.324


def safe_print(text: str) -> None:
    try:
        print(text)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or "utf-8"
        print(text.encode(encoding, errors="backslashreplace").decode(encoding))


def download_anime_model(*, model_dir: Path, model_name: str) -> None:
    model_dir.mkdir(parents=True, exist_ok=True)
    files = ("model.onnx", "threshold.json", "labels.json", "model_artifacts.json")
    for filename in files:
        output_path = model_dir / filename
        if output_path.exists() and output_path.stat().st_size > 0:
            continue
        url = f"{MODELSCOPE_REPO_API}?Revision=master&FilePath={model_name}/{filename}"
        with urllib.request.urlopen(url) as response, output_path.open("wb") as output:
            shutil.copyfileobj(response, output)


def coco_yolo_person_box(
    model,
    image_path: Path,
    *,
    confidence: float,
    image_size: int,
) -> Box | None:
    results = model.predict(
        source=str(image_path),
        classes=[0],
        conf=confidence,
        imgsz=image_size,
        verbose=False,
    )
    boxes = []
    for result in results:
        for box in result.boxes:
            xyxy = box.xyxy[0].tolist()
            conf = float(box.conf[0])
            area = max(0.0, xyxy[2] - xyxy[0]) * max(0.0, xyxy[3] - xyxy[1])
            boxes.append((area, conf, xyxy))
    if not boxes:
        return None
    _, conf, xyxy = max(boxes, key=lambda item: (item[0], item[1]))
    return Box(
        int(round(xyxy[0])),
        int(round(xyxy[1])),
        int(round(xyxy[2])),
        int(round(xyxy[3])),
        "coco-yolo",
        conf,
    )


def write_voc_xml(image_path: Path, output_path: Path, box: Box) -> None:
    with Image.open(image_path) as image:
        width, height = image.size
        depth = len(image.getbands())

    annotation = ET.Element("annotation")
    ET.SubElement(annotation, "folder").text = image_path.parent.name
    ET.SubElement(annotation, "filename").text = image_path.name
    ET.SubElement(annotation, "path").text = str(image_path.resolve())
    source = ET.SubElement(annotation, "source")
    ET.SubElement(source, "database").text = box.source
    size = ET.SubElement(annotation, "size")
    ET.SubElement(size, "width").text = str(width)
    ET.SubElement(size, "height").text = str(height)
    ET.SubElement(size, "depth").text = str(depth)
    ET.SubElement(annotation, "segmented").text = "0"
    obj = ET.SubElement(annotation, "object")
    ET.SubElement(obj, "name").text = "person"
    ET.SubElement(obj, "pose").text = "Unspecified"
    ET.SubElement(obj, "truncated").text = "0"
    ET.SubElement(obj, "difficult").text = "0"
    bndbox = ET.SubElement(obj, "bndbox")
    ET.SubElement(bndbox, "xmin").text = str(box.xmin)
    ET.SubElement(bndbox, "ymin").text = str(box.ymin)
    ET.SubElement(bndbox, "xmax").text = str(box.xmax)
    ET.SubElement(bndbox, "ymax").text = str(box.ymax)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    indent_xml(annotation)
    ET.ElementTree(annotation).write(output_path, encoding="utf-8", xml_declaration=False)


def draw_preview(image_path: Path, output_path: Path, box: Box) -> None:
    colors = {
        "anime-person": (0, 220, 255, 255),
        "coco-yolo": (0, 255, 80, 255),
        "alpha": (255, 180, 0, 255),
    }
    with Image.open(image_path).convert("RGBA") as image:
        draw = ImageDraw.Draw(image)
        color = colors.get(box.source, (255, 255, 255, 255))
        for offset in range(4):
            draw.rectangle(
                (box.xmin - offset, box.ymin - offset, box.xmax + offset, box.ymax + offset),
                outline=color,
            )
        draw.text(
            (box.xmin + 8, max(0, box.ymin - 24)),
            f"{box.source} {box.confidence:.3f}",
            fill=color,
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        image.save(output_path)


def indent_xml(element: ET.Element, level: int = 0) -> None:
    spacing = "\n" + level * "\t"
    if len(element):
        if not element.text or not element.text.strip():
            element.text = spacing + "\t"
        for child in element:
            indent_xml(child, level + 1)
        if not child.tail or not child.tail.strip():
            child.tail = spacing
    if level and (not element.tail or not element.tail.strip()):
        element.tail = spacing


def iter_images(image_dir: Path, names: set[str] | None) -> list[Path]:
    images = [
        path
        for path in image_dir.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    ]
    if names:
        images = [path for path in images if path.stem in names or path.name in names]
    return sorted(images, key=lambda path: path.name.lower())


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate ship label XML files with anime person detection."
    )
    parser.add_argument("--image-dir", type=Path, default=Path("blhx-wiki") / "image" / "ship")
    parser.add_argument("--label-dir", type=Path, default=Path("blhx-wiki") / "config" / "label")
    parser.add_argument("--preview-dir", type=Path, default=Path("docs") / "label-previews")
    parser.add_argument(
        "--detector",
        choices=("anime-person", "coco-yolo", "alpha"),
        default="anime-person",
    )
    parser.add_argument("--anime-model-name", default=DEFAULT_ANIME_MODEL_NAME)
    parser.add_argument("--anime-model-dir", type=Path, default=DEFAULT_ANIME_MODEL_DIR)
    parser.add_argument("--download-model", action="store_true")
    parser.add_argument(
        "--provider",
        default="dml",
        help="ONNX provider for anime-person: dml/directml/dx or cpu.",
    )
    parser.add_argument("--model-size", type=int, default=640)
    parser.add_argument("--confidence", type=float)
    parser.add_argument("--iou-threshold", type=float, default=0.5)
    parser.add_argument("--coco-model", default="yolov8x.pt")
    parser.add_argument("--model", dest="coco_model", help=argparse.SUPPRESS)
    parser.add_argument("--coco-image-size", type=int, default=1280)
    parser.add_argument("--names", nargs="*", help="Only process these ship names or filenames.")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--alpha-only", action="store_true")
    parser.add_argument("--no-alpha-fallback", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.alpha_only:
        args.detector = "alpha"
    names = set(args.names or []) or None
    images = iter_images(args.image_dir, names)
    if args.limit is not None:
        images = images[: args.limit]

    detector: AnimePersonDetector | None = None
    coco_model = None
    if args.detector == "anime-person":
        detector = AnimePersonDetector(
            model_dir=args.anime_model_dir,
            model_name=args.anime_model_name,
            provider=args.provider,
            model_size=args.model_size,
            confidence=args.confidence,
            iou_threshold=args.iou_threshold,
            download_model=args.download_model,
        )
    elif args.detector == "coco-yolo":
        from ultralytics import YOLO

        coco_model = YOLO(args.coco_model)

    written = skipped = failed = primary_count = alpha_count = 0
    for image_path in images:
        output_path = args.label_dir / f"{image_path.stem}.xml"
        if output_path.exists() and not args.overwrite and not args.dry_run:
            skipped += 1
            continue

        box = None
        if detector is not None:
            box = detector.detect(image_path)
        elif coco_model is not None:
            box = coco_yolo_person_box(
                coco_model,
                image_path,
                confidence=args.confidence if args.confidence is not None else 0.2,
                image_size=args.coco_image_size,
            )
        if box is None and not args.no_alpha_fallback:
            box = alpha_box(image_path)
        if box is None:
            failed += 1
            safe_print(f"failed: {image_path.name}")
            continue

        if not args.dry_run:
            write_voc_xml(image_path, output_path, box)
            written += 1
        if args.preview:
            draw_preview(image_path, args.preview_dir / f"{image_path.stem}.png", box)
        if box.source == "alpha":
            alpha_count += 1
        else:
            primary_count += 1
        safe_print(
            f"{image_path.name}: {box.source} "
            f"({box.xmin},{box.ymin},{box.xmax},{box.ymax}) conf={box.confidence:.3f}"
        )

    safe_print(
        f"written={written} skipped={skipped} failed={failed} "
        f"primary={primary_count} alpha={alpha_count}"
    )


if __name__ == "__main__":
    main()
