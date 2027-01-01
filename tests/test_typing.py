"""PEP 561 type information: the stub and py.typed marker ship with the package."""

from __future__ import annotations

import importlib.resources
import re

import eikopixel


def test_package_ships_pep561_type_information():
    package = importlib.resources.files("eikopixel")
    assert (package / "py.typed").is_file()
    stub = (package / "__init__.pyi").read_text(encoding="utf-8")
    assert "__version__: str" in stub
    for name in eikopixel.__all__:
        if name == "__version__":
            continue
        if name[0].isupper():
            assert re.search(rf"^class {name}\b", stub, re.M), f"{name} missing from the stub"
        else:
            assert re.search(rf"^def {name}\b", stub, re.M), f"{name} missing from the stub"


def test_stub_documents_every_exported_class_member():
    package = importlib.resources.files("eikopixel")
    stub = (package / "__init__.pyi").read_text(encoding="utf-8")
    for member in [
        "from_rgba8",
        "from_rgb8",
        "from_indexed8",
        "from_gray8",
        "from_gray_alpha8",
        "from_rgba16",
        "from_rgb16",
        "from_gray16",
        "from_gray_alpha16",
        "from_cmyk8",
        "with_color_space",
        "with_icc_profile",
        "pixels_as",
        "rgba8_pixels",
        "rgb8_pixels",
        "indexed8_pixels",
        "gray8_pixels",
        "gray_alpha8_pixels",
        "rgba16_pixels",
        "rgb16_pixels",
        "gray16_pixels",
        "gray_alpha16_pixels",
        "cmyk8_pixels",
        "rgba8_at",
        "rgba16_at",
        "push_frame",
        "frame_count",
        "with_loop_count",
        "with_frame",
        "with_poster",
        "with_offset",
        "with_delay",
        "with_dispose",
        "with_blend",
        "as_seconds",
        "is_zero",
    ]:
        assert member in stub, f"{member} missing from the stub"
