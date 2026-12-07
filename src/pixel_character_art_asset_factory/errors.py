"""Exceptions raised by Pixel Character Art Asset Factory.

Exit-code mapping (see :mod:`pixel_character_art_asset_factory.cli`):

* :class:`ConfigError` and :class:`ProcessingError` (missing files, bad
  config, unusable art) -> exit code 2 (usage / configuration error).
* :class:`ValidationError` (a delivered asset fails an automated check)
  -> exit code 1 (validation failure).
"""


class PixelAssetFactoryError(Exception):
    """Base class for all package errors."""


class ConfigError(PixelAssetFactoryError):
    """The character config is missing, unreadable, or fails schema checks."""


class ValidationError(PixelAssetFactoryError):
    """A delivered asset set fails one or more automated checks."""


class ProcessingError(PixelAssetFactoryError):
    """Processing failed (missing raw art, unusable sheet, ...)."""
