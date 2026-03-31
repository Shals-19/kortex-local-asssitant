"""
Intent Classifier Node

FAST Python-based intent classification - NO LLM inference.
Uses pattern matching and keyword detection to route requests.

This is the entry point for all requests and determines:
1. routing_path: fast/medium/full
2. intent_type: switch/query/create/bootstrap/etc.
"""

import re
from typing import Dict, Any
from ..state import KortexState, RoutingPath, IntentType


# ============= PATTERN DEFINITIONS =============

# Fast path patterns (exact matches, no LLM needed)
FAST_PATTERNS = {
    # Project switching
    r"^switch\s+(to\s+)?(?P<project>\w+)": IntentType.SWITCH,
    r"^(use|open|load)\s+(?P<project>\w+)\s*(project)?$": IntentType.SWITCH,
    
    # Simple recalls
    r"^(what|where)\s+(is|was|are|were)\s+(?P<item>.+)\??$": IntentType.RECALL,
    r"^recall\s+(?P<item>.+)$": IntentType.RECALL,
    
    # List commands
    r"^list\s+(my\s+)?(projects?|tasks?|notes?)": IntentType.RECALL,
    r"^show\s+(me\s+)?(my\s+)?(projects?|tasks?|notes?)": IntentType.RECALL,
}

# Medium path patterns (single LLM pass)
MEDIUM_PATTERNS = {
    # Simple queries
    r"^(explain|describe|what\s+is|how\s+does)\s+": IntentType.EXPLAIN,
    r"^(find|search|look\s+for)\s+": IntentType.QUERY,
    
    # Simple creates
    r"^(create|make|add)\s+(a\s+)?(file|note|task)": IntentType.CREATE,
    
    # Remember commands
    r"^remember\s+(that\s+)?": IntentType.REMEMBER,
    r"^note\s+(that\s+)?": IntentType.REMEMBER,
}

# Full path triggers (multi-step, needs planning)
FULL_PATH_KEYWORDS = [
    "bootstrap", "scaffold", "initialize", "init", "setup",
    "refactor", "migrate", "convert",
    "build", "deploy", "test all",
    "create project", "new project",
    "implement", "add feature",
]


def classify_intent(user_input: str) -> tuple[RoutingPath, str, float]:
    """
    Classify user intent using Python pattern matching.
    
    Returns:
        tuple of (routing_path, intent_type, confidence)
    """
    text = user_input.lower().strip()
    
    # Check fast patterns first
    for pattern, intent in FAST_PATTERNS.items():
        if re.match(pattern, text, re.IGNORECASE):
            return RoutingPath.FAST, intent.value, 0.95
    
    # Check for full path keywords
    for keyword in FULL_PATH_KEYWORDS:
        if keyword in text:
            # Determine specific intent
            if keyword in ("bootstrap", "scaffold", "initialize", "init", "setup", "create project", "new project"):
                return RoutingPath.FULL, IntentType.BOOTSTRAP.value, 0.90
            elif keyword in ("refactor", "migrate", "convert"):
                return RoutingPath.FULL, IntentType.EXECUTE.value, 0.85
            else:
                return RoutingPath.FULL, IntentType.EXECUTE.value, 0.80
    
    # Check medium patterns
    for pattern, intent in MEDIUM_PATTERNS.items():
        if re.match(pattern, text, re.IGNORECASE):
            return RoutingPath.MEDIUM, intent.value, 0.85
    
    # Default: medium path with query intent
    # The planner will figure out specifics
    return RoutingPath.MEDIUM, IntentType.QUERY.value, 0.60


def intent_classifier_node(state: KortexState) -> Dict[str, Any]:
    """
    Intent classification node - FAST, Python-only.
    
    This node:
    1. Analyzes user input with pattern matching
    2. Sets routing_path (fast/medium/full)
    3. Sets intent_type
    4. Does NOT use any LLM inference
    
    Args:
        state: Current KortexState
        
    Returns:
        State updates with routing information
    """
    user_input = state.get("user_input", "")
    
    if not user_input:
        return {
            "routing_path": RoutingPath.FAST,
            "intent_type": IntentType.UNKNOWN.value,
            "intent_confidence": 0.0,
            "error": "Empty input"
        }
    
    try:
        routing_path, intent_type, confidence = classify_intent(user_input)
        
        return {
            "routing_path": routing_path,
            "intent_type": intent_type,
            "intent_confidence": confidence,
            # No LLM used in this node
            "llm_passes": state.get("llm_passes", 0)
        }
        
    except Exception as e:
        return {
            "routing_path": RoutingPath.MEDIUM,
            "intent_type": IntentType.UNKNOWN.value,
            "intent_confidence": 0.0,
            "error": f"Classification error: {str(e)}"
        }


# ============= PATTERN EXTENSION API =============

def add_fast_pattern(pattern: str, intent: IntentType) -> None:
    """Add a new fast-path pattern at runtime"""
    FAST_PATTERNS[pattern] = intent


def add_medium_pattern(pattern: str, intent: IntentType) -> None:
    """Add a new medium-path pattern at runtime"""
    MEDIUM_PATTERNS[pattern] = intent


def add_full_path_keyword(keyword: str) -> None:
    """Add a new full-path trigger keyword at runtime"""
    FULL_PATH_KEYWORDS.append(keyword.lower())
