"""Pixel Character Art Asset Factory: deterministic post-processing, validation and
delivery for pixel-art game characters.

Art comes from outside (an image generator, a pixel artist, any other
tool). This package makes it shippable: background keying, sheet
standardization, layered scene composition, automated technical
validation, manifests, overviews and animated previews -- all driven by
one config file per character.
"""

from .compare import build_comparison
from .config import find_config_path, load_config, load_config_file, validate_config
from .deliverables import build_gifs, build_overview, check_gif, general_overviews
from .errors import ConfigError, PixelAssetFactoryError, ProcessingError, ValidationError
from .keying import key_background
from .manifests import write_manifest, write_validation_json
from .measure import measure_geometry
from .processing import process_character, process_mirror, process_walk
from .scenery import binary_opening_3x3, build_scenery_layer, character_zone_mask, layered_compose
from .sheets import (
    align_cells,
    join_cells,
    mirror_cells,
    normalize_sheet_size,
    pad_cell,
    pad_sheet_to_grid,
    split_cells,
)
from .validation import (detect_enclosed_transparency, frame_diffs,
                         validate_asset_set, validate_library, walk_stability)

__version__ = "0.2.0"

__all__ = [
    "__version__",
    # config
    "load_config",
    "load_config_file",
    "validate_config",
    "find_config_path",
    # keying
    "key_background",
    # sheets
    "split_cells",
    "join_cells",
    "align_cells",
    "mirror_cells",
    "pad_cell",
    "pad_sheet_to_grid",
    "normalize_sheet_size",
    # scenery
    "binary_opening_3x3",
    "character_zone_mask",
    "build_scenery_layer",
    "layered_compose",
    # validation
    "frame_diffs",
    "walk_stability",
    "detect_enclosed_transparency",
    "validate_asset_set",
    "validate_library",
    # compare / measure (0.2.0)
    "build_comparison",
    "measure_geometry",
    # manifests
    "write_manifest",
    "write_validation_json",
    # deliverables
    "build_overview",
    "build_gifs",
    "check_gif",
    "general_overviews",
    # processing
    "process_walk",
    "process_mirror",
    "process_character",
    # errors
    "PixelAssetFactoryError",
    "ConfigError",
    "ValidationError",
    "ProcessingError",
]
