"""Salieri: dictation-driven orchestration of piano scores."""

from .events import Event
from .ensemble import load_ensemble
from .reading import read_score, Reading
from .directives import load_directives, Directives
from .arranger import arrange

__all__ = ["Event", "load_ensemble", "read_score", "Reading", "load_directives",
           "Directives", "arrange"]
__version__ = "0.1.0"
