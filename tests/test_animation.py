"""Frames, frame delays, loop counts and animations."""

from __future__ import annotations

import pytest

import eikopixel


@pytest.fixture
def surface():
    return eikopixel.Surface.from_rgba8(1, 1, bytes([1, 2, 3, 4]))


def test_frame_new_has_default_framing(surface):
    frame = eikopixel.Frame(surface)

    assert isinstance(frame, eikopixel.Frame)
    assert frame.surface == surface
    assert frame.surface is not surface
    assert frame.x == 0
    assert frame.y == 0
    assert frame.delay == eikopixel.FrameDelay.ZERO
    assert frame.dispose == eikopixel.DisposeOp.Keep
    assert frame.blend == eikopixel.BlendOp.Source


def test_frame_builders_return_new_frames_and_leave_the_original(surface):
    original = eikopixel.Frame(surface)
    moved = original.with_offset(2, 3)
    delayed = original.with_delay(eikopixel.FrameDelay(3, 100))
    disposed = original.with_dispose(eikopixel.DisposeOp.Background)
    blended = original.with_blend(eikopixel.BlendOp.Over)

    assert moved is not original
    assert (moved.x, moved.y) == (2, 3)
    assert (original.x, original.y) == (0, 0)

    assert delayed.delay == eikopixel.FrameDelay(3, 100)
    assert original.delay == eikopixel.FrameDelay.ZERO

    assert disposed.dispose == eikopixel.DisposeOp.Background
    assert original.dispose == eikopixel.DisposeOp.Keep

    assert blended.blend == eikopixel.BlendOp.Over
    assert original.blend == eikopixel.BlendOp.Source

    chained = (
        original.with_offset(2, 3)
        .with_delay(eikopixel.FrameDelay(3, 100))
        .with_dispose(eikopixel.DisposeOp.Background)
        .with_blend(eikopixel.BlendOp.Over)
    )
    assert chained.x == 2
    assert chained.y == 3
    assert chained.delay == eikopixel.FrameDelay(3, 100)
    assert chained.dispose == eikopixel.DisposeOp.Background
    assert chained.blend == eikopixel.BlendOp.Over
    assert chained.surface == surface


def test_frame_builders_accept_name_spellings(surface):
    frame = eikopixel.Frame(surface)

    assert frame.with_dispose("keep").dispose == eikopixel.DisposeOp.Keep
    assert frame.with_dispose("Background").dispose == eikopixel.DisposeOp.Background
    assert frame.with_dispose("previous").dispose == eikopixel.DisposeOp.Previous
    assert frame.with_blend("source").blend == eikopixel.BlendOp.Source
    assert frame.with_blend("Over").blend == eikopixel.BlendOp.Over


def test_frame_builders_reject_invalid_values(surface):
    frame = eikopixel.Frame(surface)

    with pytest.raises(ValueError) as caught:
        frame.with_dispose("erase")
    assert "unknown dispose operation" in str(caught.value)
    with pytest.raises(TypeError):
        frame.with_dispose(3)

    with pytest.raises(ValueError) as caught:
        frame.with_blend("multiply")
    assert "unknown blend operation" in str(caught.value)
    with pytest.raises(TypeError):
        frame.with_blend(3)

    with pytest.raises(TypeError):
        frame.with_delay("0.03")
    with pytest.raises(TypeError):
        frame.with_delay(3)

    with pytest.raises(ValueError):
        frame.with_offset(-1, 0)
    with pytest.raises(TypeError):
        frame.with_offset("2", 3)


def test_frame_requires_a_surface():
    with pytest.raises(TypeError):
        eikopixel.Frame("surface")
    with pytest.raises(TypeError):
        eikopixel.Frame()


def test_frames_compare_and_hash_by_value(surface):
    first = (
        eikopixel.Frame(surface)
        .with_offset(2, 3)
        .with_delay(eikopixel.FrameDelay(3, 100))
        .with_dispose(eikopixel.DisposeOp.Background)
        .with_blend(eikopixel.BlendOp.Over)
    )
    second = (
        eikopixel.Frame(eikopixel.Surface.from_rgba8(1, 1, bytes([1, 2, 3, 4])))
        .with_offset(2, 3)
        .with_delay(eikopixel.FrameDelay(3, 100))
        .with_dispose(eikopixel.DisposeOp.Background)
        .with_blend(eikopixel.BlendOp.Over)
    )
    moved = first.with_offset(0, 0)
    recoloured = first.with_blend(eikopixel.BlendOp.Source)

    assert first == second
    assert hash(first) == hash(second)
    assert first != moved
    assert first != recoloured
    assert first != surface
    assert len({first, second, moved, recoloured}) == 3


def test_frame_repr_names_its_fields(surface):
    frame = (
        eikopixel.Frame(surface)
        .with_offset(2, 3)
        .with_delay(eikopixel.FrameDelay(3, 100))
        .with_dispose(eikopixel.DisposeOp.Background)
        .with_blend(eikopixel.BlendOp.Over)
    )

    assert repr(frame) == (
        "Frame(x=2, y=3, width=1, height=1, "
        "delay=FrameDelay(numerator=3, denominator=100), "
        "dispose=DisposeOp.Background, blend=BlendOp.Over)"
    )


def test_animation_new_defaults():
    animation = eikopixel.Animation(4, 5)

    assert isinstance(animation, eikopixel.Animation)
    assert animation.width == 4
    assert animation.height == 5
    assert animation.frames == []
    assert animation.frame_count() == 0
    assert animation.loop_count == eikopixel.LoopCount.times(1)
    assert animation.color_space == eikopixel.ColorSpace.Srgb
    assert animation.icc_profile is None
    assert animation.poster is None


def test_animation_validates_canvas_dimensions():
    with pytest.raises(ValueError):
        eikopixel.Animation(-1, 2)
    with pytest.raises(ValueError):
        eikopixel.Animation(1, 2**40)
    with pytest.raises(TypeError):
        eikopixel.Animation("4", 5)


def test_animation_push_frame_mutates_in_place(surface):
    animation = eikopixel.Animation(4, 5)
    frame = eikopixel.Frame(surface).with_offset(2, 3)

    result = animation.push_frame(frame)

    assert result is None
    assert animation.frame_count() == 1
    assert animation.frames == [frame]
    assert animation.frames[0].x == 2


def test_animation_frames_property_is_a_fresh_list(surface):
    frame = eikopixel.Frame(surface)
    animation = eikopixel.Animation(1, 1).with_frame(frame)

    frames = animation.frames
    frames.clear()

    assert animation.frame_count() == 1
    assert animation.frames == [frame]
    assert animation.frames is not animation.frames


def test_animation_builders_return_the_same_animation_and_apply_the_change(surface):
    animation = eikopixel.Animation(4, 5)
    frame = eikopixel.Frame(surface)
    profile = eikopixel.IccProfile.named("sRGB IEC61966-2.1", bytes([0xDE, 0xAD]))
    poster = eikopixel.Surface.from_gray8(1, 1, bytes([9]))

    assert animation.with_frame(frame) is animation
    assert animation.frame_count() == 1
    assert animation.frames == [frame]

    assert animation.with_loop_count(eikopixel.LoopCount.Forever) is animation
    assert animation.loop_count == eikopixel.LoopCount.Forever

    assert animation.with_color_space(eikopixel.ColorSpace.Gray) is animation
    assert animation.color_space == eikopixel.ColorSpace.Gray

    assert animation.with_color_space("cmyk") is animation
    assert animation.color_space == eikopixel.ColorSpace.Cmyk

    assert animation.with_icc_profile(profile) is animation
    assert animation.icc_profile == profile

    assert animation.with_poster(poster) is animation
    assert animation.poster == poster


def test_animation_builder_failure_leaves_the_animation_unchanged(surface):
    animation = eikopixel.Animation(2, 2)
    frame = eikopixel.Frame(surface)

    with pytest.raises(ValueError) as caught:
        animation.with_color_space("adobe")
    assert "unknown color space" in str(caught.value)

    with pytest.raises(TypeError):
        animation.with_loop_count(3)
    with pytest.raises(TypeError):
        animation.with_frame("frame")
    with pytest.raises(TypeError):
        animation.with_icc_profile("profile")
    with pytest.raises(TypeError):
        animation.with_poster("poster")

    assert animation.color_space == eikopixel.ColorSpace.Srgb
    assert animation.loop_count == eikopixel.LoopCount.times(1)
    assert animation.frame_count() == 0
    assert animation.icc_profile is None
    assert animation.poster is None
    assert frame == eikopixel.Frame(surface)


def test_animations_compare_by_value(surface):
    frame = eikopixel.Frame(surface)
    base = eikopixel.Animation(4, 5).with_frame(frame)
    same = eikopixel.Animation(4, 5).with_frame(eikopixel.Frame(surface))
    other_loop = (
        eikopixel.Animation(4, 5)
        .with_frame(eikopixel.Frame(surface))
        .with_loop_count(eikopixel.LoopCount.Forever)
    )
    other_poster = eikopixel.Animation(4, 5).with_frame(frame).with_poster(surface)

    assert base == same
    assert base != other_loop
    assert base != other_poster
    assert other_loop != other_poster
    assert base != "animation"

    # The builders mutate in place and return the same animation.
    assert base.loop_count == eikopixel.LoopCount.times(1)
    assert base.poster is None


def test_animation_repr_names_its_fields(surface):
    animation = (
        eikopixel.Animation(4, 5)
        .with_frame(eikopixel.Frame(surface))
        .with_loop_count(eikopixel.LoopCount.Forever)
    )

    assert repr(animation) == (
        "Animation(width=4, height=5, frames=1, loop_count=LoopCount.Forever)"
    )
    assert repr(eikopixel.Animation(1, 1)) == (
        "Animation(width=1, height=1, frames=0, loop_count=LoopCount.times(1))"
    )
