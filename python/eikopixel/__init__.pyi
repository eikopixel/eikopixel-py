"""Type stubs for the ``eikopixel`` extension module.

The Eikogram Pixel Model: the format-free raster surface (``Surface``, with
``ColorType``, ``ColorSpace``, ``PaletteEntry`` and ``IccProfile``) and its
multi-frame framing vocabulary (``Frame``, ``FrameDelay``, ``DisposeOp``,
``BlendOp``, ``LoopCount`` and ``Animation``).

Exported names are also available as attributes of ``eikopixel``.
"""

from collections.abc import Sequence
from typing import ClassVar

__version__: str
__all__: list[str]

BytesLike = bytes | bytearray | memoryview | Sequence[int]
"""Raw bytes: a bytes-like object or a sequence of integers in 0..255."""

class EikopixelError(ValueError):
    """An error from eikopixel: a surface cannot be built or its pixels
    cannot be read as the requested colour type.

    Subclasses ``ValueError``. Crate losses are preserved in ``loss`` (and its
    alias ``report``) as a ``LossReport``.
    """

    loss: LossReport
    """The loss report describing the failure."""

    report: LossReport
    """Alias of ``loss``."""

class ColorType:
    """The pixel layout of a ``Surface``'s pixel buffer.

    The 16-bit layouts store every channel as two bytes, most-significant
    byte first (big-endian).
    """

    Rgba8: ClassVar[ColorType]
    """Four 8-bit channels per pixel: red, green, blue, alpha."""

    Rgb8: ClassVar[ColorType]
    """Three 8-bit channels per pixel: red, green, blue."""

    Indexed8: ClassVar[ColorType]
    """One 8-bit palette index per pixel into ``Surface.palette``."""

    Gray8: ClassVar[ColorType]
    """One 8-bit luminance channel per pixel."""

    GrayAlpha8: ClassVar[ColorType]
    """Two 8-bit channels per pixel: luminance, alpha."""

    Rgba16: ClassVar[ColorType]
    """Four 16-bit channels per pixel, big-endian: red, green, blue, alpha."""

    Rgb16: ClassVar[ColorType]
    """Three 16-bit channels per pixel, big-endian: red, green, blue."""

    Gray16: ClassVar[ColorType]
    """One 16-bit big-endian luminance channel per pixel."""

    GrayAlpha16: ClassVar[ColorType]
    """Two 16-bit channels per pixel, big-endian: luminance, alpha."""

    Cmyk8: ClassVar[ColorType]
    """Four 8-bit channels per pixel: cyan, magenta, yellow, black."""

    @property
    def bytes_per_pixel(self) -> int:
        """Bytes per pixel in a tightly packed surface of this layout."""

    @property
    def channel_bits(self) -> int:
        """Bits per channel: 8 or 16."""

    @property
    def channels(self) -> int:
        """Channels per pixel in the packed layout."""

    @property
    def is_indexed(self) -> bool:
        """Whether pixels are indices into ``Surface.palette``."""

    @property
    def label(self) -> str:
        """Short label used in ``LossReport`` messages (for example ``"RGBA-8"``)."""

    def __repr__(self) -> str: ...
    def __str__(self) -> str: ...
    def __hash__(self) -> int: ...

class ColorSpace:
    """The colour space of a ``Surface``'s pixel values."""

    Srgb: ClassVar[ColorSpace]
    """Device RGB / sRGB, the default for decoded RGB surfaces."""

    Gray: ClassVar[ColorSpace]
    """Device grayscale (luminance channels only)."""

    Cmyk: ClassVar[ColorSpace]
    """Device CMYK (cyan, magenta, yellow, black process inks)."""

    Unspecified: ClassVar[ColorSpace]
    """Unspecified or device-dependent colour space."""

    def __repr__(self) -> str: ...
    def __str__(self) -> str: ...
    def __hash__(self) -> int: ...

class DisposeOp:
    """How the canvas is treated after a frame has been displayed."""

    Keep: ClassVar[DisposeOp]
    """Leave the frame's pixels on the canvas."""

    Background: ClassVar[DisposeOp]
    """Clear the frame's rectangle to transparent black before the next frame."""

    Previous: ClassVar[DisposeOp]
    """Restore the canvas to its state before the frame was drawn."""

    def __repr__(self) -> str: ...
    def __str__(self) -> str: ...
    def __hash__(self) -> int: ...

class BlendOp:
    """How a frame's pixels are combined with the canvas."""

    Source: ClassVar[BlendOp]
    """Replace the canvas pixels with the frame's pixels."""

    Over: ClassVar[BlendOp]
    """Composite the frame over the canvas (source-over)."""

    def __repr__(self) -> str: ...
    def __str__(self) -> str: ...
    def __hash__(self) -> int: ...

class PaletteEntry:
    """A palette entry, stored in channel order."""

    def __init__(self, red: int, green: int, blue: int, alpha: int) -> None:
        """Store one palette entry; each channel is 0..255."""

    @property
    def red(self) -> int:
        """The red channel (0..255)."""

    @property
    def green(self) -> int:
        """The green channel (0..255)."""

    @property
    def blue(self) -> int:
        """The blue channel (0..255)."""

    @property
    def alpha(self) -> int:
        """The alpha channel (0..255)."""

    def __repr__(self) -> str: ...
    def __eq__(self, other: object) -> bool: ...
    def __hash__(self) -> int: ...

class IccProfile:
    """An embedded ICC colour profile."""

    def __init__(self, data: BytesLike, name: str | None = None) -> None:
        """Raw ICC profile bytes (starting with the 128-byte profile header)
        and an optional carried name."""

    @staticmethod
    def named(name: str, data: BytesLike) -> IccProfile:
        """A profile with a carried name."""

    @property
    def data(self) -> bytes:
        """The raw ICC profile bytes."""

    @property
    def name(self) -> str | None:
        """The carried profile name, if any."""

    def __repr__(self) -> str: ...
    def __eq__(self, other: object) -> bool: ...
    def __hash__(self) -> int: ...

class Surface:
    """A decoded, format-free pixel surface.

    Build one with the ``Surface.from_*`` constructors; instances are
    immutable. ``with_color_space`` and ``with_icc_profile`` return a new
    ``Surface``, matching the Rust crate's by-value builder methods.
    """

    @staticmethod
    def from_rgba8(width: int, height: int, pixels: BytesLike) -> Surface:
        """Build a tightly packed RGBA-8 surface (colour space ``ColorSpace.Srgb``).

        Raises ``EikopixelError`` (carrying the ``LossReport`` in ``.loss``)
        when ``pixels`` is not ``width * height * 4`` bytes.
        """

    @staticmethod
    def from_rgb8(width: int, height: int, pixels: BytesLike) -> Surface:
        """Build a tightly packed RGB-8 surface (``ColorSpace.Srgb``)."""

    @staticmethod
    def from_indexed8(
        width: int,
        height: int,
        pixels: BytesLike,
        palette: Sequence[PaletteEntry | tuple[int, int, int, int]],
    ) -> Surface:
        """Build a tightly packed indexed-8 surface with its palette."""

    @staticmethod
    def from_gray8(width: int, height: int, pixels: BytesLike) -> Surface:
        """Build a tightly packed gray-8 surface (``ColorSpace.Gray``)."""

    @staticmethod
    def from_gray_alpha8(width: int, height: int, pixels: BytesLike) -> Surface:
        """Build a tightly packed gray+alpha-8 surface (``ColorSpace.Gray``)."""

    @staticmethod
    def from_rgba16(width: int, height: int, pixels: BytesLike) -> Surface:
        """Build a tightly packed RGBA-16 surface (channels big-endian;
        ``ColorSpace.Srgb``)."""

    @staticmethod
    def from_rgb16(width: int, height: int, pixels: BytesLike) -> Surface:
        """Build a tightly packed RGB-16 surface (channels big-endian;
        ``ColorSpace.Srgb``)."""

    @staticmethod
    def from_gray16(width: int, height: int, pixels: BytesLike) -> Surface:
        """Build a tightly packed gray-16 surface (channel big-endian;
        ``ColorSpace.Gray``)."""

    @staticmethod
    def from_gray_alpha16(width: int, height: int, pixels: BytesLike) -> Surface:
        """Build a tightly packed gray+alpha-16 surface (channels big-endian;
        ``ColorSpace.Gray``)."""

    @staticmethod
    def from_cmyk8(width: int, height: int, pixels: BytesLike) -> Surface:
        """Build a tightly packed CMYK-8 surface (``ColorSpace.Cmyk``)."""

    def with_color_space(self, color_space: ColorSpace | str) -> Surface:
        """Return a copy of this surface with a different colour space, keeping
        the pixel layout. This surface is unchanged.

        ``color_space`` is a ``ColorSpace`` or a name such as ``"srgb"``,
        ``"gray"``, ``"cmyk"`` or ``"unspecified"`` (case-insensitive).
        """

    def with_icc_profile(self, profile: IccProfile) -> Surface:
        """Return a copy of this surface carrying ``profile``. This surface is
        unchanged."""

    @property
    def width(self) -> int:
        """Surface width in pixels."""

    @property
    def height(self) -> int:
        """Surface height in pixels."""

    @property
    def stride(self) -> int:
        """Bytes between the starts of consecutive rows in ``pixels``."""

    @property
    def pixels(self) -> bytes:
        """The row-major pixel data as ``bytes`` (a copy)."""

    @property
    def palette(self) -> list[PaletteEntry]:
        """The palette entries (empty unless ``color_type`` is
        ``ColorType.Indexed8``)."""

    @property
    def color_type(self) -> ColorType:
        """The pixel layout."""

    @property
    def color_space(self) -> ColorSpace:
        """The colour space."""

    @property
    def icc_profile(self) -> IccProfile | None:
        """The embedded ICC colour profile, if any."""

    def pixels_as(self, color_type: ColorType | str) -> bytes:
        """The tightly packed pixel bytes, if this surface has exactly
        ``color_type``.

        Raises ``EikopixelError`` when the surface is not of that colour type.
        """

    def rgba8_pixels(self) -> bytes:
        """The tightly packed RGBA-8 pixel bytes, if this surface is RGBA-8."""

    def rgb8_pixels(self) -> bytes:
        """The tightly packed RGB-8 pixel bytes, if this surface is RGB-8."""

    def indexed8_pixels(self) -> bytes:
        """The tightly packed index bytes, if this surface is indexed-8."""

    def gray8_pixels(self) -> bytes:
        """The tightly packed gray-8 pixel bytes, if this surface is gray-8."""

    def gray_alpha8_pixels(self) -> bytes:
        """The tightly packed gray+alpha-8 pixel bytes, if this surface is
        gray+alpha-8."""

    def rgba16_pixels(self) -> bytes:
        """The tightly packed RGBA-16 pixel bytes (big-endian), if this surface
        is RGBA-16."""

    def rgb16_pixels(self) -> bytes:
        """The tightly packed RGB-16 pixel bytes (big-endian), if this surface
        is RGB-16."""

    def gray16_pixels(self) -> bytes:
        """The tightly packed gray-16 pixel bytes (big-endian), if this surface
        is gray-16."""

    def gray_alpha16_pixels(self) -> bytes:
        """The tightly packed gray+alpha-16 pixel bytes (big-endian), if this
        surface is gray+alpha-16."""

    def cmyk8_pixels(self) -> bytes:
        """The tightly packed CMYK-8 pixel bytes, if this surface is CMYK-8."""

    def rgba8_at(self, x: int, y: int) -> tuple[int, int, int, int]:
        """The pixel at ``(x, y)`` as four RGBA-8 channels, if this surface is
        RGBA-8."""

    def rgba16_at(self, x: int, y: int) -> tuple[int, int, int, int]:
        """The pixel at ``(x, y)`` as four RGBA-16 channels (big-endian in the
        buffer), if this surface is RGBA-16."""

    def __repr__(self) -> str: ...
    def __eq__(self, other: object) -> bool: ...
    def __hash__(self) -> int: ...

class FrameDelay:
    """The display delay of a ``Frame``, as an exact rational number of
    seconds."""

    def __init__(self, numerator: int = 0, denominator: int = 1) -> None:
        """A delay of ``numerator / denominator`` seconds. A zero denominator
        is normalized to one; ``FrameDelay()`` is no delay."""

    ZERO: ClassVar[FrameDelay]
    """No delay (``0/1``)."""

    @property
    def numerator(self) -> int:
        """Numerator of the delay fraction, in seconds."""

    @property
    def denominator(self) -> int:
        """Denominator of the delay fraction."""

    def as_seconds(self) -> float:
        """The delay in seconds."""

    def is_zero(self) -> bool:
        """Whether the delay is zero."""

    def __repr__(self) -> str: ...
    def __eq__(self, other: object) -> bool: ...
    def __hash__(self) -> int: ...

class LoopCount:
    """How often a multi-frame sequence plays."""

    Forever: ClassVar[LoopCount]
    """Repeat the sequence indefinitely."""

    @staticmethod
    def times(count: int) -> LoopCount:
        """Play the sequence ``count`` times (``LoopCount.times(1)`` plays
        once)."""

    @property
    def is_forever(self) -> bool:
        """Whether the sequence repeats indefinitely."""

    @property
    def count(self) -> int | None:
        """The number of plays, or ``None`` for ``LoopCount.Forever``."""

    def __repr__(self) -> str: ...
    def __eq__(self, other: object) -> bool: ...
    def __hash__(self) -> int: ...

class Frame:
    """One frame of a multi-frame raster.

    ``Frame(surface)`` is a full-canvas frame at the origin with no delay,
    keeping its pixels and replacing the canvas (``DisposeOp.Keep``,
    ``BlendOp.Source``). The ``with_*`` methods return a new ``Frame``.
    """

    def __init__(self, surface: Surface) -> None:
        """A full-canvas frame at the origin with no delay, keeping its pixels
        and replacing the canvas."""

    def with_offset(self, x: int, y: int) -> Frame:
        """Return a copy of this frame placed at ``(x, y)`` on the canvas."""

    def with_delay(self, delay: FrameDelay) -> Frame:
        """Return a copy of this frame with the display delay after it."""

    def with_dispose(self, dispose: DisposeOp | str) -> Frame:
        """Return a copy of this frame with the disposal operation.

        ``dispose`` is a ``DisposeOp`` or a name such as ``"keep"``,
        ``"background"`` or ``"previous"`` (case-insensitive).
        """

    def with_blend(self, blend: BlendOp | str) -> Frame:
        """Return a copy of this frame with the blend operation.

        ``blend`` is a ``BlendOp`` or a name such as ``"source"`` or
        ``"over"`` (case-insensitive).
        """

    @property
    def surface(self) -> Surface:
        """The frame's decoded pixels."""

    @property
    def x(self) -> int:
        """Canvas x position of the frame's top-left corner, in pixels."""

    @property
    def y(self) -> int:
        """Canvas y position of the frame's top-left corner, in pixels."""

    @property
    def delay(self) -> FrameDelay:
        """Display delay after this frame."""

    @property
    def dispose(self) -> DisposeOp:
        """How the canvas is treated after this frame is displayed."""

    @property
    def blend(self) -> BlendOp:
        """How this frame's pixels are combined with the canvas."""

    def __repr__(self) -> str: ...
    def __eq__(self, other: object) -> bool: ...
    def __hash__(self) -> int: ...

class Animation:
    """A format-free multi-frame raster: an ordered run of ``Frame`` objects
    composited onto a shared canvas.

    An ``Animation`` is mutable: ``push_frame`` appends to it. The ``with_*``
    builder methods set a field and return the same animation, for chaining.
    """

    def __init__(self, width: int, height: int) -> None:
        """An empty animation over a ``width`` x ``height`` canvas that plays
        once (``LoopCount.times(1)``, ``ColorSpace.Srgb``, no ICC profile, no
        poster)."""

    def push_frame(self, frame: Frame) -> None:
        """Append a frame."""

    def frame_count(self) -> int:
        """The number of frames."""

    def with_loop_count(self, loop_count: LoopCount) -> Animation:
        """Set how often the sequence plays; returns this animation."""

    def with_frame(self, frame: Frame) -> Animation:
        """Append a frame; returns this animation."""

    def with_color_space(self, color_space: ColorSpace | str) -> Animation:
        """Set the colour space shared by the frames; returns this animation.

        ``color_space`` is a ``ColorSpace`` or a name such as ``"srgb"``,
        ``"gray"``, ``"cmyk"`` or ``"unspecified"`` (case-insensitive).
        """

    def with_icc_profile(self, profile: IccProfile) -> Animation:
        """Attach an ICC colour profile shared by the frames; returns this
        animation."""

    def with_poster(self, poster: Surface) -> Animation:
        """Set the still image for decoders that do not play the sequence;
        returns this animation."""

    @property
    def width(self) -> int:
        """Canvas width in pixels."""

    @property
    def height(self) -> int:
        """Canvas height in pixels."""

    @property
    def frames(self) -> list[Frame]:
        """The frames in display order (a fresh list on every access)."""

    @property
    def loop_count(self) -> LoopCount:
        """How often the sequence plays."""

    @property
    def color_space(self) -> ColorSpace:
        """The colour space shared by the frames."""

    @property
    def icc_profile(self) -> IccProfile | None:
        """The embedded ICC colour profile shared by the frames, if any."""

    @property
    def poster(self) -> Surface | None:
        """The still image for decoders that do not play the sequence, if
        any."""

    def __repr__(self) -> str: ...
    def __eq__(self, other: object) -> bool: ...

class LossEntry:
    """One recorded loss: a stable machine-readable code and a human-readable
    detail.

    The ``eikopixel`` 0.2.0 crate records losses as message strings only, so
    ``code`` is ``None`` for entries produced by the crate.
    """

    @property
    def code(self) -> str | None:
        """The stable machine-readable loss code; ``None`` when the source
        report carries only a message."""

    @property
    def detail(self) -> str:
        """The human-readable detail."""

    def __str__(self) -> str: ...
    def __repr__(self) -> str: ...
    def __eq__(self, other: object) -> bool: ...
    def __hash__(self) -> int: ...

class LossReport:
    """What a projection lost or refused; empty when faithful.

    A surface that cannot be built, or whose pixels cannot be read as a
    colour type, raises ``EikopixelError`` carrying this report in ``.loss``.
    """

    def __init__(self, messages: Sequence[str] | None = None) -> None:
        """An empty, faithful report, or one holding the given loss messages."""

    @staticmethod
    def single(message: str) -> LossReport:
        """A report holding one loss message."""

    @property
    def faithful(self) -> bool:
        """Whether the report is faithful (no recorded losses)."""

    @property
    def is_faithful(self) -> bool:
        """Alias of ``faithful`` (matching ``is_faithful()`` in the Rust crate)."""

    @property
    def entries(self) -> list[LossEntry]:
        """The recorded losses in order."""

    @property
    def losses(self) -> list[str]:
        """The recorded loss messages as strings."""

    def __str__(self) -> str: ...
    def __repr__(self) -> str: ...
    def __eq__(self, other: object) -> bool: ...
    def __hash__(self) -> int: ...
