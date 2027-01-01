//! Python bindings for `eikopixel`: the Eikogram Pixel Model — the
//! format-free raster super-model.
//!
//! A [`Surface`] is a decoded, format-free pixel surface: the pixel layout
//! (`ColorType`), colour space (`ColorSpace`), palette, embedded ICC profile
//! and row-major pixel buffer of a raster image. Format models (PNG, DIB, ...)
//! project to and from it through the Rust crate's `ToSurface` /
//! `FromSurface` traits; this crate only converts between Python objects and
//! the core's data model.
//!
//! ```python
//! import eikopixel
//!
//! pixels = bytes([255, 0, 0, 255, 0, 255, 0, 255])
//! surface = eikopixel.Surface.from_rgba8(2, 1, pixels)
//! surface.width        # 2
//! surface.height       # 1
//! surface.stride       # 8
//! surface.color_type   # eikopixel.ColorType.Rgba8
//! surface.color_space  # eikopixel.ColorSpace.Srgb
//! surface.rgba8_pixels() # pixels
//! surface.rgba8_at(0, 0) # (255, 0, 0, 255)
//! ```

use std::hash::{Hash, Hasher};

use pyo3::create_exception;
use pyo3::exceptions::{PyOverflowError, PyTypeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyByteArray, PyBytes, PyString};

use ::eikopixel::{
    Animation as CoreAnimation, BlendOp as CoreBlendOp, ColorSpace as CoreColorSpace,
    ColorType as CoreColorType, DisposeOp as CoreDisposeOp, Frame as CoreFrame,
    FrameDelay as CoreFrameDelay, IccProfile as CoreIccProfile, LoopCount as CoreLoopCount,
    LossReport as CoreLossReport, PaletteEntry as CorePaletteEntry, Surface as CoreSurface,
};

// ---------------------------------------------------------------------------
// Errors
// ---------------------------------------------------------------------------

create_exception!(
    eikopixel,
    EikopixelError,
    PyValueError,
    "An error from eikopixel: a surface cannot be built or its pixels cannot be \
     read as the requested colour type. Subclasses ValueError and carries the \
     LossReport in .loss (also .report)."
);

/// A crate `LossReport` as `EikopixelError`, carrying the report in `.loss`
/// (and its `.report` alias).
fn loss_error(py: Python<'_>, report: CoreLossReport) -> PyErr {
    let error = EikopixelError::new_err(report.to_string());
    let value = error.value(py);
    let _ = value.setattr("loss", LossReport::from_core(report.clone()));
    let _ = value.setattr("report", LossReport::from_core(report));
    error
}

// ---------------------------------------------------------------------------
// Argument parsing
// ---------------------------------------------------------------------------

/// Python-style `repr` of a string: single-quoted with escapes.
fn str_repr(value: &str) -> String {
    let mut out = String::from("'");
    for character in value.chars() {
        match character {
            '\\' => out.push_str("\\\\"),
            '\'' => out.push_str("\\'"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            _ => out.push(character),
        }
    }
    out.push('\'');
    out
}

fn int_error(value: &Bound<'_, PyAny>, name: &str) -> PyErr {
    let kind = value
        .get_type()
        .name()
        .map(|name| name.to_string())
        .unwrap_or_else(|_| "object".to_string());
    PyTypeError::new_err(format!("{name} must be an int, got {kind}"))
}

fn unsigned_int(py: Python<'_>, value: &Bound<'_, PyAny>, name: &str, max: u64) -> PyResult<u64> {
    match value.extract::<i64>() {
        Ok(number) => {
            if number < 0 || number as u64 > max {
                Err(PyValueError::new_err(format!(
                    "{name} must be an integer in 0..={max}, got {number}"
                )))
            } else {
                Ok(number as u64)
            }
        }
        Err(error) => {
            if error.is_instance_of::<PyOverflowError>(py) {
                Err(PyValueError::new_err(format!(
                    "{name} must be an integer in 0..={max}"
                )))
            } else {
                Err(int_error(value, name))
            }
        }
    }
}

fn u32_arg(py: Python<'_>, value: &Bound<'_, PyAny>, name: &str) -> PyResult<u32> {
    Ok(unsigned_int(py, value, name, u64::from(u32::MAX))? as u32)
}

fn u8_arg(py: Python<'_>, value: &Bound<'_, PyAny>, name: &str) -> PyResult<u8> {
    Ok(unsigned_int(py, value, name, u64::from(u8::MAX))? as u8)
}

/// Raw bytes from a `bytes`/`bytearray`/buffer-protocol object or a sequence
/// of integers in 0..=255.
fn bytes_arg(py: Python<'_>, value: &Bound<'_, PyAny>, name: &str) -> PyResult<Vec<u8>> {
    if let Ok(bytes) = value.cast::<PyBytes>() {
        return Ok(bytes.as_bytes().to_vec());
    }
    if let Ok(bytearray) = value.cast::<PyByteArray>() {
        return Ok(bytearray.to_vec());
    }
    if value.is_instance_of::<PyString>() {
        return Err(PyTypeError::new_err(format!(
            "{name} must be a bytes-like object or a sequence of integers in 0..=255, not str"
        )));
    }
    let iterator = value.try_iter().map_err(|_| {
        PyTypeError::new_err(format!(
            "{name} must be a bytes-like object or a sequence of integers in 0..=255"
        ))
    })?;
    let mut out = Vec::new();
    for (index, item) in iterator.enumerate() {
        let item = item?;
        let item_name = format!("{name}[{index}]");
        out.push(u8_arg(py, &item, &item_name)?);
    }
    Ok(out)
}

/// A name reduced to its lower-case letters and digits, so that
/// `"gray_alpha16"`, `"gray-alpha-16"`, `"gray+alpha-16"` and `"GrayAlpha16"`
/// all name the same variant.
fn normalized_name(text: &str) -> String {
    text.chars()
        .filter(|character| *character != '_' && *character != '-' && *character != '+')
        .flat_map(char::to_lowercase)
        .collect()
}

// ---------------------------------------------------------------------------
// ColorType — the pixel layout
// ---------------------------------------------------------------------------

/// The pixel layout of a `Surface`'s pixel buffer.
///
/// The 16-bit layouts store every channel as two bytes, most-significant byte
/// first (big-endian).
#[pyclass(name = "ColorType", module = "eikopixel", eq, hash, frozen)]
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum ColorType {
    /// Four 8-bit channels per pixel: red, green, blue, alpha.
    Rgba8,
    /// Three 8-bit channels per pixel: red, green, blue.
    Rgb8,
    /// One 8-bit palette index per pixel into `Surface.palette`.
    Indexed8,
    /// One 8-bit luminance channel per pixel.
    Gray8,
    /// Two 8-bit channels per pixel: luminance, alpha.
    GrayAlpha8,
    /// Four 16-bit channels per pixel, big-endian: red, green, blue, alpha.
    Rgba16,
    /// Three 16-bit channels per pixel, big-endian: red, green, blue.
    Rgb16,
    /// One 16-bit big-endian luminance channel per pixel.
    Gray16,
    /// Two 16-bit channels per pixel, big-endian: luminance, alpha.
    GrayAlpha16,
    /// Four 8-bit channels per pixel: cyan, magenta, yellow, black.
    Cmyk8,
}

impl ColorType {
    fn from_core(color_type: CoreColorType) -> Self {
        match color_type {
            CoreColorType::Rgba8 => Self::Rgba8,
            CoreColorType::Rgb8 => Self::Rgb8,
            CoreColorType::Indexed8 => Self::Indexed8,
            CoreColorType::Gray8 => Self::Gray8,
            CoreColorType::GrayAlpha8 => Self::GrayAlpha8,
            CoreColorType::Rgba16 => Self::Rgba16,
            CoreColorType::Rgb16 => Self::Rgb16,
            CoreColorType::Gray16 => Self::Gray16,
            CoreColorType::GrayAlpha16 => Self::GrayAlpha16,
            CoreColorType::Cmyk8 => Self::Cmyk8,
        }
    }

    fn to_core(self) -> CoreColorType {
        match self {
            Self::Rgba8 => CoreColorType::Rgba8,
            Self::Rgb8 => CoreColorType::Rgb8,
            Self::Indexed8 => CoreColorType::Indexed8,
            Self::Gray8 => CoreColorType::Gray8,
            Self::GrayAlpha8 => CoreColorType::GrayAlpha8,
            Self::Rgba16 => CoreColorType::Rgba16,
            Self::Rgb16 => CoreColorType::Rgb16,
            Self::Gray16 => CoreColorType::Gray16,
            Self::GrayAlpha16 => CoreColorType::GrayAlpha16,
            Self::Cmyk8 => CoreColorType::Cmyk8,
        }
    }

    fn parse_name(text: &str) -> Option<Self> {
        match normalized_name(text).as_str() {
            "rgba8" => Some(Self::Rgba8),
            "rgb8" => Some(Self::Rgb8),
            "indexed8" => Some(Self::Indexed8),
            "gray8" => Some(Self::Gray8),
            "grayalpha8" => Some(Self::GrayAlpha8),
            "rgba16" => Some(Self::Rgba16),
            "rgb16" => Some(Self::Rgb16),
            "gray16" => Some(Self::Gray16),
            "grayalpha16" => Some(Self::GrayAlpha16),
            "cmyk8" => Some(Self::Cmyk8),
            _ => None,
        }
    }
}

#[pymethods]
impl ColorType {
    /// Bytes per pixel in a tightly packed surface of this layout.
    #[getter]
    fn bytes_per_pixel(&self) -> usize {
        self.to_core().bytes_per_pixel()
    }

    /// Bits per channel: 8 or 16.
    #[getter]
    fn channel_bits(&self) -> u8 {
        self.to_core().channel_bits()
    }

    /// Channels per pixel in the packed layout.
    #[getter]
    fn channels(&self) -> usize {
        self.to_core().channels()
    }

    /// Whether pixels are indices into `Surface.palette`.
    #[getter]
    fn is_indexed(&self) -> bool {
        self.to_core().is_indexed()
    }

    /// Short label used in `LossReport` messages (for example `"RGBA-8"`).
    #[getter]
    fn label(&self) -> &'static str {
        self.to_core().label()
    }
}

fn color_type_from_py(value: &Bound<'_, PyAny>) -> PyResult<CoreColorType> {
    if let Ok(color_type) = value.cast::<ColorType>() {
        return Ok(color_type.get().to_core());
    }
    if let Ok(text) = value.extract::<String>() {
        return ColorType::parse_name(&text)
            .map(ColorType::to_core)
            .ok_or_else(|| {
                PyValueError::new_err(format!(
                    "unknown color type {text:?} (expected one of 'rgba8', 'rgb8', 'indexed8', \
                     'gray8', 'gray_alpha8', 'rgba16', 'rgb16', 'gray16', 'gray_alpha16', 'cmyk8')"
                ))
            });
    }
    Err(PyTypeError::new_err(
        "color_type must be a ColorType or a str",
    ))
}

// ---------------------------------------------------------------------------
// ColorSpace — the colour semantics
// ---------------------------------------------------------------------------

/// The colour space of a `Surface`'s pixel values.
#[pyclass(name = "ColorSpace", module = "eikopixel", eq, hash, frozen)]
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum ColorSpace {
    /// Device RGB / sRGB, the default for decoded RGB surfaces.
    Srgb,
    /// Device grayscale (luminance channels only).
    Gray,
    /// Device CMYK (cyan, magenta, yellow, black process inks).
    Cmyk,
    /// Unspecified or device-dependent colour space.
    Unspecified,
}

impl ColorSpace {
    fn from_core(color_space: CoreColorSpace) -> Self {
        match color_space {
            CoreColorSpace::Srgb => Self::Srgb,
            CoreColorSpace::Gray => Self::Gray,
            CoreColorSpace::Cmyk => Self::Cmyk,
            CoreColorSpace::Unspecified => Self::Unspecified,
        }
    }

    fn to_core(self) -> CoreColorSpace {
        match self {
            Self::Srgb => CoreColorSpace::Srgb,
            Self::Gray => CoreColorSpace::Gray,
            Self::Cmyk => CoreColorSpace::Cmyk,
            Self::Unspecified => CoreColorSpace::Unspecified,
        }
    }

    fn parse_name(text: &str) -> Option<Self> {
        match normalized_name(text).as_str() {
            "srgb" => Some(Self::Srgb),
            "gray" => Some(Self::Gray),
            "cmyk" => Some(Self::Cmyk),
            "unspecified" => Some(Self::Unspecified),
            _ => None,
        }
    }
}

fn color_space_from_py(value: &Bound<'_, PyAny>) -> PyResult<CoreColorSpace> {
    if let Ok(color_space) = value.cast::<ColorSpace>() {
        return Ok(color_space.get().to_core());
    }
    if let Ok(text) = value.extract::<String>() {
        return ColorSpace::parse_name(&text)
            .map(ColorSpace::to_core)
            .ok_or_else(|| {
                PyValueError::new_err(format!(
                    "unknown color space {text:?} (expected 'srgb', 'gray', 'cmyk' or 'unspecified')"
                ))
            });
    }
    Err(PyTypeError::new_err(
        "color_space must be a ColorSpace or a str",
    ))
}

// ---------------------------------------------------------------------------
// DisposeOp / BlendOp — the multi-frame framing enums
// ---------------------------------------------------------------------------

/// How the canvas is treated after a frame has been displayed.
#[pyclass(name = "DisposeOp", module = "eikopixel", eq, hash, frozen)]
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum DisposeOp {
    /// Leave the frame's pixels on the canvas.
    Keep,
    /// Clear the frame's rectangle to transparent black before the next frame.
    Background,
    /// Restore the canvas to its state before the frame was drawn.
    Previous,
}

impl DisposeOp {
    fn from_core(dispose: CoreDisposeOp) -> Self {
        match dispose {
            CoreDisposeOp::Keep => Self::Keep,
            CoreDisposeOp::Background => Self::Background,
            CoreDisposeOp::Previous => Self::Previous,
        }
    }

    fn to_core(self) -> CoreDisposeOp {
        match self {
            Self::Keep => CoreDisposeOp::Keep,
            Self::Background => CoreDisposeOp::Background,
            Self::Previous => CoreDisposeOp::Previous,
        }
    }

    fn parse_name(text: &str) -> Option<Self> {
        match normalized_name(text).as_str() {
            "keep" => Some(Self::Keep),
            "background" => Some(Self::Background),
            "previous" => Some(Self::Previous),
            _ => None,
        }
    }
}

fn dispose_op_from_py(value: &Bound<'_, PyAny>) -> PyResult<CoreDisposeOp> {
    if let Ok(dispose) = value.cast::<DisposeOp>() {
        return Ok(dispose.get().to_core());
    }
    if let Ok(text) = value.extract::<String>() {
        return DisposeOp::parse_name(&text)
            .map(DisposeOp::to_core)
            .ok_or_else(|| {
                PyValueError::new_err(format!(
                    "unknown dispose operation {text:?} (expected 'keep', 'background' or 'previous')"
                ))
            });
    }
    Err(PyTypeError::new_err("dispose must be a DisposeOp or a str"))
}

/// How a frame's pixels are combined with the canvas.
#[pyclass(name = "BlendOp", module = "eikopixel", eq, hash, frozen)]
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum BlendOp {
    /// Replace the canvas pixels with the frame's pixels.
    Source,
    /// Composite the frame over the canvas (source-over).
    Over,
}

impl BlendOp {
    fn from_core(blend: CoreBlendOp) -> Self {
        match blend {
            CoreBlendOp::Source => Self::Source,
            CoreBlendOp::Over => Self::Over,
        }
    }

    fn to_core(self) -> CoreBlendOp {
        match self {
            Self::Source => CoreBlendOp::Source,
            Self::Over => CoreBlendOp::Over,
        }
    }

    fn parse_name(text: &str) -> Option<Self> {
        match normalized_name(text).as_str() {
            "source" => Some(Self::Source),
            "over" => Some(Self::Over),
            _ => None,
        }
    }
}

fn blend_op_from_py(value: &Bound<'_, PyAny>) -> PyResult<CoreBlendOp> {
    if let Ok(blend) = value.cast::<BlendOp>() {
        return Ok(blend.get().to_core());
    }
    if let Ok(text) = value.extract::<String>() {
        return BlendOp::parse_name(&text)
            .map(BlendOp::to_core)
            .ok_or_else(|| {
                PyValueError::new_err(format!(
                    "unknown blend operation {text:?} (expected 'source' or 'over')"
                ))
            });
    }
    Err(PyTypeError::new_err("blend must be a BlendOp or a str"))
}

// ---------------------------------------------------------------------------
// PaletteEntry
// ---------------------------------------------------------------------------

/// A palette entry, stored in channel order.
#[pyclass(name = "PaletteEntry", module = "eikopixel", eq, hash, frozen)]
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct PaletteEntry {
    red: u8,
    green: u8,
    blue: u8,
    alpha: u8,
}

impl PaletteEntry {
    fn from_core(entry: CorePaletteEntry) -> Self {
        Self {
            red: entry.red,
            green: entry.green,
            blue: entry.blue,
            alpha: entry.alpha,
        }
    }

    fn to_core(self) -> CorePaletteEntry {
        CorePaletteEntry {
            red: self.red,
            green: self.green,
            blue: self.blue,
            alpha: self.alpha,
        }
    }
}

#[pymethods]
impl PaletteEntry {
    /// `PaletteEntry(red, green, blue, alpha)` — each channel 0..=255.
    #[new]
    #[pyo3(signature = (red, green, blue, alpha))]
    fn new(
        py: Python<'_>,
        red: &Bound<'_, PyAny>,
        green: &Bound<'_, PyAny>,
        blue: &Bound<'_, PyAny>,
        alpha: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        Ok(Self {
            red: u8_arg(py, red, "red")?,
            green: u8_arg(py, green, "green")?,
            blue: u8_arg(py, blue, "blue")?,
            alpha: u8_arg(py, alpha, "alpha")?,
        })
    }

    /// The red channel (0..=255).
    #[getter]
    fn red(&self) -> u8 {
        self.red
    }

    /// The green channel (0..=255).
    #[getter]
    fn green(&self) -> u8 {
        self.green
    }

    /// The blue channel (0..=255).
    #[getter]
    fn blue(&self) -> u8 {
        self.blue
    }

    /// The alpha channel (0..=255).
    #[getter]
    fn alpha(&self) -> u8 {
        self.alpha
    }

    fn __repr__(&self) -> String {
        format!(
            "PaletteEntry(red={}, green={}, blue={}, alpha={})",
            self.red, self.green, self.blue, self.alpha
        )
    }
}

fn palette_entry_from_sequence(
    py: Python<'_>,
    value: &Bound<'_, PyAny>,
    index: usize,
) -> PyResult<CorePaletteEntry> {
    let expected = format!(
        "palette[{index}] must be a PaletteEntry or a sequence of 4 integers \
         (red, green, blue, alpha)"
    );
    if value.is_instance_of::<PyString>() {
        return Err(PyTypeError::new_err(expected));
    }
    let iterator = value
        .try_iter()
        .map_err(|_| PyTypeError::new_err(expected.clone()))?;
    let mut components = Vec::new();
    for item in iterator {
        components.push(item?);
    }
    if components.len() != 4 {
        return Err(PyValueError::new_err(format!(
            "palette[{index}] must have 4 components (red, green, blue, alpha), got {}",
            components.len()
        )));
    }
    Ok(CorePaletteEntry {
        red: u8_arg(py, &components[0], &format!("palette[{index}].red"))?,
        green: u8_arg(py, &components[1], &format!("palette[{index}].green"))?,
        blue: u8_arg(py, &components[2], &format!("palette[{index}].blue"))?,
        alpha: u8_arg(py, &components[3], &format!("palette[{index}].alpha"))?,
    })
}

fn palette_from_py(py: Python<'_>, value: &Bound<'_, PyAny>) -> PyResult<Vec<CorePaletteEntry>> {
    let expected = "palette must be a sequence of PaletteEntry or 4-integer \
                    (red, green, blue, alpha) sequences";
    if value.is_instance_of::<PyString>() {
        return Err(PyTypeError::new_err(expected));
    }
    let iterator = value
        .try_iter()
        .map_err(|_| PyTypeError::new_err(expected))?;
    let mut palette = Vec::new();
    for (index, item) in iterator.enumerate() {
        let item = item?;
        if let Ok(entry) = item.cast::<PaletteEntry>() {
            palette.push(entry.get().to_core());
        } else {
            palette.push(palette_entry_from_sequence(py, &item, index)?);
        }
    }
    Ok(palette)
}

// ---------------------------------------------------------------------------
// IccProfile
// ---------------------------------------------------------------------------

/// An embedded ICC colour profile.
#[pyclass(name = "IccProfile", module = "eikopixel", eq, hash, frozen)]
#[derive(Clone, PartialEq, Eq)]
pub struct IccProfile {
    inner: CoreIccProfile,
}

impl Hash for IccProfile {
    fn hash<H: Hasher>(&self, state: &mut H) {
        self.inner.data.hash(state);
        self.inner.name.hash(state);
    }
}

#[pymethods]
impl IccProfile {
    /// `IccProfile(data, name=None)` — raw ICC profile bytes (starting with
    /// the 128-byte profile header) and an optional carried name.
    #[new]
    #[pyo3(signature = (data, name = None))]
    fn new(py: Python<'_>, data: &Bound<'_, PyAny>, name: Option<&str>) -> PyResult<Self> {
        Ok(Self {
            inner: CoreIccProfile {
                data: bytes_arg(py, data, "data")?,
                name: name.map(str::to_string),
            },
        })
    }

    /// `IccProfile.named(name, data)` — a profile with a carried name.
    #[staticmethod]
    #[pyo3(signature = (name, data))]
    fn named(py: Python<'_>, name: &str, data: &Bound<'_, PyAny>) -> PyResult<Self> {
        let data = bytes_arg(py, data, "data")?;
        Ok(Self {
            inner: CoreIccProfile::named(name, data),
        })
    }

    /// The raw ICC profile bytes.
    #[getter]
    fn data<'py>(&self, py: Python<'py>) -> Bound<'py, PyBytes> {
        PyBytes::new(py, &self.inner.data)
    }

    /// The carried profile name, if any.
    #[getter]
    fn name(&self) -> Option<&str> {
        self.inner.name.as_deref()
    }

    fn __repr__(&self) -> String {
        match &self.inner.name {
            Some(name) => format!(
                "IccProfile(name={}, data={} bytes)",
                str_repr(name),
                self.inner.data.len()
            ),
            None => format!("IccProfile(data={} bytes)", self.inner.data.len()),
        }
    }
}

// ---------------------------------------------------------------------------
// Surface — the format-free raster surface
// ---------------------------------------------------------------------------

/// A decoded, format-free pixel surface.
///
/// Build one with the `Surface.from_*` constructors; instances are immutable.
/// `with_color_space` and `with_icc_profile` return a new `Surface` (matching
/// the Rust crate's by-value builder methods) and leave the original unchanged.
#[pyclass(name = "Surface", module = "eikopixel", eq, hash, frozen)]
#[derive(Clone, PartialEq, Eq)]
pub struct Surface {
    pub(crate) inner: CoreSurface,
}

impl Hash for Surface {
    fn hash<H: Hasher>(&self, state: &mut H) {
        hash_surface(&self.inner, state);
    }
}

fn hash_surface<H: Hasher>(surface: &CoreSurface, state: &mut H) {
    surface.width.hash(state);
    surface.height.hash(state);
    surface.stride.hash(state);
    surface.pixels.hash(state);
    surface.palette.len().hash(state);
    for entry in &surface.palette {
        entry.red.hash(state);
        entry.green.hash(state);
        entry.blue.hash(state);
        entry.alpha.hash(state);
    }
    (surface.color_type as u8).hash(state);
    (surface.color_space as u8).hash(state);
    match &surface.icc_profile {
        Some(profile) => {
            1u8.hash(state);
            profile.data.hash(state);
            profile.name.hash(state);
        }
        None => 0u8.hash(state),
    }
}

fn packed_arguments(
    py: Python<'_>,
    width: &Bound<'_, PyAny>,
    height: &Bound<'_, PyAny>,
    pixels: &Bound<'_, PyAny>,
) -> PyResult<(u32, u32, Vec<u8>)> {
    Ok((
        u32_arg(py, width, "width")?,
        u32_arg(py, height, "height")?,
        bytes_arg(py, pixels, "pixels")?,
    ))
}

fn surface_from_result(
    py: Python<'_>,
    result: Result<CoreSurface, CoreLossReport>,
) -> PyResult<Surface> {
    match result {
        Ok(inner) => Ok(Surface { inner }),
        Err(report) => Err(loss_error(py, report)),
    }
}

fn pixels_bytes<'py>(
    py: Python<'py>,
    result: Result<&[u8], CoreLossReport>,
) -> PyResult<Bound<'py, PyBytes>> {
    match result {
        Ok(pixels) => Ok(PyBytes::new(py, pixels)),
        Err(report) => Err(loss_error(py, report)),
    }
}

#[pymethods]
impl Surface {
    /// Build a tightly packed RGBA-8 surface (`color_space` `ColorSpace.Srgb`).
    ///
    /// Raises `EikopixelError` (carrying the `LossReport` in `.loss`) when
    /// `pixels` is not `width * height * 4` bytes.
    #[staticmethod]
    #[pyo3(signature = (width, height, pixels))]
    fn from_rgba8(
        py: Python<'_>,
        width: &Bound<'_, PyAny>,
        height: &Bound<'_, PyAny>,
        pixels: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let (width, height, pixels) = packed_arguments(py, width, height, pixels)?;
        surface_from_result(py, CoreSurface::from_rgba8(width, height, pixels))
    }

    /// Build a tightly packed RGB-8 surface (`color_space` `ColorSpace.Srgb`).
    #[staticmethod]
    #[pyo3(signature = (width, height, pixels))]
    fn from_rgb8(
        py: Python<'_>,
        width: &Bound<'_, PyAny>,
        height: &Bound<'_, PyAny>,
        pixels: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let (width, height, pixels) = packed_arguments(py, width, height, pixels)?;
        surface_from_result(py, CoreSurface::from_rgb8(width, height, pixels))
    }

    /// Build a tightly packed indexed-8 surface with its palette.
    ///
    /// `palette` is a sequence of `PaletteEntry` objects (or 4-integer
    /// `(red, green, blue, alpha)` sequences).
    #[staticmethod]
    #[pyo3(signature = (width, height, pixels, palette))]
    fn from_indexed8(
        py: Python<'_>,
        width: &Bound<'_, PyAny>,
        height: &Bound<'_, PyAny>,
        pixels: &Bound<'_, PyAny>,
        palette: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let (width, height, pixels) = packed_arguments(py, width, height, pixels)?;
        let palette = palette_from_py(py, palette)?;
        surface_from_result(
            py,
            CoreSurface::from_indexed8(width, height, pixels, palette),
        )
    }

    /// Build a tightly packed gray-8 surface (`color_space` `ColorSpace.Gray`).
    #[staticmethod]
    #[pyo3(signature = (width, height, pixels))]
    fn from_gray8(
        py: Python<'_>,
        width: &Bound<'_, PyAny>,
        height: &Bound<'_, PyAny>,
        pixels: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let (width, height, pixels) = packed_arguments(py, width, height, pixels)?;
        surface_from_result(py, CoreSurface::from_gray8(width, height, pixels))
    }

    /// Build a tightly packed gray+alpha-8 surface (`ColorSpace.Gray`).
    #[staticmethod]
    #[pyo3(signature = (width, height, pixels))]
    fn from_gray_alpha8(
        py: Python<'_>,
        width: &Bound<'_, PyAny>,
        height: &Bound<'_, PyAny>,
        pixels: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let (width, height, pixels) = packed_arguments(py, width, height, pixels)?;
        surface_from_result(py, CoreSurface::from_gray_alpha8(width, height, pixels))
    }

    /// Build a tightly packed RGBA-16 surface (channels big-endian;
    /// `ColorSpace.Srgb`).
    #[staticmethod]
    #[pyo3(signature = (width, height, pixels))]
    fn from_rgba16(
        py: Python<'_>,
        width: &Bound<'_, PyAny>,
        height: &Bound<'_, PyAny>,
        pixels: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let (width, height, pixels) = packed_arguments(py, width, height, pixels)?;
        surface_from_result(py, CoreSurface::from_rgba16(width, height, pixels))
    }

    /// Build a tightly packed RGB-16 surface (channels big-endian;
    /// `ColorSpace.Srgb`).
    #[staticmethod]
    #[pyo3(signature = (width, height, pixels))]
    fn from_rgb16(
        py: Python<'_>,
        width: &Bound<'_, PyAny>,
        height: &Bound<'_, PyAny>,
        pixels: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let (width, height, pixels) = packed_arguments(py, width, height, pixels)?;
        surface_from_result(py, CoreSurface::from_rgb16(width, height, pixels))
    }

    /// Build a tightly packed gray-16 surface (channel big-endian;
    /// `ColorSpace.Gray`).
    #[staticmethod]
    #[pyo3(signature = (width, height, pixels))]
    fn from_gray16(
        py: Python<'_>,
        width: &Bound<'_, PyAny>,
        height: &Bound<'_, PyAny>,
        pixels: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let (width, height, pixels) = packed_arguments(py, width, height, pixels)?;
        surface_from_result(py, CoreSurface::from_gray16(width, height, pixels))
    }

    /// Build a tightly packed gray+alpha-16 surface (channels big-endian;
    /// `ColorSpace.Gray`).
    #[staticmethod]
    #[pyo3(signature = (width, height, pixels))]
    fn from_gray_alpha16(
        py: Python<'_>,
        width: &Bound<'_, PyAny>,
        height: &Bound<'_, PyAny>,
        pixels: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let (width, height, pixels) = packed_arguments(py, width, height, pixels)?;
        surface_from_result(py, CoreSurface::from_gray_alpha16(width, height, pixels))
    }

    /// Build a tightly packed CMYK-8 surface (`color_space` `ColorSpace.Cmyk`).
    #[staticmethod]
    #[pyo3(signature = (width, height, pixels))]
    fn from_cmyk8(
        py: Python<'_>,
        width: &Bound<'_, PyAny>,
        height: &Bound<'_, PyAny>,
        pixels: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let (width, height, pixels) = packed_arguments(py, width, height, pixels)?;
        surface_from_result(py, CoreSurface::from_cmyk8(width, height, pixels))
    }

    /// Return a copy of this surface with a different colour space, keeping
    /// the pixel layout. This surface is unchanged (the Rust builder consumes
    /// and returns a `Surface`).
    ///
    /// `color_space` is a `ColorSpace` or a name such as `"srgb"`, `"gray"`,
    /// `"cmyk"` or `"unspecified"` (case-insensitive).
    #[pyo3(signature = (color_space))]
    fn with_color_space(&self, color_space: &Bound<'_, PyAny>) -> PyResult<Self> {
        let color_space = color_space_from_py(color_space)?;
        Ok(Self {
            inner: self.inner.clone().with_color_space(color_space),
        })
    }

    /// Return a copy of this surface carrying `profile`. This surface is
    /// unchanged.
    #[pyo3(signature = (profile))]
    fn with_icc_profile(&self, profile: PyRef<'_, IccProfile>) -> Self {
        Self {
            inner: self.inner.clone().with_icc_profile(profile.inner.clone()),
        }
    }

    /// Surface width in pixels.
    #[getter]
    fn width(&self) -> u32 {
        self.inner.width
    }

    /// Surface height in pixels.
    #[getter]
    fn height(&self) -> u32 {
        self.inner.height
    }

    /// Bytes between the starts of consecutive rows in `pixels`.
    #[getter]
    fn stride(&self) -> usize {
        self.inner.stride
    }

    /// The row-major pixel data as `bytes` (a copy).
    #[getter]
    fn pixels<'py>(&self, py: Python<'py>) -> Bound<'py, PyBytes> {
        PyBytes::new(py, &self.inner.pixels)
    }

    /// The palette entries (empty unless `color_type` is `ColorType.Indexed8`).
    #[getter]
    fn palette(&self) -> Vec<PaletteEntry> {
        self.inner
            .palette
            .iter()
            .map(|entry| PaletteEntry::from_core(*entry))
            .collect()
    }

    /// The pixel layout.
    #[getter]
    fn color_type(&self) -> ColorType {
        ColorType::from_core(self.inner.color_type)
    }

    /// The colour space.
    #[getter]
    fn color_space(&self) -> ColorSpace {
        ColorSpace::from_core(self.inner.color_space)
    }

    /// The embedded ICC colour profile, if any.
    #[getter]
    fn icc_profile(&self) -> Option<IccProfile> {
        self.inner
            .icc_profile
            .clone()
            .map(|inner| IccProfile { inner })
    }

    /// The tightly packed pixel bytes, if this surface has exactly
    /// `color_type`.
    ///
    /// `color_type` is a `ColorType` or a name such as `"rgba8"` or
    /// `"gray_alpha16"` (case-insensitive).
    #[pyo3(signature = (color_type))]
    fn pixels_as<'py>(
        &self,
        py: Python<'py>,
        color_type: &Bound<'_, PyAny>,
    ) -> PyResult<Bound<'py, PyBytes>> {
        let color_type = color_type_from_py(color_type)?;
        pixels_bytes(py, self.inner.pixels_as(color_type))
    }

    /// The tightly packed RGBA-8 pixel bytes, if this surface is RGBA-8.
    fn rgba8_pixels<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
        pixels_bytes(py, self.inner.rgba8_pixels())
    }

    /// The tightly packed RGB-8 pixel bytes, if this surface is RGB-8.
    fn rgb8_pixels<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
        pixels_bytes(py, self.inner.rgb8_pixels())
    }

    /// The tightly packed index bytes, if this surface is indexed-8.
    fn indexed8_pixels<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
        pixels_bytes(py, self.inner.indexed8_pixels())
    }

    /// The tightly packed gray-8 pixel bytes, if this surface is gray-8.
    fn gray8_pixels<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
        pixels_bytes(py, self.inner.gray8_pixels())
    }

    /// The tightly packed gray+alpha-8 pixel bytes, if this surface is
    /// gray+alpha-8.
    fn gray_alpha8_pixels<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
        pixels_bytes(py, self.inner.gray_alpha8_pixels())
    }

    /// The tightly packed RGBA-16 pixel bytes (big-endian), if this surface is
    /// RGBA-16.
    fn rgba16_pixels<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
        pixels_bytes(py, self.inner.rgba16_pixels())
    }

    /// The tightly packed RGB-16 pixel bytes (big-endian), if this surface is
    /// RGB-16.
    fn rgb16_pixels<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
        pixels_bytes(py, self.inner.rgb16_pixels())
    }

    /// The tightly packed gray-16 pixel bytes (big-endian), if this surface is
    /// gray-16.
    fn gray16_pixels<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
        pixels_bytes(py, self.inner.gray16_pixels())
    }

    /// The tightly packed gray+alpha-16 pixel bytes (big-endian), if this
    /// surface is gray+alpha-16.
    fn gray_alpha16_pixels<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
        pixels_bytes(py, self.inner.gray_alpha16_pixels())
    }

    /// The tightly packed CMYK-8 pixel bytes, if this surface is CMYK-8.
    fn cmyk8_pixels<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
        pixels_bytes(py, self.inner.cmyk8_pixels())
    }

    /// The pixel at `(x, y)` as four RGBA-8 channels, if this surface is RGBA-8.
    #[pyo3(signature = (x, y))]
    fn rgba8_at(
        &self,
        py: Python<'_>,
        x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
    ) -> PyResult<(u8, u8, u8, u8)> {
        let x = u32_arg(py, x, "x")?;
        let y = u32_arg(py, y, "y")?;
        let pixel = self
            .inner
            .rgba8_at(x, y)
            .map_err(|report| loss_error(py, report))?;
        Ok((pixel[0], pixel[1], pixel[2], pixel[3]))
    }

    /// The pixel at `(x, y)` as four RGBA-16 channels (big-endian in the
    /// buffer), if this surface is RGBA-16.
    #[pyo3(signature = (x, y))]
    fn rgba16_at(
        &self,
        py: Python<'_>,
        x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
    ) -> PyResult<(u16, u16, u16, u16)> {
        let x = u32_arg(py, x, "x")?;
        let y = u32_arg(py, y, "y")?;
        let pixel = self
            .inner
            .rgba16_at(x, y)
            .map_err(|report| loss_error(py, report))?;
        Ok((pixel[0], pixel[1], pixel[2], pixel[3]))
    }

    fn __repr__(&self) -> String {
        format!(
            "Surface(width={}, height={}, stride={}, color_type=ColorType.{:?}, \
             color_space=ColorSpace.{:?}, pixels={}, palette={}, icc_profile={})",
            self.inner.width,
            self.inner.height,
            self.inner.stride,
            self.inner.color_type,
            self.inner.color_space,
            self.inner.pixels.len(),
            self.inner.palette.len(),
            self.inner.icc_profile.is_some()
        )
    }
}

// ---------------------------------------------------------------------------
// FrameDelay
// ---------------------------------------------------------------------------

/// The display delay of a `Frame`, as an exact rational number of seconds.
#[pyclass(name = "FrameDelay", module = "eikopixel", eq, hash, frozen)]
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct FrameDelay {
    numerator: u32,
    denominator: u32,
}

impl FrameDelay {
    fn from_core(delay: CoreFrameDelay) -> Self {
        Self {
            numerator: delay.numerator,
            denominator: delay.denominator,
        }
    }

    fn to_core(self) -> CoreFrameDelay {
        CoreFrameDelay::new(self.numerator, self.denominator)
    }
}

#[pymethods]
impl FrameDelay {
    /// `FrameDelay(numerator=0, denominator=1)` — a delay of
    /// `numerator / denominator` seconds. A zero denominator is normalized to
    /// one; `FrameDelay()` is no delay.
    #[new]
    #[pyo3(signature = (numerator = None, denominator = None))]
    fn new(
        py: Python<'_>,
        numerator: Option<&Bound<'_, PyAny>>,
        denominator: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<Self> {
        let numerator = match numerator {
            Some(value) => u32_arg(py, value, "numerator")?,
            None => 0,
        };
        let denominator = match denominator {
            Some(value) => u32_arg(py, value, "denominator")?,
            None => 1,
        };
        Ok(Self::from_core(CoreFrameDelay::new(numerator, denominator)))
    }

    /// No delay (`0/1`).
    #[classattr]
    #[allow(non_snake_case)]
    fn ZERO() -> Self {
        Self {
            numerator: 0,
            denominator: 1,
        }
    }

    /// Numerator of the delay fraction, in seconds.
    #[getter]
    fn numerator(&self) -> u32 {
        self.numerator
    }

    /// Denominator of the delay fraction.
    #[getter]
    fn denominator(&self) -> u32 {
        self.denominator
    }

    /// The delay in seconds.
    fn as_seconds(&self) -> f64 {
        self.to_core().as_seconds()
    }

    /// Whether the delay is zero.
    fn is_zero(&self) -> bool {
        self.to_core().is_zero()
    }

    fn __repr__(&self) -> String {
        format!(
            "FrameDelay(numerator={}, denominator={})",
            self.numerator, self.denominator
        )
    }
}

// ---------------------------------------------------------------------------
// LoopCount
// ---------------------------------------------------------------------------

/// How often a multi-frame sequence plays.
#[pyclass(name = "LoopCount", module = "eikopixel", eq, hash, frozen)]
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct LoopCount {
    times: Option<u32>,
}

impl LoopCount {
    fn from_core(loop_count: CoreLoopCount) -> Self {
        match loop_count {
            CoreLoopCount::Times(count) => Self { times: Some(count) },
            CoreLoopCount::Forever => Self { times: None },
        }
    }

    fn to_core(self) -> CoreLoopCount {
        match self.times {
            Some(count) => CoreLoopCount::Times(count),
            None => CoreLoopCount::Forever,
        }
    }
}

#[pymethods]
impl LoopCount {
    /// `LoopCount.times(count)` — play the sequence `count` times
    /// (`LoopCount.times(1)` plays once).
    #[staticmethod]
    #[pyo3(signature = (count))]
    fn times(py: Python<'_>, count: &Bound<'_, PyAny>) -> PyResult<Self> {
        Ok(Self {
            times: Some(u32_arg(py, count, "count")?),
        })
    }

    /// Repeat the sequence indefinitely.
    #[classattr]
    #[allow(non_snake_case)]
    fn Forever() -> Self {
        Self { times: None }
    }

    /// Whether the sequence repeats indefinitely.
    #[getter]
    fn is_forever(&self) -> bool {
        self.times.is_none()
    }

    /// The number of plays, or `None` for `LoopCount.Forever`.
    #[getter]
    fn count(&self) -> Option<u32> {
        self.times
    }

    fn __repr__(&self) -> String {
        match self.times {
            Some(count) => format!("LoopCount.times({count})"),
            None => "LoopCount.Forever".to_string(),
        }
    }
}

// ---------------------------------------------------------------------------
// Frame
// ---------------------------------------------------------------------------

/// One frame of a multi-frame raster.
///
/// `Frame(surface)` is a full-canvas frame at the origin with no delay,
/// keeping its pixels and replacing the canvas (`DisposeOp.Keep`,
/// `BlendOp.Source`). The `with_*` methods return a new `Frame`, matching the
/// Rust crate's by-value builder methods.
#[pyclass(name = "Frame", module = "eikopixel", eq, hash, frozen)]
#[derive(Clone, PartialEq, Eq)]
pub struct Frame {
    inner: CoreFrame,
}

impl Hash for Frame {
    fn hash<H: Hasher>(&self, state: &mut H) {
        hash_surface(&self.inner.surface, state);
        self.inner.x.hash(state);
        self.inner.y.hash(state);
        self.inner.delay.numerator.hash(state);
        self.inner.delay.denominator.hash(state);
        (self.inner.dispose as u8).hash(state);
        (self.inner.blend as u8).hash(state);
    }
}

#[pymethods]
impl Frame {
    /// A full-canvas frame at the origin with no delay, keeping its pixels
    /// and replacing the canvas.
    #[new]
    #[pyo3(signature = (surface))]
    fn new(surface: PyRef<'_, Surface>) -> Self {
        Self {
            inner: CoreFrame::new(surface.inner.clone()),
        }
    }

    /// Return a copy of this frame placed at `(x, y)` on the canvas.
    #[pyo3(signature = (x, y))]
    fn with_offset(
        &self,
        py: Python<'_>,
        x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let x = u32_arg(py, x, "x")?;
        let y = u32_arg(py, y, "y")?;
        Ok(Self {
            inner: self.inner.clone().with_offset(x, y),
        })
    }

    /// Return a copy of this frame with the display delay after it.
    #[pyo3(signature = (delay))]
    fn with_delay(&self, delay: PyRef<'_, FrameDelay>) -> Self {
        Self {
            inner: self.inner.clone().with_delay(delay.to_core()),
        }
    }

    /// Return a copy of this frame with the disposal operation.
    ///
    /// `dispose` is a `DisposeOp` or a name such as `"keep"`,
    /// `"background"` or `"previous"` (case-insensitive).
    #[pyo3(signature = (dispose))]
    fn with_dispose(&self, dispose: &Bound<'_, PyAny>) -> PyResult<Self> {
        let dispose = dispose_op_from_py(dispose)?;
        Ok(Self {
            inner: self.inner.clone().with_dispose(dispose),
        })
    }

    /// Return a copy of this frame with the blend operation.
    ///
    /// `blend` is a `BlendOp` or a name such as `"source"` or `"over"`
    /// (case-insensitive).
    #[pyo3(signature = (blend))]
    fn with_blend(&self, blend: &Bound<'_, PyAny>) -> PyResult<Self> {
        let blend = blend_op_from_py(blend)?;
        Ok(Self {
            inner: self.inner.clone().with_blend(blend),
        })
    }

    /// The frame's decoded pixels.
    #[getter]
    fn surface(&self) -> Surface {
        Surface {
            inner: self.inner.surface.clone(),
        }
    }

    /// Canvas position of the frame's top-left corner, in pixels.
    #[getter]
    fn x(&self) -> u32 {
        self.inner.x
    }

    /// Canvas position of the frame's top-left corner, in pixels.
    #[getter]
    fn y(&self) -> u32 {
        self.inner.y
    }

    /// Display delay after this frame.
    #[getter]
    fn delay(&self) -> FrameDelay {
        FrameDelay::from_core(self.inner.delay)
    }

    /// How the canvas is treated after this frame is displayed.
    #[getter]
    fn dispose(&self) -> DisposeOp {
        DisposeOp::from_core(self.inner.dispose)
    }

    /// How this frame's pixels are combined with the canvas.
    #[getter]
    fn blend(&self) -> BlendOp {
        BlendOp::from_core(self.inner.blend)
    }

    fn __repr__(&self) -> String {
        format!(
            "Frame(x={}, y={}, width={}, height={}, delay=FrameDelay(numerator={}, \
             denominator={}), dispose=DisposeOp.{:?}, blend=BlendOp.{:?})",
            self.inner.x,
            self.inner.y,
            self.inner.surface.width,
            self.inner.surface.height,
            self.inner.delay.numerator,
            self.inner.delay.denominator,
            self.inner.dispose,
            self.inner.blend
        )
    }
}

// ---------------------------------------------------------------------------
// Animation
// ---------------------------------------------------------------------------

/// A format-free multi-frame raster: an ordered run of `Frame`s composited
/// onto a shared canvas.
///
/// An `Animation` is mutable: `push_frame` appends to it. The `with_*`
/// builder methods set a field and return the same animation, for chaining.
#[pyclass(name = "Animation", module = "eikopixel")]
#[derive(Clone)]
pub struct Animation {
    inner: CoreAnimation,
}

#[pymethods]
impl Animation {
    /// An empty animation over a `width` x `height` canvas that plays once
    /// (`LoopCount.times(1)`, `ColorSpace.Srgb`, no ICC profile, no poster).
    #[new]
    #[pyo3(signature = (width, height))]
    fn new(py: Python<'_>, width: &Bound<'_, PyAny>, height: &Bound<'_, PyAny>) -> PyResult<Self> {
        let width = u32_arg(py, width, "width")?;
        let height = u32_arg(py, height, "height")?;
        Ok(Self {
            inner: CoreAnimation::new(width, height),
        })
    }

    /// Append a frame.
    #[pyo3(signature = (frame))]
    fn push_frame(&mut self, frame: PyRef<'_, Frame>) {
        self.inner.push_frame(frame.inner.clone());
    }

    /// The number of frames.
    fn frame_count(&self) -> usize {
        self.inner.frame_count()
    }

    /// Set how often the sequence plays; returns this animation.
    #[pyo3(signature = (loop_count))]
    fn with_loop_count<'py>(
        mut slf: PyRefMut<'py, Self>,
        loop_count: PyRef<'_, LoopCount>,
    ) -> PyRefMut<'py, Self> {
        slf.inner.loop_count = loop_count.to_core();
        slf
    }

    /// Append a frame; returns this animation.
    #[pyo3(signature = (frame))]
    fn with_frame<'py>(
        mut slf: PyRefMut<'py, Self>,
        frame: PyRef<'_, Frame>,
    ) -> PyRefMut<'py, Self> {
        slf.inner.push_frame(frame.inner.clone());
        slf
    }

    /// Set the colour space shared by the frames; returns this animation.
    ///
    /// `color_space` is a `ColorSpace` or a name such as `"srgb"`, `"gray"`,
    /// `"cmyk"` or `"unspecified"` (case-insensitive).
    #[pyo3(signature = (color_space))]
    fn with_color_space<'py>(
        mut slf: PyRefMut<'py, Self>,
        color_space: &Bound<'_, PyAny>,
    ) -> PyResult<PyRefMut<'py, Self>> {
        let color_space = color_space_from_py(color_space)?;
        slf.inner.color_space = color_space;
        Ok(slf)
    }

    /// Attach an ICC colour profile shared by the frames; returns this
    /// animation.
    #[pyo3(signature = (profile))]
    fn with_icc_profile<'py>(
        mut slf: PyRefMut<'py, Self>,
        profile: PyRef<'_, IccProfile>,
    ) -> PyRefMut<'py, Self> {
        slf.inner.icc_profile = Some(profile.inner.clone());
        slf
    }

    /// Set the still image for decoders that do not play the sequence;
    /// returns this animation.
    #[pyo3(signature = (poster))]
    fn with_poster<'py>(
        mut slf: PyRefMut<'py, Self>,
        poster: PyRef<'_, Surface>,
    ) -> PyRefMut<'py, Self> {
        slf.inner.poster = Some(poster.inner.clone());
        slf
    }

    /// Canvas width in pixels.
    #[getter]
    fn width(&self) -> u32 {
        self.inner.width
    }

    /// Canvas height in pixels.
    #[getter]
    fn height(&self) -> u32 {
        self.inner.height
    }

    /// The frames in display order (a fresh list on every access).
    #[getter]
    fn frames(&self) -> Vec<Frame> {
        self.inner
            .frames
            .iter()
            .map(|frame| Frame {
                inner: frame.clone(),
            })
            .collect()
    }

    /// How often the sequence plays.
    #[getter]
    fn loop_count(&self) -> LoopCount {
        LoopCount::from_core(self.inner.loop_count)
    }

    /// The colour space shared by the frames.
    #[getter]
    fn color_space(&self) -> ColorSpace {
        ColorSpace::from_core(self.inner.color_space)
    }

    /// The embedded ICC colour profile shared by the frames, if any.
    #[getter]
    fn icc_profile(&self) -> Option<IccProfile> {
        self.inner
            .icc_profile
            .clone()
            .map(|inner| IccProfile { inner })
    }

    /// The still image for decoders that do not play the sequence, if any.
    #[getter]
    fn poster(&self) -> Option<Surface> {
        self.inner.poster.clone().map(|inner| Surface { inner })
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> PyResult<bool> {
        match other.extract::<PyRef<'_, Animation>>() {
            Ok(other) => Ok(self.inner == other.inner),
            Err(_) => Ok(false),
        }
    }

    fn __repr__(&self) -> String {
        let loop_count = match self.inner.loop_count {
            CoreLoopCount::Times(count) => format!("LoopCount.times({count})"),
            CoreLoopCount::Forever => "LoopCount.Forever".to_string(),
        };
        format!(
            "Animation(width={}, height={}, frames={}, loop_count={loop_count})",
            self.inner.width,
            self.inner.height,
            self.inner.frames.len()
        )
    }
}

// ---------------------------------------------------------------------------
// LossReport / LossEntry
// ---------------------------------------------------------------------------

/// One recorded loss: a stable machine-readable code and a human-readable
/// detail.
///
/// The `eikopixel` 0.2.0 crate records losses as message strings only, so
/// `code` is `None` for entries produced by the crate.
#[pyclass(name = "LossEntry", module = "eikopixel", eq, hash, frozen)]
#[derive(Clone, PartialEq, Eq, Hash)]
pub struct LossEntry {
    code: Option<String>,
    detail: String,
}

#[pymethods]
impl LossEntry {
    /// The stable machine-readable loss code; `None` when the source report
    /// carries only a message.
    #[getter]
    fn code(&self) -> Option<&str> {
        self.code.as_deref()
    }

    /// The human-readable detail.
    #[getter]
    fn detail(&self) -> &str {
        &self.detail
    }

    fn __str__(&self) -> String {
        self.detail.clone()
    }

    fn __repr__(&self) -> String {
        let code = match &self.code {
            Some(code) => str_repr(code),
            None => "None".to_string(),
        };
        format!("LossEntry(code={code}, detail={})", str_repr(&self.detail))
    }
}

/// What a projection lost or refused; empty when faithful.
///
/// A surface that cannot be built, or whose pixels cannot be read as a
/// colour type, raises `EikopixelError` carrying this report in `.loss`.
/// `faithful` is true when no loss was recorded; `entries` lists one
/// `LossEntry` per recorded loss, and `losses` lists the message strings.
#[pyclass(name = "LossReport", module = "eikopixel", eq, hash, frozen)]
#[derive(Clone, PartialEq, Eq, Hash)]
pub struct LossReport {
    losses: Vec<String>,
}

impl LossReport {
    fn from_core(report: CoreLossReport) -> Self {
        Self {
            losses: report.into_losses(),
        }
    }

    fn to_core(&self) -> CoreLossReport {
        let mut report = CoreLossReport::new();
        for loss in &self.losses {
            report.push(loss.clone());
        }
        report
    }
}

#[pymethods]
impl LossReport {
    /// `LossReport(messages=None)` — an empty, faithful report, or one holding
    /// the given loss messages (a sequence of `str`).
    #[new]
    #[pyo3(signature = (messages = None))]
    fn new(messages: Option<&Bound<'_, PyAny>>) -> PyResult<Self> {
        let Some(messages) = messages else {
            return Ok(Self { losses: Vec::new() });
        };
        if messages.is_instance_of::<PyString>() {
            return Err(PyTypeError::new_err(
                "messages must be a sequence of str (use LossReport.single(message) for one message)",
            ));
        }
        let iterator = messages
            .try_iter()
            .map_err(|_| PyTypeError::new_err("messages must be a sequence of str"))?;
        let mut losses = Vec::new();
        for item in iterator {
            let item = item?;
            let message = item
                .extract::<String>()
                .map_err(|_| PyTypeError::new_err("messages must contain str values"))?;
            losses.push(message);
        }
        Ok(Self { losses })
    }

    /// `LossReport.single(message)` — a report holding one loss message.
    #[staticmethod]
    #[pyo3(signature = (message))]
    fn single(message: &str) -> Self {
        Self {
            losses: vec![message.to_string()],
        }
    }

    /// Whether the report is faithful (no recorded losses).
    #[getter]
    fn faithful(&self) -> bool {
        self.losses.is_empty()
    }

    /// Alias of `faithful` (matching `is_faithful()` in the Rust crate).
    #[getter]
    fn is_faithful(&self) -> bool {
        self.losses.is_empty()
    }

    /// The recorded losses in order.
    #[getter]
    fn entries(&self) -> Vec<LossEntry> {
        self.losses
            .iter()
            .map(|detail| LossEntry {
                code: None,
                detail: detail.clone(),
            })
            .collect()
    }

    /// The recorded loss messages as strings.
    #[getter]
    fn losses(&self) -> Vec<String> {
        self.losses.clone()
    }

    fn __str__(&self) -> String {
        self.to_core().to_string()
    }

    fn __repr__(&self) -> String {
        let entries: Vec<String> = self.losses.iter().map(|loss| str_repr(loss)).collect();
        format!("LossReport(entries=[{}])", entries.join(", "))
    }
}

// ---------------------------------------------------------------------------
// Module
// ---------------------------------------------------------------------------

/// Python bindings for `eikopixel`: the Eikogram Pixel Model.
#[pymodule]
fn eikopixel(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("__version__", env!("CARGO_PKG_VERSION"))?;
    module.add("EikopixelError", module.py().get_type::<EikopixelError>())?;
    module.add_class::<ColorType>()?;
    module.add_class::<ColorSpace>()?;
    module.add_class::<PaletteEntry>()?;
    module.add_class::<IccProfile>()?;
    module.add_class::<Surface>()?;
    module.add_class::<FrameDelay>()?;
    module.add_class::<DisposeOp>()?;
    module.add_class::<BlendOp>()?;
    module.add_class::<LoopCount>()?;
    module.add_class::<Frame>()?;
    module.add_class::<Animation>()?;
    module.add_class::<LossEntry>()?;
    module.add_class::<LossReport>()?;
    // maturin's generated package wrapper re-exports through `import *`,
    // which follows `__all__` — keep `__version__` in it so
    // `eikopixel.__version__` is visible. Set it last: PyO3 appends every
    // name added through `PyModule::add` to an existing list-valued `__all__`.
    module.add(
        "__all__",
        vec![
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
        ],
    )?;
    Ok(())
}
