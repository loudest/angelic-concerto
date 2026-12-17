"""
Angelic Concerto: An autonomous AI orchestration harness, Maestro agent,
and compositional skill suite for generating realistic concert grand masterpieces.
"""

from .agent import AngelicMaestroAgent, LLMClient, load_skill_context
from .blueprint_compiler import compile_blueprint_to_score
from .sheet_music import export_midi, export_musicxml, export_sheet_music, export_sheet_pdf
from .validator import evaluate_qc_gates, validate_blueprint, validate_score_payload
from .video_export import compress_video_to_limit, export_score_video

__version__ = "0.3.0"
__all__ = [
    "__version__",
    "AngelicMaestroAgent",
    "LLMClient",
    "load_skill_context",
    "compile_blueprint_to_score",
    "export_sheet_music",
    "export_musicxml",
    "export_sheet_pdf",
    "export_midi",
    "export_score_video",
    "compress_video_to_limit",
    "validate_blueprint",
    "validate_score_payload",
    "evaluate_qc_gates",
]
