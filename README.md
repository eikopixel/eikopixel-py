# eikopixel (Python)

Python bindings for the *Eikogram Pixel Model* — the format-free raster
super-model — built with [PyO3](https://github.com/PyO3/pyo3) +
[maturin](https://github.com/PyO3/maturin).

A `Surface` is a decoded, format-free pixel surface: the pixel layout
(`ColorType`), colour space (`ColorSpace`), palette, embedded ICC profile and
row-major pixel buffer of a raster image. `Animation`, `Frame`, `FrameDelay`,
`DisposeOp`, `BlendOp` and `LoopCount` carry the multi-frame framing facts
over the same `Surface` type.

The model lives in [`eikopixel/eikopixel`](https://github.com/eikopixel/eikopixel)
(crate `eikopixel`, published on crates.io) and lands here as a Cargo
dependency; this repository owns only the Python surface and the packaging.
The format models (PNG, DIB, ...) project to and from the surface through the
crate's `ToSurface` / `FromSurface` traits.

## Install

```sh
pip install eikopixel
```

## Usage

```python
import eikopixel

pixels = bytes([255, 0, 0, 255, 0, 255, 0, 255])
surface = eikopixel.Surface.from_rgba8(2, 1, pixels)

surface.width        # 2
surface.height       # 1
surface.stride       # 8 (bytes between the starts of consecutive rows)
surface.pixels       # the row-major pixel bytes
surface.color_type   # eikopixel.ColorType.Rgba8
surface.color_space  # eikopixel.ColorSpace.Srgb
surface.palette      # [] (empty unless indexed)
surface.icc_profile  # None

surface.rgba8_pixels()          # pixels
surface.pixels_as("rgba8")      # pixels
surface.rgba8_at(0, 0)          # (255, 0, 0, 255)
```

`Surface` instances are immutable. The `with_*` builders return a new
`Surface`, matching the Rust crate's by-value builder methods, and leave the
original unchanged:

```python
profile = eikopixel.IccProfile.named("sRGB IEC61966-2.1", icc_bytes)
profiled = surface.with_color_space("unspecified").with_icc_profile(profile)
```

### Constructors

Each `Surface.from_*` constructor builds a tightly packed surface (the stride
is the row width in bytes) and raises `EikopixelError` when `pixels` is not
the expected size:

| Constructor | `color_type` | `color_space` | Bytes per pixel |
|---|---|---|---|
| `Surface.from_rgba8(width, height, pixels)` | `Rgba8` | `Srgb` | 4 |
| `Surface.from_rgb8(width, height, pixels)` | `Rgb8` | `Srgb` | 3 |
| `Surface.from_indexed8(width, height, pixels, palette)` | `Indexed8` | `Srgb` | 1 |
| `Surface.from_gray8(width, height, pixels)` | `Gray8` | `Gray` | 1 |
| `Surface.from_gray_alpha8(width, height, pixels)` | `GrayAlpha8` | `Gray` | 2 |
| `Surface.from_rgba16(width, height, pixels)` | `Rgba16` | `Srgb` | 8 |
| `Surface.from_rgb16(width, height, pixels)` | `Rgb16` | `Srgb` | 6 |
| `Surface.from_gray16(width, height, pixels)` | `Gray16` | `Gray` | 2 |
| `Surface.from_gray_alpha16(width, height, pixels)` | `GrayAlpha16` | `Gray` | 4 |
| `Surface.from_cmyk8(width, height, pixels)` | `Cmyk8` | `Cmyk` | 4 |

`pixels` is a bytes-like object (`bytes`, `bytearray`, `memoryview`) or a
sequence of integers in 0–255. `width` and `height` are unsigned 32-bit
integers. The 16-bit layouts store every channel as two bytes,
most-significant byte first (big-endian):

```python
surface = eikopixel.Surface.from_rgba16(2, 1, bytes(range(16)))
surface.rgba16_at(0, 0)   # (0x0001, 0x0203, 0x0405, 0x0607)
surface.rgba16_at(1, 0)   # (0x0809, 0x0a0b, 0x0c0d, 0x0e0f)
```

### ColorType and ColorSpace

`ColorType` names the pixel layout; its properties report the layout geometry:

```python
ct = eikopixel.ColorType.GrayAlpha16
ct.bytes_per_pixel  # 4
ct.channels         # 2
ct.channel_bits     # 16
ct.is_indexed       # False
ct.label            # "gray+alpha-16" (used in LossReport messages)
```

| `ColorType` member | Pixel layout |
|---|---|
| `Rgba8` | four 8-bit channels: red, green, blue, alpha |
| `Rgb8` | three 8-bit channels: red, green, blue |
| `Indexed8` | one 8-bit palette index per pixel into `palette` |
| `Gray8` | one 8-bit luminance channel |
| `GrayAlpha8` | two 8-bit channels: luminance, alpha |
| `Rgba16` | four 16-bit big-endian channels: red, green, blue, alpha |
| `Rgb16` | three 16-bit big-endian channels: red, green, blue |
| `Gray16` | one 16-bit big-endian luminance channel |
| `GrayAlpha16` | two 16-bit big-endian channels: luminance, alpha |
| `Cmyk8` | four 8-bit channels: cyan, magenta, yellow, black |

`ColorSpace` members are `Srgb`, `Gray`, `Cmyk` and `Unspecified`.
`with_color_space()` and `Surface.pixels_as()` also accept the names as
strings, case-insensitively (`"srgb"`, `"gray"`, `"cmyk"`, `"unspecified"`,
and `"rgba8"`, `"gray_alpha16"`, `"GrayAlpha16"`, ... respectively).

### Pixel accessors

`pixels_as(color_type)` returns the tightly packed pixel bytes when the
surface has exactly that colour type; each layout also has a dedicated
accessor:

```python
surface.rgba8_pixels()       # RGBA-8
surface.rgb8_pixels()        # RGB-8
surface.indexed8_pixels()    # indexed-8 (the palette indices)
surface.gray8_pixels()       # gray-8
surface.gray_alpha8_pixels() # gray+alpha-8
surface.rgba16_pixels()      # RGBA-16 (big-endian)
surface.rgb16_pixels()       # RGB-16 (big-endian)
surface.gray16_pixels()      # gray-16 (big-endian)
surface.gray_alpha16_pixels() # gray+alpha-16 (big-endian)
surface.cmyk8_pixels()       # CMYK-8
```

Every accessor returns a fresh `bytes` object. Asking a surface for a colour
type it does not have raises `EikopixelError`:

```python
try:
    eikopixel.Surface.from_rgba8(1, 1, bytes([1, 2, 3, 4])).pixels_as("gray8")
except eikopixel.EikopixelError as exc:      # also a ValueError
    print(exc)                 # surface colour type Rgba8 is not gray-8
    print(exc.loss.losses)     # ['surface colour type Rgba8 is not gray-8']
```

`rgba8_at(x, y)` reads one RGBA-8 pixel as a 4-tuple of channels and
`rgba16_at(x, y)` reads one RGBA-16 pixel as a 4-tuple of 16-bit channel
values; both raise `EikopixelError` when the surface has the wrong colour type
or `(x, y)` is outside the surface.

### PaletteEntry

```python
entry = eikopixel.PaletteEntry(255, 0, 0, 255)
entry.red, entry.green, entry.blue, entry.alpha  # 255, 0, 0, 255

surface = eikopixel.Surface.from_indexed8(
    2, 1, bytes([0, 1]),
    [eikopixel.PaletteEntry(255, 0, 0, 255), (0, 255, 0, 128)],
)
surface.palette  # [PaletteEntry(red=255, green=0, blue=0, alpha=255),
                 #  PaletteEntry(red=0, green=255, blue=0, alpha=128)]
```

`PaletteEntry(red, green, blue, alpha)` stores one palette entry in channel
order, each channel 0–255. `from_indexed8` accepts palette entries as
`PaletteEntry` objects or as 4-integer `(red, green, blue, alpha)` sequences.

### IccProfile

```python
profile = eikopixel.IccProfile(b"\x00" * 128)                # unnamed
profile.data        # the raw ICC bytes
profile.name        # None

named = eikopixel.IccProfile.named("sRGB IEC61966-2.1", icc_bytes)
named.name          # "sRGB IEC61966-2.1"
explicit = eikopixel.IccProfile(icc_bytes, "sRGB IEC61966-2.1")  # same
```

### Frames and animations

```python
delay = eikopixel.FrameDelay(3, 100)     # 3/100 seconds
delay.numerator, delay.denominator       # 3, 100
delay.as_seconds()                       # 0.03
delay.is_zero()                          # False
eikopixel.FrameDelay()                   # 0/1 (same as FrameDelay.ZERO)
eikopixel.FrameDelay(1, 0)               # denominator 0 is normalized to 1

frame = (
    eikopixel.Frame(surface)             # full-canvas frame at the origin
    .with_offset(2, 3)                   # canvas position of the top-left corner
    .with_delay(delay)
    .with_dispose(eikopixel.DisposeOp.Background)
    .with_blend(eikopixel.BlendOp.Over)
)
frame.x, frame.y                         # 2, 3
frame.surface                            # the frame's Surface
frame.delay, frame.dispose, frame.blend  # FrameDelay, DisposeOp, BlendOp
```

`Frame` is immutable: `with_offset`, `with_delay`, `with_dispose` and
`with_blend` return a new `Frame`. `with_dispose` and `with_blend` also accept
strings: `"keep"`, `"background"`, `"previous"` and `"source"`, `"over"`.
`DisposeOp` members are `Keep`, `Background` and `Previous`; `BlendOp` members
are `Source` and `Over`.

`LoopCount` says how often an animation plays: `LoopCount.times(n)` (with
`count == n`, `is_forever == False`) or `LoopCount.Forever` (`count is None`,
`is_forever == True`).

```python
animation = eikopixel.Animation(4, 5)     # canvas width x height
animation.width, animation.height        # 4, 5
animation.frames                         # []
animation.frame_count()                  # 0
animation.loop_count                     # LoopCount.times(1)
animation.color_space                    # ColorSpace.Srgb
animation.icc_profile                    # None
animation.poster                         # None

animation.push_frame(frame)              # appends in place
animation.frame_count()                  # 1
```

An `Animation` is mutable: `push_frame(frame)` appends to it, and the `with_*`
builder methods set a field and return the same animation (for chaining):

```python
animation = (
    eikopixel.Animation(4, 5)
    .with_frame(frame)
    .with_loop_count(eikopixel.LoopCount.Forever)
    .with_color_space("srgb")
    .with_icc_profile(profile)
    .with_poster(surface)
)
animation.frame_count()  # 1
```

`Animation.with_frame` appends a frame, `with_loop_count` sets the loop policy,
`with_color_space` and `with_icc_profile` set the shared colour semantics, and
`with_poster` sets the still image for decoders that do not play the sequence.

### Errors

Every failure from the model — a pixel buffer of the wrong size, pixels read
as the wrong colour type, a pixel coordinate out of bounds — raises
`eikopixel.EikopixelError`, a subclass of `ValueError`. It carries the
`LossReport` in `.loss` (and its alias `.report`):

```python
try:
    eikopixel.Surface.from_rgba8(2, 2, bytes([0]) * 4)
except eikopixel.EikopixelError as exc:
    message = str(exc)
    # "RGBA-8 surface of 2x2 expects 16 bytes, got 4"
    exc.loss.faithful                     # False
    exc.loss.entries                      # [LossEntry(code=None, detail=...)]
    exc.loss.entries[0].detail            # the message
    exc.loss.losses                       # [the message]
```

`LossReport` is empty when faithful and holds one message per loss otherwise.
It has `faithful` (and its alias `is_faithful`), `entries` (a list of
`LossEntry` objects with `code` and `detail`), `losses` (the message strings)
and a `LossReport.single(message)` constructor; `LossReport()` is the empty,
faithful report and `LossReport(messages)` builds one from a sequence of
strings. The `eikopixel` 0.2.0 crate records losses as message strings only,
so `LossEntry.code` is `None` for crate-produced entries.

Invalid argument values (an unknown colour type name, a negative width, a
channel outside 0–255) raise `ValueError`; wrong argument types (a `str` for
`pixels`, a non-integer dimension) raise `TypeError`.

## Python API

| Member | Description |
|---|---|
| `Surface.from_rgba8(width, height, pixels)` | Tightly packed RGBA-8 surface |
| `Surface.from_rgb8(width, height, pixels)` | Tightly packed RGB-8 surface |
| `Surface.from_indexed8(width, height, pixels, palette)` | Tightly packed indexed-8 surface with its palette |
| `Surface.from_gray8(width, height, pixels)` | Tightly packed gray-8 surface |
| `Surface.from_gray_alpha8(width, height, pixels)` | Tightly packed gray+alpha-8 surface |
| `Surface.from_rgba16(width, height, pixels)` | Tightly packed RGBA-16 surface |
| `Surface.from_rgb16(width, height, pixels)` | Tightly packed RGB-16 surface |
| `Surface.from_gray16(width, height, pixels)` | Tightly packed gray-16 surface |
| `Surface.from_gray_alpha16(width, height, pixels)` | Tightly packed gray+alpha-16 surface |
| `Surface.from_cmyk8(width, height, pixels)` | Tightly packed CMYK-8 surface |
| `Surface.with_color_space(color_space)` | New surface with a different colour space |
| `Surface.with_icc_profile(profile)` | New surface carrying an ICC profile |
| `Surface.width`, `.height`, `.stride` | Extent and row stride in pixels / bytes |
| `Surface.pixels` | Row-major pixel bytes (a copy) |
| `Surface.palette`, `.color_type`, `.color_space`, `.icc_profile` | Layout, colour semantics, palette, profile |
| `Surface.pixels_as(color_type)` | Tightly packed pixel bytes for a colour type |
| `Surface.rgba8_pixels()` ... `.cmyk8_pixels()` | Per-layout packed pixel bytes |
| `Surface.rgba8_at(x, y)`, `.rgba16_at(x, y)` | One pixel as 4 channel values |
| `ColorType` | `Rgba8`, `Rgb8`, `Indexed8`, `Gray8`, `GrayAlpha8`, `Rgba16`, `Rgb16`, `Gray16`, `GrayAlpha16`, `Cmyk8`; `.label`, `.bytes_per_pixel`, `.channels`, `.channel_bits`, `.is_indexed` |
| `ColorSpace` | `Srgb`, `Gray`, `Cmyk`, `Unspecified` |
| `PaletteEntry(red, green, blue, alpha)` | Palette entry with `.red`, `.green`, `.blue`, `.alpha` |
| `IccProfile(data, name=None)`, `IccProfile.named(name, data)` | Embedded ICC profile with `.data`, `.name` |
| `FrameDelay(numerator=0, denominator=1)`, `FrameDelay.ZERO` | Exact rational delay with `.numerator`, `.denominator`, `.as_seconds()`, `.is_zero()` |
| `DisposeOp` | `Keep`, `Background`, `Previous` |
| `BlendOp` | `Source`, `Over` |
| `LoopCount.times(n)`, `LoopCount.Forever` | Loop policy with `.count`, `.is_forever` |
| `Frame(surface)` | Full-canvas frame; builders `.with_offset(x, y)`, `.with_delay(delay)`, `.with_dispose(dispose)`, `.with_blend(blend)` return new frames |
| `Frame.surface`, `.x`, `.y`, `.delay`, `.dispose`, `.blend` | Frame fields |
| `Animation(width, height)` | Empty animation over a canvas |
| `Animation.push_frame(frame)`, `.frame_count()`, `.frames` | Frames in display order |
| `Animation.with_frame`, `.with_loop_count`, `.with_color_space`, `.with_icc_profile`, `.with_poster` | Fluent builders returning the same animation |
| `Animation.width`, `.height`, `.loop_count`, `.color_space`, `.icc_profile`, `.poster` | Framing fields |
| `LossReport` | `.faithful` (alias `.is_faithful`), `.entries` (`LossEntry.code`, `.detail`), `.losses`, `.single(message)`, `str()` |
| `EikopixelError` | Exception raised by the model (subclass of `ValueError`), carrying `.loss` |
| `__version__` | Package version |

## Typing

The package ships PEP 561 type information (`python/eikopixel/py.typed` and
`__init__.pyi`), so mypy and pyright see the full API, including the enum
members and the accepted string spellings.

```sh
mypy --strict your_script.py
```

## Development

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install maturin pytest mypy
maturin develop            # builds the extension into the venv
python -m pytest -q
mypy --strict tests/typecheck_usage.py   # checks the shipped stub

cargo fmt --check
cargo clippy --all-targets -- -D warnings
```

Layout: the Rust extension crate is `src/lib.rs`; `python/eikopixel/` holds
the package `__init__.py`, the type stub `__init__.pyi` and the `py.typed`
marker (maturin's mixed source layout, `python-source = "python"`), and the
compiled extension is placed inside the package at build time.

`eikopixel` is a crates.io dependency in `Cargo.toml`. To pick up a newer
engine release, bump the version there (and refresh `Cargo.lock`).
