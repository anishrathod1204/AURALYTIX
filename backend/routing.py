"""Backward-compatible routing import surface."""

try:
    from .intent import RouteDecision, classify_intent
except ImportError:
    from intent import RouteDecision, classify_intent

__all__ = ["RouteDecision", "classify_intent"]
