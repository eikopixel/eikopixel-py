"""Surface construction, fields, pixel accessors and builder methods."""

from __future__ import annotations

import pytest

import eikopixel


def test_from_rgba8_builds_a_tightly_packed_surface():
    pixels = bytes([1, 2, 3, 4, 5, 6, 7, 8])
    surface = eikopixel.Surface.from_rgba8(2, 1, pixels)

    assert isinstance(surface, eikopixel.Surface)
    assert surface.width == 2
    assert surface.height == 1
    assert surface.stride == 8
    assert surface.pixels == pixels
    assert surface.palette == []
    assert surface.icc_profile is None


def test_from_rgba8_sets_color_type_and_color_space():
    surface = eikopixel.Surface.from_rgba8(1, 1, bytes([7, 0, 0, 255]))

    assert surface.color_type == eikopixel.ColorType.Rgba8
    assert surface.color_type is eikopixel.ColorType.Rgba8
    assert surface.color_space == eikopixel.ColorSpace.Srgb
    assert surface.color_space is eikopixel.ColorSpace.Srgb


def test_constructors_accept_keyword_arguments():
    surface = eikopixel.Surface.from_rgba8(
        width=1, height=1, pixels=bytes([1, 2, 3, 4])
    )
    assert surface.width == 1
    assert surface.rgba8_pixels() == bytes([1, 2, 3, 4])


def test_pixels_accepts_bytes_bytearray_memoryview_and_int_sequences():
    expected = bytes([1, 2, 3, 4])
    inputs = [
        expected,
        bytearray(expected),
        memoryview(expected),
        [1, 2, 3, 4],
        (1, 2, 3, 4),
        range(1, 5),
    ]
    for pixels in inputs:
        surface = eikopixel.Surface.from_rgba8(1, 1, pixels)
        assert surface.pixels == expected
        assert surface.rgba8_pixels() == expected


def test_pixels_property_is_a_copy():
    surface = eikopixel.Surface.from_rgba8(1, 1, bytes([1, 2, 3, 4]))
    pixels = bytearray(surface.pixels)
    pixels[0] = 99

    assert surface.pixels == bytes([1, 2, 3, 4])
    assert surface.rgba8_pixels() == bytes([1, 2, 3, 4])


def test_from_rgb8():
    surface = eikopixel.Surface.from_rgb8(2, 1, bytes([1, 2, 3, 4, 5, 6]))

    assert surface.color_type == eikopixel.ColorType.Rgb8
    assert surface.color_space == eikopixel.ColorSpace.Srgb
    assert surface.stride == 6
    assert surface.rgb8_pixels() == bytes([1, 2, 3, 4, 5, 6])
    assert surface.pixels_as(eikopixel.ColorType.Rgb8) == bytes([1, 2, 3, 4, 5, 6])
    assert surface.pixels_as("rgb8") == bytes([1, 2, 3, 4, 5, 6])


def test_from_indexed8_keeps_the_palette_in_order():
    palette = [
        eikopixel.PaletteEntry(10, 20, 30, 255),
        eikopixel.PaletteEntry(40, 50, 60, 128),
    ]
    surface = eikopixel.Surface.from_indexed8(2, 1, bytes([0, 1]), palette)

    assert surface.color_type == eikopixel.ColorType.Indexed8
    assert surface.color_space == eikopixel.ColorSpace.Srgb
    assert surface.stride == 2
    assert surface.palette == palette
    assert surface.indexed8_pixels() == bytes([0, 1])
    assert surface.pixels_as(eikopixel.ColorType.Indexed8) == bytes([0, 1])


def test_from_indexed8_accepts_four_integer_palette_sequences():
    surface = eikopixel.Surface.from_indexed8(
        2, 1, bytes([0, 1]), [(1, 2, 3, 255), [4, 5, 6, 128]]
    )

    assert surface.palette == [
        eikopixel.PaletteEntry(1, 2, 3, 255),
        eikopixel.PaletteEntry(4, 5, 6, 128),
    ]


def test_from_indexed8_accepts_an_empty_palette():
    surface = eikopixel.Surface.from_indexed8(1, 1, bytes([0]), [])

    assert surface.palette == []


def test_from_gray8():
    surface = eikopixel.Surface.from_gray8(2, 1, bytes([7, 9]))

    assert surface.color_type == eikopixel.ColorType.Gray8
    assert surface.color_space == eikopixel.ColorSpace.Gray
    assert surface.stride == 2
    assert surface.gray8_pixels() == bytes([7, 9])


def test_from_gray_alpha8():
    surface = eikopixel.Surface.from_gray_alpha8(1, 1, bytes([7, 9]))

    assert surface.color_type == eikopixel.ColorType.GrayAlpha8
    assert surface.color_space == eikopixel.ColorSpace.Gray
    assert surface.stride == 2
    assert surface.gray_alpha8_pixels() == bytes([7, 9])


def test_from_rgba16_validates_and_reads_big_endian_pixels():
    pixels = bytes(
        [
            0x01,
            0x02,
            0x03,
            0x04,
            0x05,
            0x06,
            0x07,
            0x08,
            0x11,
            0x12,
            0x13,
            0x14,
            0x15,
            0x16,
            0x17,
            0x18,
        ]
    )
    surface = eikopixel.Surface.from_rgba16(2, 1, pixels)

    assert surface.color_type == eikopixel.ColorType.Rgba16
    assert surface.color_space == eikopixel.ColorSpace.Srgb
    assert surface.stride == 16
    assert surface.rgba16_pixels() == pixels
    assert surface.pixels_as(eikopixel.ColorType.Rgba16) == pixels
    assert surface.rgba16_at(0, 0) == (0x0102, 0x0304, 0x0506, 0x0708)
    assert surface.rgba16_at(1, 0) == (0x1112, 0x1314, 0x1516, 0x1718)


def test_from_rgb16():
    pixels = bytes([0, 1, 2, 3, 4, 5])
    surface = eikopixel.Surface.from_rgb16(1, 1, pixels)

    assert surface.color_type == eikopixel.ColorType.Rgb16
    assert surface.color_space == eikopixel.ColorSpace.Srgb
    assert surface.stride == 6
    assert surface.rgb16_pixels() == pixels


def test_from_gray16():
    pixels = bytes([0x12, 0x34, 0x56, 0x78])
    surface = eikopixel.Surface.from_gray16(2, 1, pixels)

    assert surface.color_type == eikopixel.ColorType.Gray16
    assert surface.color_space == eikopixel.ColorSpace.Gray
    assert surface.stride == 4
    assert surface.gray16_pixels() == pixels


def test_from_gray_alpha16():
    pixels = bytes([0, 1, 2, 3])
    surface = eikopixel.Surface.from_gray_alpha16(1, 1, pixels)

    assert surface.color_type == eikopixel.ColorType.GrayAlpha16
    assert surface.color_space == eikopixel.ColorSpace.Gray
    assert surface.stride == 4
    assert surface.gray_alpha16_pixels() == pixels


def test_from_cmyk8():
    pixels = bytes([1, 2, 3, 4])
    surface = eikopixel.Surface.from_cmyk8(1, 1, pixels)

    assert surface.color_type == eikopixel.ColorType.Cmyk8
    assert surface.color_space == eikopixel.ColorSpace.Cmyk
    assert surface.stride == 4
    assert surface.cmyk8_pixels() == pixels
    assert surface.pixels_as(eikopixel.ColorType.Cmyk8) == pixels


PACKED_CONSTRUCTORS = [
    ("from_rgba8", eikopixel.ColorType.Rgba8, 4),
    ("from_rgb8", eikopixel.ColorType.Rgb8, 3),
    ("from_gray8", eikopixel.ColorType.Gray8, 1),
    ("from_gray_alpha8", eikopixel.ColorType.GrayAlpha8, 2),
    ("from_rgba16", eikopixel.ColorType.Rgba16, 8),
    ("from_rgb16", eikopixel.ColorType.Rgb16, 6),
    ("from_gray16", eikopixel.ColorType.Gray16, 2),
    ("from_gray_alpha16", eikopixel.ColorType.GrayAlpha16, 4),
    ("from_cmyk8", eikopixel.ColorType.Cmyk8, 4),
]


@pytest.mark.parametrize(
    ("constructor", "color_type", "bytes_per_pixel"),
    PACKED_CONSTRUCTORS,
)
def test_every_packed_constructor_computes_stride_and_defaults(
    constructor, color_type, bytes_per_pixel
):
    pixels = bytes([0]) * (2 * bytes_per_pixel)
    surface = getattr(eikopixel.Surface, constructor)(2, 1, pixels)

    assert surface.color_type == color_type
    assert surface.width == 2
    assert surface.height == 1
    assert surface.stride == 2 * bytes_per_pixel
    assert surface.pixels == pixels
    assert surface.palette == []


@pytest.mark.parametrize(
    ("constructor", "color_type", "bytes_per_pixel"),
    PACKED_CONSTRUCTORS,
)
def test_short_pixel_buffer_raises_eikopixel_error_with_the_loss_report(
    constructor, color_type, bytes_per_pixel
):
    with pytest.raises(eikopixel.EikopixelError) as caught:
        getattr(eikopixel.Surface, constructor)(2, 2, bytes([0]) * 3)

    error = caught.value
    assert isinstance(error, ValueError)
    expected_bytes = 2 * 2 * bytes_per_pixel
    assert f"{color_type.label} surface of 2x2 expects {expected_bytes} bytes, got 3" == str(error)
    assert error.loss.faithful is False
    assert error.loss.is_faithful is False
    assert error.loss.losses == [str(error)]
    entry = error.loss.entries[0]
    assert isinstance(entry, eikopixel.LossEntry)
    assert entry.code is None
    assert entry.detail == str(error)
    assert error.report == error.loss
    assert error.loss == eikopixel.LossReport.single(str(error))


def test_from_indexed8_short_buffer_raises_eikopixel_error():
    with pytest.raises(eikopixel.EikopixelError) as caught:
        eikopixel.Surface.from_indexed8(2, 2, bytes([0]) * 2, [])

    assert "indexed-8 surface of 2x2 expects 4 bytes, got 2" in str(caught.value)
    assert caught.value.loss.entries[0].detail == str(caught.value)


@pytest.mark.parametrize("dimension", ["width", "height"])
def test_dimensions_must_be_unsigned_32_bit_integers(dimension):
    kwargs = {"width": 1, "height": 1, "pixels": bytes([0, 0, 0, 0])}
    kwargs[dimension] = -1
    with pytest.raises(ValueError) as caught:
        eikopixel.Surface.from_rgba8(**kwargs)
    assert f"{dimension} must be an integer in 0..=4294967295" in str(caught.value)

    kwargs[dimension] = 2**40
    with pytest.raises(ValueError):
        eikopixel.Surface.from_rgba8(**kwargs)

    kwargs[dimension] = "2"
    with pytest.raises(TypeError) as caught:
        eikopixel.Surface.from_rgba8(**kwargs)
    assert f"{dimension} must be an int" in str(caught.value)

    kwargs[dimension] = 1.5
    with pytest.raises(TypeError):
        eikopixel.Surface.from_rgba8(**kwargs)


def test_pixel_values_must_be_integers_in_range():
    with pytest.raises(ValueError) as caught:
        eikopixel.Surface.from_rgba8(1, 1, [1, 2, 3, 256])
    assert "pixels[3] must be an integer in 0..=255, got 256" in str(caught.value)

    with pytest.raises(ValueError):
        eikopixel.Surface.from_rgba8(1, 1, [1, 2, 3, -1])

    with pytest.raises(ValueError):
        eikopixel.Surface.from_rgba8(1, 1, [1, 2, 3, 2**80])

    with pytest.raises(TypeError) as caught:
        eikopixel.Surface.from_rgba8(1, 1, [1, 2, 3, "x"])
    assert "pixels[3] must be an int, got str" in str(caught.value)


def test_pixels_must_be_bytes_like_or_integer_sequence():
    with pytest.raises(TypeError) as caught:
        eikopixel.Surface.from_rgba8(1, 1, "abcd")
    assert "not str" in str(caught.value)

    for bad in (5, None, 1.5, {"a": 1}):
        with pytest.raises(TypeError):
            eikopixel.Surface.from_rgba8(1, 1, bad)


def test_from_indexed8_validates_the_palette():
    with pytest.raises(TypeError):
        eikopixel.Surface.from_indexed8(1, 1, bytes([0]), "abcd")

    with pytest.raises(TypeError):
        eikopixel.Surface.from_indexed8(1, 1, bytes([0]), [1])

    with pytest.raises(ValueError) as caught:
        eikopixel.Surface.from_indexed8(1, 1, bytes([0]), [(1, 2, 3)])
    assert "palette[0] must have 4 components" in str(caught.value)

    with pytest.raises(TypeError) as caught:
        eikopixel.Surface.from_indexed8(1, 1, bytes([0]), [("a", 2, 3, 4)])
    assert "palette[0].red must be an int, got str" in str(caught.value)

    with pytest.raises(ValueError) as caught:
        eikopixel.Surface.from_indexed8(1, 1, bytes([0]), [(1, 2, 3, 256)])
    assert "palette[0].alpha must be an integer in 0..=255" in str(caught.value)

    with pytest.raises(TypeError):
        eikopixel.Surface.from_indexed8(1, 1, bytes([0]), ["abcd"])

    with pytest.raises(TypeError):
        eikopixel.Surface.from_indexed8(1, 1, bytes([0]), None)


def test_zero_sized_surface_is_allowed():
    surface = eikopixel.Surface.from_rgba8(0, 0, b"")

    assert (surface.width, surface.height, surface.stride) == (0, 0, 0)
    assert surface.pixels == b""
    assert surface.rgba8_pixels() == b""


def test_pixels_as_and_specific_accessors_return_bytes_for_the_matching_layout():
    cases = [
        ("from_rgba8", "rgba8_pixels", eikopixel.ColorType.Rgba8, 4),
        ("from_rgb8", "rgb8_pixels", eikopixel.ColorType.Rgb8, 3),
        ("from_indexed8", "indexed8_pixels", eikopixel.ColorType.Indexed8, 1),
        ("from_gray8", "gray8_pixels", eikopixel.ColorType.Gray8, 1),
        (
            "from_gray_alpha8",
            "gray_alpha8_pixels",
            eikopixel.ColorType.GrayAlpha8,
            2,
        ),
        ("from_rgba16", "rgba16_pixels", eikopixel.ColorType.Rgba16, 8),
        ("from_rgb16", "rgb16_pixels", eikopixel.ColorType.Rgb16, 6),
        ("from_gray16", "gray16_pixels", eikopixel.ColorType.Gray16, 2),
        (
            "from_gray_alpha16",
            "gray_alpha16_pixels",
            eikopixel.ColorType.GrayAlpha16,
            4,
        ),
        ("from_cmyk8", "cmyk8_pixels", eikopixel.ColorType.Cmyk8, 4),
    ]
    for constructor, accessor, color_type, bytes_per_pixel in cases:
        pixels = bytes(range(bytes_per_pixel))
        if constructor == "from_indexed8":
            surface = eikopixel.Surface.from_indexed8(1, 1, pixels, [])
        else:
            surface = getattr(eikopixel.Surface, constructor)(1, 1, pixels)

        result = getattr(surface, accessor)()
        assert isinstance(result, bytes)
        assert result == pixels
        assert surface.pixels_as(color_type) == pixels
        assert surface.pixels_as(color_type.label) == pixels


def test_pixels_as_reports_a_mismatched_colour_type():
    surface = eikopixel.Surface.from_rgba8(1, 1, bytes([1, 2, 3, 4]))

    with pytest.raises(eikopixel.EikopixelError) as caught:
        surface.pixels_as(eikopixel.ColorType.Gray8)
    assert "surface colour type Rgba8 is not gray-8" in str(caught.value)
    assert caught.value.loss.losses == [str(caught.value)]

    with pytest.raises(eikopixel.EikopixelError):
        surface.rgba16_pixels()

    with pytest.raises(ValueError) as caught:
        surface.pixels_as("bogus")
    assert "unknown color type" in str(caught.value)

    with pytest.raises(TypeError):
        surface.pixels_as(3)


def test_every_specific_accessor_rejects_a_mismatched_surface():
    surface = eikopixel.Surface.from_gray8(1, 1, bytes([7]))
    accessors = [
        "rgba8_pixels",
        "rgb8_pixels",
        "indexed8_pixels",
        "gray_alpha8_pixels",
        "rgba16_pixels",
        "rgb16_pixels",
        "gray16_pixels",
        "gray_alpha16_pixels",
        "cmyk8_pixels",
    ]
    for accessor in accessors:
        with pytest.raises(eikopixel.EikopixelError):
            getattr(surface, accessor)()
    assert surface.gray8_pixels() == bytes([7])


def test_rgba8_at_reads_pixels_and_checks_bounds_and_layout():
    surface = eikopixel.Surface.from_rgba8(2, 1, bytes([1, 2, 3, 4, 5, 6, 7, 8]))

    assert surface.rgba8_at(0, 0) == (1, 2, 3, 4)
    assert surface.rgba8_at(1, 0) == (5, 6, 7, 8)

    with pytest.raises(eikopixel.EikopixelError) as caught:
        surface.rgba8_at(1, 1)
    assert "out of bounds for 2x1 surface" in str(caught.value)

    with pytest.raises(ValueError):
        surface.rgba8_at(-1, 0)

    with pytest.raises(TypeError):
        surface.rgba8_at("0", 0)

    gray = eikopixel.Surface.from_gray8(1, 1, bytes([7]))
    with pytest.raises(eikopixel.EikopixelError) as caught:
        gray.rgba8_at(0, 0)
    assert "is not RGBA-8" in str(caught.value)


def test_rgba16_at_reads_big_endian_channels_and_checks_layout():
    pixels = bytes([0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08])
    surface = eikopixel.Surface.from_rgba16(1, 1, pixels)

    assert surface.rgba16_at(0, 0) == (0x0102, 0x0304, 0x0506, 0x0708)

    with pytest.raises(eikopixel.EikopixelError):
        surface.rgba16_at(1, 0)

    with pytest.raises(ValueError):
        surface.rgba16_at(0, -1)

    rgba8 = eikopixel.Surface.from_rgba8(1, 1, bytes([1, 2, 3, 4]))
    with pytest.raises(eikopixel.EikopixelError) as caught:
        rgba8.rgba16_at(0, 0)
    assert "is not RGBA-16" in str(caught.value)


def test_with_color_space_returns_a_new_surface_and_leaves_the_original():
    surface = eikopixel.Surface.from_gray16(1, 1, bytes([0, 1]))
    recoloured = surface.with_color_space(eikopixel.ColorSpace.Unspecified)

    assert recoloured is not surface
    assert recoloured.color_space == eikopixel.ColorSpace.Unspecified
    assert recoloured.color_type == eikopixel.ColorType.Gray16
    assert recoloured.pixels == surface.pixels
    assert recoloured.stride == surface.stride
    assert surface.color_space == eikopixel.ColorSpace.Gray
    assert recoloured != surface


def test_with_color_space_accepts_names_and_the_rust_variant_spellings():
    surface = eikopixel.Surface.from_rgba8(1, 1, bytes([1, 2, 3, 4]))

    for name, expected in [
        ("srgb", eikopixel.ColorSpace.Srgb),
        ("Gray", eikopixel.ColorSpace.Gray),
        ("CMYK", eikopixel.ColorSpace.Cmyk),
        ("unspecified", eikopixel.ColorSpace.Unspecified),
        ("Unspecified", eikopixel.ColorSpace.Unspecified),
    ]:
        assert surface.with_color_space(name).color_space == expected


def test_with_color_space_rejects_invalid_values():
    surface = eikopixel.Surface.from_rgba8(1, 1, bytes([1, 2, 3, 4]))

    with pytest.raises(ValueError) as caught:
        surface.with_color_space("adobe")
    assert "unknown color space \"adobe\"" in str(caught.value)

    with pytest.raises(TypeError) as caught:
        surface.with_color_space(3)
    assert "color_space must be a ColorSpace or a str" in str(caught.value)


def test_with_icc_profile_returns_a_new_surface_and_leaves_the_original():
    profile = eikopixel.IccProfile.named("sRGB IEC61966-2.1", bytes([0xDE, 0xAD]))
    surface = eikopixel.Surface.from_gray16(1, 1, bytes([0, 1]))
    profiled = surface.with_icc_profile(profile)

    assert profiled is not surface
    assert profiled.icc_profile == profile
    assert profiled.icc_profile is not profile
    assert profiled.color_space == surface.color_space
    assert profiled.pixels == surface.pixels
    assert surface.icc_profile is None
    assert profiled != surface


def test_with_icc_profile_rejects_non_profiles():
    surface = eikopixel.Surface.from_rgba8(1, 1, bytes([1, 2, 3, 4]))

    with pytest.raises(TypeError):
        surface.with_icc_profile("sRGB")
    with pytest.raises(TypeError):
        surface.with_icc_profile(None)


def test_surfaces_compare_and_hash_by_value():
    pixels = bytes([1, 2, 3, 4])
    first = eikopixel.Surface.from_rgba8(1, 1, pixels)
    second = eikopixel.Surface.from_rgba8(1, 1, bytes([1, 2, 3, 4]))
    other = eikopixel.Surface.from_rgba8(1, 1, bytes([1, 2, 3, 5]))

    assert first == second
    assert first != other
    assert first != "surface"
    assert hash(first) == hash(second)
    assert len({first, second, other}) == 2


def test_surfaces_are_immutable():
    surface = eikopixel.Surface.from_rgba8(1, 1, bytes([1, 2, 3, 4]))

    with pytest.raises(AttributeError):
        surface.width = 2  # type: ignore[misc]
    with pytest.raises(AttributeError):
        surface.pixels = b""  # type: ignore[misc]


def test_surface_repr_names_its_fields():
    surface = eikopixel.Surface.from_rgba8(2, 1, bytes([1, 2, 3, 4, 5, 6, 7, 8]))
    text = repr(surface)

    assert text.startswith("Surface(")
    assert "width=2" in text
    assert "height=1" in text
    assert "stride=8" in text
    assert "color_type=ColorType.Rgba8" in text
    assert "color_space=ColorSpace.Srgb" in text
    assert "pixels=8" in text
    assert "icc_profile=false" in text
