"""Value types: ColorType, ColorSpace, PaletteEntry, IccProfile, FrameDelay,
DisposeOp, BlendOp, LoopCount, LossReport/LossEntry and EikopixelError."""

from __future__ import annotations

import importlib.metadata

import pytest

import eikopixel


def test_module_surface():
    assert eikopixel.__version__ == "0.1.0"
    assert importlib.metadata.version("eikopixel") == eikopixel.__version__
    assert set(eikopixel.__all__) == {
        "Animation",
        "BlendOp",
        "ColorSpace",
        "ColorType",
        "DisposeOp",
        "EikopixelError",
        "Frame",
        "FrameDelay",
        "IccProfile",
        "LoopCount",
        "LossEntry",
        "LossReport",
        "PaletteEntry",
        "Surface",
        "__version__",
    }
    for name in eikopixel.__all__:
        assert hasattr(eikopixel, name), f"{name} missing from the module"
    assert issubclass(eikopixel.EikopixelError, ValueError)
    assert "Eikogram Pixel Model" in (eikopixel.__doc__ or "")


def test_color_types_are_distinct_hashable_members():
    members = [
        eikopixel.ColorType.Rgba8,
        eikopixel.ColorType.Rgb8,
        eikopixel.ColorType.Indexed8,
        eikopixel.ColorType.Gray8,
        eikopixel.ColorType.GrayAlpha8,
        eikopixel.ColorType.Rgba16,
        eikopixel.ColorType.Rgb16,
        eikopixel.ColorType.Gray16,
        eikopixel.ColorType.GrayAlpha16,
        eikopixel.ColorType.Cmyk8,
    ]
    assert len(set(members)) == 10
    assert len(members) == 10
    for member in members:
        assert isinstance(member, eikopixel.ColorType)
        assert member == member
        assert hash(member) == hash(member)
        assert repr(member).startswith("ColorType.")
    assert eikopixel.ColorType.Rgba8 != eikopixel.ColorType.Rgba16


@pytest.mark.parametrize(
    ("color_type", "bytes_per_pixel", "channels", "channel_bits", "label"),
    [
        (eikopixel.ColorType.Rgba8, 4, 4, 8, "RGBA-8"),
        (eikopixel.ColorType.Rgb8, 3, 3, 8, "RGB-8"),
        (eikopixel.ColorType.Indexed8, 1, 1, 8, "indexed-8"),
        (eikopixel.ColorType.Gray8, 1, 1, 8, "gray-8"),
        (eikopixel.ColorType.GrayAlpha8, 2, 2, 8, "gray+alpha-8"),
        (eikopixel.ColorType.Rgba16, 8, 4, 16, "RGBA-16"),
        (eikopixel.ColorType.Rgb16, 6, 3, 16, "RGB-16"),
        (eikopixel.ColorType.Gray16, 2, 1, 16, "gray-16"),
        (eikopixel.ColorType.GrayAlpha16, 4, 2, 16, "gray+alpha-16"),
        (eikopixel.ColorType.Cmyk8, 4, 4, 8, "CMYK-8"),
    ],
)
def test_color_type_reports_its_geometry(
    color_type, bytes_per_pixel, channels, channel_bits, label
):
    assert color_type.bytes_per_pixel == bytes_per_pixel
    assert color_type.channels == channels
    assert color_type.channel_bits == channel_bits
    assert color_type.label == label
    assert color_type.is_indexed is (color_type == eikopixel.ColorType.Indexed8)


def test_color_spaces_are_distinct_hashable_members():
    members = [
        eikopixel.ColorSpace.Srgb,
        eikopixel.ColorSpace.Gray,
        eikopixel.ColorSpace.Cmyk,
        eikopixel.ColorSpace.Unspecified,
    ]
    assert len(set(members)) == 4
    for member in members:
        assert isinstance(member, eikopixel.ColorSpace)
        assert repr(member).startswith("ColorSpace.")
    assert eikopixel.ColorSpace.Srgb != eikopixel.ColorSpace.Gray


def test_palette_entry_stores_channels():
    entry = eikopixel.PaletteEntry(255, 0, 128, 64)

    assert entry.red == 255
    assert entry.green == 0
    assert entry.blue == 128
    assert entry.alpha == 64
    assert repr(entry) == "PaletteEntry(red=255, green=0, blue=128, alpha=64)"


def test_palette_entries_compare_and_hash_by_value():
    first = eikopixel.PaletteEntry(1, 2, 3, 255)
    second = eikopixel.PaletteEntry(1, 2, 3, 255)
    other = eikopixel.PaletteEntry(1, 2, 3, 254)

    assert first == second
    assert first != other
    assert first != (1, 2, 3, 255)
    assert hash(first) == hash(second)


def test_palette_entry_validates_channels():
    with pytest.raises(ValueError) as caught:
        eikopixel.PaletteEntry(-1, 0, 0, 0)
    assert "red must be an integer in 0..=255" in str(caught.value)

    with pytest.raises(ValueError) as caught:
        eikopixel.PaletteEntry(0, 0, 0, 256)
    assert "alpha must be an integer in 0..=255" in str(caught.value)

    with pytest.raises(TypeError) as caught:
        eikopixel.PaletteEntry(0, 0, 0, "255")
    assert "alpha must be an int" in str(caught.value)


def test_icc_profile_holds_data_and_optional_name():
    profile = eikopixel.IccProfile(bytes([1, 2, 3]))
    assert profile.data == bytes([1, 2, 3])
    assert profile.name is None
    assert repr(profile) == "IccProfile(data=3 bytes)"

    named = eikopixel.IccProfile.named("sRGB IEC61966-2.1", [0xDE, 0xAD])
    assert named.data == bytes([0xDE, 0xAD])
    assert named.name == "sRGB IEC61966-2.1"
    assert repr(named) == "IccProfile(name='sRGB IEC61966-2.1', data=2 bytes)"

    explicit = eikopixel.IccProfile(bytearray([0xDE, 0xAD]), "sRGB IEC61966-2.1")
    assert explicit == named


def test_icc_profiles_compare_and_hash_by_value():
    first = eikopixel.IccProfile(b"\x01\x02", "profile")
    second = eikopixel.IccProfile.named("profile", b"\x01\x02")
    other = eikopixel.IccProfile(b"\x01\x02")

    assert first == second
    assert first != other
    assert hash(first) == hash(second)


def test_icc_profile_validates_input():
    with pytest.raises(TypeError):
        eikopixel.IccProfile("not bytes")
    with pytest.raises(TypeError):
        eikopixel.IccProfile(b"\x00", 5)
    with pytest.raises(TypeError):
        eikopixel.IccProfile.named(5, b"\x00")
    with pytest.raises(ValueError):
        eikopixel.IccProfile([256])


def test_frame_delay_is_an_exact_rational():
    delay = eikopixel.FrameDelay(3, 100)

    assert delay.numerator == 3
    assert delay.denominator == 100
    assert delay.as_seconds() == pytest.approx(0.03)
    assert delay.is_zero() is False
    assert repr(delay) == "FrameDelay(numerator=3, denominator=100)"


def test_frame_delay_zero_and_defaults():
    assert eikopixel.FrameDelay() == eikopixel.FrameDelay.ZERO
    assert eikopixel.FrameDelay.ZERO.numerator == 0
    assert eikopixel.FrameDelay.ZERO.denominator == 1
    assert eikopixel.FrameDelay.ZERO.is_zero() is True
    assert eikopixel.FrameDelay.ZERO.as_seconds() == 0.0


def test_frame_delay_normalizes_a_zero_denominator():
    delay = eikopixel.FrameDelay(1, 0)

    assert delay == eikopixel.FrameDelay(1, 1)
    assert delay.denominator == 1
    assert delay.as_seconds() == 1.0


def test_frame_delay_compares_and_hashes_by_value():
    assert eikopixel.FrameDelay(1, 2) == eikopixel.FrameDelay(1, 2)
    assert hash(eikopixel.FrameDelay(1, 2)) == hash(eikopixel.FrameDelay(1, 2))
    assert eikopixel.FrameDelay(1, 2) != eikopixel.FrameDelay(1, 3)


def test_frame_delay_validates_rational_components():
    with pytest.raises(ValueError) as caught:
        eikopixel.FrameDelay(-1, 1)
    assert "numerator must be an integer in 0..=4294967295" in str(caught.value)

    with pytest.raises(ValueError):
        eikopixel.FrameDelay(1, 2**40)

    with pytest.raises(TypeError):
        eikopixel.FrameDelay("1", 2)


def test_dispose_ops_and_blend_ops_are_distinct_members():
    dispose_ops = [
        eikopixel.DisposeOp.Keep,
        eikopixel.DisposeOp.Background,
        eikopixel.DisposeOp.Previous,
    ]
    blend_ops = [eikopixel.BlendOp.Source, eikopixel.BlendOp.Over]

    assert len(set(dispose_ops)) == 3
    assert len(set(blend_ops)) == 2
    assert repr(eikopixel.DisposeOp.Background) == "DisposeOp.Background"
    assert repr(eikopixel.BlendOp.Over) == "BlendOp.Over"
    assert eikopixel.DisposeOp.Keep != eikopixel.BlendOp.Source


def test_loop_count_times_and_forever():
    times = eikopixel.LoopCount.times(3)
    forever = eikopixel.LoopCount.Forever

    assert times.count == 3
    assert times.is_forever is False
    assert repr(times) == "LoopCount.times(3)"
    assert forever.count is None
    assert forever.is_forever is True
    assert repr(forever) == "LoopCount.Forever"
    assert times != forever
    assert eikopixel.LoopCount.times(3) == times
    assert hash(eikopixel.LoopCount.times(3)) == hash(times)
    assert eikopixel.LoopCount.times(1).count == 1


def test_loop_count_validates_the_repeat_count():
    with pytest.raises(ValueError) as caught:
        eikopixel.LoopCount.times(-1)
    assert "count must be an integer in 0..=4294967295" in str(caught.value)

    with pytest.raises(ValueError):
        eikopixel.LoopCount.times(2**40)

    with pytest.raises(TypeError):
        eikopixel.LoopCount.times("3")


def test_loss_report_is_faithful_when_empty():
    report = eikopixel.LossReport()

    assert report.faithful is True
    assert report.is_faithful is True
    assert report.entries == []
    assert report.losses == []
    assert str(report) == "no loss"
    assert repr(report) == "LossReport(entries=[])"


def test_loss_report_single_carries_one_entry():
    report = eikopixel.LossReport.single("surface pixel buffer size overflows")

    assert report.faithful is False
    assert report.is_faithful is False
    assert report.losses == ["surface pixel buffer size overflows"]
    assert str(report) == "surface pixel buffer size overflows"
    entry = report.entries[0]
    assert isinstance(entry, eikopixel.LossEntry)
    assert entry.code is None
    assert entry.detail == "surface pixel buffer size overflows"
    assert str(entry) == "surface pixel buffer size overflows"
    assert repr(entry) == (
        "LossEntry(code=None, detail='surface pixel buffer size overflows')"
    )
    assert repr(report) == (
        "LossReport(entries=['surface pixel buffer size overflows'])"
    )


def test_loss_report_holds_messages_in_order():
    report = eikopixel.LossReport(["first", "second"])

    assert report.faithful is False
    assert report.losses == ["first", "second"]
    assert [entry.detail for entry in report.entries] == ["first", "second"]
    assert [entry.code for entry in report.entries] == [None, None]
    assert str(report) == "first; second"
    assert repr(report) == "LossReport(entries=['first', 'second'])"


def test_loss_reports_compare_and_hash_by_value():
    first = eikopixel.LossReport.single("a")
    second = eikopixel.LossReport(["a"])

    assert first == second
    assert hash(first) == hash(second)
    assert first != eikopixel.LossReport.single("b")
    assert first != eikopixel.LossReport()


def test_loss_report_validates_messages():
    with pytest.raises(TypeError) as caught:
        eikopixel.LossReport("abc")
    assert "use LossReport.single(message)" in str(caught.value)

    with pytest.raises(TypeError):
        eikopixel.LossReport(["ok", 3])

    with pytest.raises(TypeError):
        eikopixel.LossReport(5)

    with pytest.raises(TypeError):
        eikopixel.LossReport.single(3)


def test_eikopixel_error_carries_the_loss_report():
    with pytest.raises(eikopixel.EikopixelError) as caught:
        eikopixel.Surface.from_rgba8(2, 2, bytes([0]) * 4)

    error = caught.value
    assert isinstance(error, ValueError)
    assert error.loss.faithful is False
    assert error.loss.losses == [str(error)]
    assert error.loss.entries[0].detail == str(error)
    assert error.report == error.loss

    with pytest.raises(eikopixel.EikopixelError) as caught:
        eikopixel.Surface.from_rgba8(1, 1, bytes([1, 2, 3, 4])).rgba8_at(9, 9)
    assert "out of bounds" in str(caught.value)
    assert caught.value.loss.entries[0].detail == str(caught.value)
