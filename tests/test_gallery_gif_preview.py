import re

from PIL import Image

from conftest import build_client


def _build_media_client(monkeypatch, tmp_path):
    """Gallery root containing a GIF, a real video, and a still image."""
    client, data_dir = build_client(monkeypatch, tmp_path, auth_type="none")
    Image.new("RGB", (8, 8), color="green").save(data_dir / "loop.gif", format="GIF")
    (data_dir / "clip.mp4").write_bytes(b"\x00" * 64)
    Image.new("RGB", (8, 8), color="blue").save(data_dir / "photo.png")
    return client


def _card_tag(html, suffix):
    """Return the media tag ('img'/'video'/None) the gallery used for a file."""
    img = re.search(rf'<img\b[^>]*\bsrc="/thumb/[^"]*{re.escape(suffix)}"', html)
    video = re.search(rf'<video\b[^>]*\bsrc="/thumb/[^"]*{re.escape(suffix)}"', html)
    if video:
        return "video"
    if img:
        return "img"
    return None


def test_gif_card_renders_as_image(monkeypatch, tmp_path):
    """Regression (issue #759): the main gallery must render GIF cards as
    <img>, not <video>, since <video> cannot decode image/gif from /thumb."""
    client = _build_media_client(monkeypatch, tmp_path)

    html = client.get("/").get_data(as_text=True)

    assert _card_tag(html, ".gif") == "img"


def test_gif_card_not_rendered_as_video(monkeypatch, tmp_path):
    client = _build_media_client(monkeypatch, tmp_path)

    html = client.get("/").get_data(as_text=True)

    assert not re.search(r'<video\b[^>]*\bsrc="/thumb/[^"]*\.gif"', html)


def test_real_video_card_still_renders_as_video(monkeypatch, tmp_path):
    """Non-GIF previews keep using <video>; the GIF fix must not regress them."""
    client = _build_media_client(monkeypatch, tmp_path)

    html = client.get("/").get_data(as_text=True)

    assert _card_tag(html, ".mp4") == "video"


def test_still_image_card_renders_as_image(monkeypatch, tmp_path):
    client = _build_media_client(monkeypatch, tmp_path)

    html = client.get("/").get_data(as_text=True)

    assert _card_tag(html, ".png") == "img"
