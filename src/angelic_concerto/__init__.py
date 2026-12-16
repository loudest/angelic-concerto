"""
Angelic Concerto — An autonomous AI orchestration harness, Maestro agent,
and compositional skill suite for generating realistic concert grand masterpieces.
"""

from .agent import AngelicMaestroAgent, LLMClient, load_skill_context
from .blueprint_compiler import compile_blueprint_to_score
from .validator import evaluate_qc_gates, validate_blueprint, validate_score_payload

__version__ = "0.2.0"
__all__ = [
    "__version__",
    "AngelicMaestroAgent",
    "LLMClient",
    "load_skill_context",
    "compile_blueprint_to_score",
    "validate_blueprint",
    "validate_score_payload",
    "evaluate_qc_gates",
]
