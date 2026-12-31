"""Shared pieces of Teacher AI Explainer that carry no server or LLM dependency."""

from teacher_ai_core.config import resolve_bind
from teacher_ai_core.session_manager import SessionManager
from teacher_ai_core.settings import Settings

__all__ = ["resolve_bind", "SessionManager", "Settings"]
