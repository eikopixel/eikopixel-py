"""Typed usage sample for the eikopixel stubs; checked with mypy --strict in CI.

Not collected by pytest (the file name does not match the test pattern).
"""

import eikopixel

version: str = eikopixel.__version__
names: list[str] = eikopixel.__all__

surface: eikopixel.Surface = eikopixel.Surface.from_rgba8(1, 1, b"\x00\x00\x00\xff")
surface = eikopixel.Surface.from_rgb8(1, 1, [1, 2, 3])
surface = eikopixel.Surface.from_gray8(1, 1, bytearray(b"\x07"))
surface = eikopixel.Surface.from_gray_alpha8(1, 1, b"\x07\x09")
surface = eikopixel.Surface.from_rgba16(1, 1, b"\x00" * 8)
surface = eikopixel.Surface.from_rgb16(1, 1, b"\x00" * 6)
surface = eikopixel.Surface.from_gray16(1, 1, b"\x00" * 2)
surface = eikopixel.Surface.from_gray_alpha16(1, 1, b"\x00" * 4)
surface = eikopixel.Surface.from_cmyk8(1, 1, b"\x00" * 4)

entry: eikopixel.PaletteEntry = eikopixel.PaletteEntry(1, 2, 3, 255)
indexed: eikopixel.Surface = eikopixel.Surface.from_indexed8(
    1, 1, b"\x00", [entry, (4, 5, 6, 128)]
)

width: int = surface.width
height: int = surface.height
stride: int = surface.stride
pixels: bytes = surface.pixels
palette: list[eikopixel.PaletteEntry] = indexed.palette
color_type: eikopixel.ColorType = surface.color_type
color_space: eikopixel.ColorSpace = surface.color_space
profile: eikopixel.IccProfile | None = surface.icc_profile

rgba8: bytes = surface.rgba8_pixels()
rgb8: bytes = surface.rgb8_pixels()
indexed8: bytes = surface.indexed8_pixels()
gray8: bytes = surface.gray8_pixels()
gray_alpha8: bytes = surface.gray_alpha8_pixels()
rgba16: bytes = surface.rgba16_pixels()
rgb16: bytes = surface.rgb16_pixels()
gray16: bytes = surface.gray16_pixels()
gray_alpha16: bytes = surface.gray_alpha16_pixels()
cmyk8: bytes = surface.cmyk8_pixels()
as_rgba8: bytes = surface.pixels_as(eikopixel.ColorType.Rgba8)
as_name: bytes = surface.pixels_as("rgba8")
pixel: tuple[int, int, int, int] = surface.rgba8_at(0, 0)
pixel16: tuple[int, int, int, int] = surface.rgba16_at(0, 0)

icc: eikopixel.IccProfile = eikopixel.IccProfile(b"\x00" * 128)
icc_named: eikopixel.IccProfile = eikopixel.IccProfile.named("sRGB", [0, 1, 2])
icc_data: bytes = icc_named.data
icc_name: str | None = icc_named.name
profiled: eikopixel.Surface = surface.with_color_space(eikopixel.ColorSpace.Unspecified)
profiled = profiled.with_color_space("gray").with_icc_profile(icc_named)

ct: eikopixel.ColorType = eikopixel.ColorType.GrayAlpha16
bpp: int = ct.bytes_per_pixel
bits: int = ct.channel_bits
channels: int = ct.channels
is_indexed: bool = ct.is_indexed
label: str = ct.label
cs: eikopixel.ColorSpace = eikopixel.ColorSpace.Cmyk
dispose: eikopixel.DisposeOp = eikopixel.DisposeOp.Background
blend: eikopixel.BlendOp = eikopixel.BlendOp.Over

delay: eikopixel.FrameDelay = eikopixel.FrameDelay(3, 100)
zero_delay: eikopixel.FrameDelay = eikopixel.FrameDelay()
zero_const: eikopixel.FrameDelay = eikopixel.FrameDelay.ZERO
delay_num: int = delay.numerator
delay_den: int = delay.denominator
seconds: float = delay.as_seconds()
is_zero: bool = delay.is_zero()

frame: eikopixel.Frame = eikopixel.Frame(surface)
frame = (
    frame.with_offset(2, 3)
    .with_delay(delay)
    .with_dispose(eikopixel.DisposeOp.Keep)
    .with_blend("over")
)
frame_surface: eikopixel.Surface = frame.surface
frame_x: int = frame.x
frame_y: int = frame.y
frame_delay: eikopixel.FrameDelay = frame.delay
frame_dispose: eikopixel.DisposeOp = frame.dispose
frame_blend: eikopixel.BlendOp = frame.blend

loop_forever: eikopixel.LoopCount = eikopixel.LoopCount.Forever
loop_times: eikopixel.LoopCount = eikopixel.LoopCount.times(3)
is_forever: bool = loop_forever.is_forever
count: int | None = loop_times.count

animation: eikopixel.Animation = eikopixel.Animation(4, 5)
animation.push_frame(frame)
frame_count: int = animation.frame_count()
animation = (
    animation.with_frame(frame)
    .with_loop_count(loop_times)
    .with_color_space("srgb")
    .with_icc_profile(icc)
    .with_poster(surface)
)
frames: list[eikopixel.Frame] = animation.frames
anim_width: int = animation.width
anim_height: int = animation.height
anim_loop: eikopixel.LoopCount = animation.loop_count
anim_space: eikopixel.ColorSpace = animation.color_space
anim_icc: eikopixel.IccProfile | None = animation.icc_profile
anim_poster: eikopixel.Surface | None = animation.poster

report: eikopixel.LossReport = eikopixel.LossReport()
report = eikopixel.LossReport(["first", "second"])
report = eikopixel.LossReport.single("loss")
faithful: bool = report.faithful
is_faithful: bool = report.is_faithful
entries: list[eikopixel.LossEntry] = report.entries
entry_detail: str = entries[0].detail
entry_code: str | None = entries[0].code
messages: list[str] = report.losses
text: str = str(report)

try:
    eikopixel.Surface.from_rgba8(2, 2, b"\x00" * 4)
except eikopixel.EikopixelError as exc:
    error_message: str = str(exc)
    loss: eikopixel.LossReport = exc.loss
    alias: eikopixel.LossReport = exc.report
    first: str = loss.entries[0].detail
