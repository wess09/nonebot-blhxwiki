from __future__ import annotations

from pathlib import Path

from PIL import Image

from scripts.render_label_previews import find_image, read_box, render_preview


def test_read_box_parses_voc_xml(tmp_path: Path):
    label = tmp_path / "ship.xml"
    label.write_text(
        """
<annotation>
  <object>
    <bndbox>
      <xmin>1</xmin>
      <ymin>2</ymin>
      <xmax>3</xmax>
      <ymax>4</ymax>
    </bndbox>
  </object>
</annotation>
""".strip(),
        encoding="utf-8",
    )

    assert read_box(label) == (1, 2, 3, 4)


def test_find_image_matches_supported_suffix(tmp_path: Path):
    image = tmp_path / "拉菲.png"
    image.write_bytes(b"image")

    assert find_image(tmp_path, "拉菲") == image


def test_render_preview_writes_overlay_image(tmp_path: Path):
    image_path = tmp_path / "拉菲.png"
    label_path = tmp_path / "拉菲.xml"
    output_path = tmp_path / "preview.png"
    Image.new("RGBA", (20, 20), (0, 0, 0, 0)).save(image_path)
    label_path.write_text(
        """
<annotation>
  <object>
    <bndbox>
      <xmin>5</xmin>
      <ymin>5</ymin>
      <xmax>12</xmax>
      <ymax>12</ymax>
    </bndbox>
  </object>
</annotation>
""".strip(),
        encoding="utf-8",
    )

    render_preview(image_path, label_path, output_path)

    assert output_path.exists()
    with Image.open(output_path).convert("RGBA") as output:
        assert output.getpixel((5, 5))[3] > 0
