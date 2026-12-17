"""
Angelic Concerto: An autonomous AI orchestration harness, Maestro agent,
and compositional skill suite for generating realistic concert grand masterpieces.
"""

from .agent import AngelicMaestroAgent, LLMClient, load_skill_context
from .blueprint_compiler import compile_blueprint_to_score
from .renderer import ENGINE_BACKEND_PRIORITY, get_engine_backend_info, get_native_lib
from .sheet_music import (
    PDF_PAGE_PRESETS,
    export_midi,
    export_musicxml,
    export_sheet_music,
    export_sheet_pdf,
    parse_pdf_page_size,
)
from .symphony_size import (
    DEFAULT_SYMPHONY_SIZE,
    MAX_SYMPHONY_SIZE,
    MIN_SYMPHONY_SIZE,
    SYMPHONY_SIZE_PRESETS,
    build_symphony_profile,
    parse_symphony_size,
    scale_score_for_symphony_size,
)
from .validator import evaluate_qc_gates, validate_blueprint, validate_score_payload
from .video_export import (
    VIDEO_DIMENSION_PRESETS,
    compress_video_to_limit,
    export_score_video,
    parse_video_dimensions,
)

__version__ = "0.4.0"
__all__ = [
    "__version__",
    "AngelicMaestroAgent",
    "LLMClient",
    "load_skill_context",
    "compile_blueprint_to_score",
    "ENGINE_BACKEND_PRIORITY",
    "get_native_lib",
    "get_engine_backend_info",
    "MIN_SYMPHONY_SIZE",
    "MAX_SYMPHONY_SIZE",
    "DEFAULT_SYMPHONY_SIZE",
    "SYMPHONY_SIZE_PRESETS",
    "parse_symphony_size",
    "build_symphony_profile",
    "scale_score_for_symphony_size",
    "PDF_PAGE_PRESETS",
    "parse_pdf_page_size",
    "export_sheet_music",
    "export_musicxml",
    "export_sheet_pdf",
    "export_midi",
    "VIDEO_DIMENSION_PRESETS",
    "parse_video_dimensions",
    "export_score_video",
    "compress_video_to_limit",
    "validate_blueprint",
    "validate_score_payload",
    "evaluate_qc_gates",
]
