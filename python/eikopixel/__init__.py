"""eikopixel — the Eikogram Pixel Model: format-free raster surfaces.

The compiled extension module lives in ``eikopixel.eikopixel``; this package
re-exports its public API (``Surface``, ``ColorType``, ``ColorSpace``,
``PaletteEntry``, ``IccProfile``, ``FrameDelay``, ``DisposeOp``, ``BlendOp``,
``LoopCount``, ``Frame``, ``Animation``, ``LossReport``, ``LossEntry`` and
``EikopixelError``).
"""

from .eikopixel import *  # noqa: F403
from . import eikopixel

__doc__ = eikopixel.__doc__
if hasattr(eikopixel, "__all__"):
    __all__ = eikopixel.__all__
