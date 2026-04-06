"""
Intent Classifier - Pure Python, No LLM
Fast path detection using regex + keyword matching
Target: Sub-50ms classification (actually <1ms)
"""

import re
from typing import Tuple, Optional
from dataclasses import dataclass
from enum import Enum


class RoutingPath(str, Enum):
    FAST = "fast"      # ~50ms - direct execution
    MEDIUM = "medium"  # 1-3s - RAG/simple planning
    FULL = "full"      # 5-15s - complex orchestration


class IntentType(str, Enum):
    # Fast path intents
    SWITCH = "switch"
    STATUS = "status"
    LIST_PROJECTS = "list_projects"
    LIST_PROBLEMS = "list_problems"
    LIST_WORKFLOWS = "list_workflows"
    RUN_WORKFLOW = "run_workflow"
    UNDO_LAST = "undo_last"
    LIST_FILES = "list_files"
    OPEN_FOLDER = "open_folder"
    
    # Medium path intents
    QUESTION = "question"
    PROBLEM_CREATE = "problem_create"
    PROBLEM_RESOLVE = "problem_resolve"
    DECISION_LOG = "decision_log"
    TASK_CREATE = "task_create"
    REPORT = "report"
    CONVERT_FILE = "convert_file"
    RENAME_FILE = "rename_file"
    GENERATE_PLAN = "generate_plan"
    
    # Full path intents
    BOOTSTRAP = "bootstrap"
    SCAFFOLD = "scaffold"
    DEBUG_LOOP = "debug_loop"
    WORKFLOW_COMPOSE = "workflow_compose"
    CROSS_PROJECT = "cross_project"
    
    # Fallback
    UNKNOWN = "unknown"


@dataclass
class ClassificationResult:
    """Result of intent classification"""
    intent_type: IntentType
    routing_path: RoutingPath
    confidence: float
    extracted_params: dict


class IntentClassifier:
    """
    Pure Python intent classifier - NO LLM involved.
    Uses regex patterns and keyword matching for fast classification.
    """
    
    # Regex patterns for fast matching (ordered by priority)
    PATTERNS = {
        # === FAST PATH PATTERNS ===
        IntentType.SWITCH: [
            r'^(?:kortex\s+)?switch\s+(\S+)',
            r'^cd\s+.*[/\\]([^/\\]+)$',
            r'^(?:kortex\s+)?activate\s+(\S+)',
            r'^use\s+(?:project\s+)?(\S+)',
        ],
        IntentType.STATUS: [
            r'^(?:kortex\s+)?status$',
            r'^what\'?s?\s+(?:the\s+)?(?:current\s+)?status',
            r'^show\s+status',
            r'^project\s+status',
        ],
        IntentType.LIST_PROJECTS: [
            r'^(?:kortex\s+)?list$',
            r'^(?:kortex\s+)?projects?$',
            r'^show\s+(?:all\s+)?projects?',
            r'^list\s+(?:all\s+)?projects?',
            r'^(?:kortex\s+)?ls$',
        ],
        IntentType.LIST_PROBLEMS: [
            r'^(?:kortex\s+)?problems?(?:\s+--?\w+)*$',
            r'^show\s+(?:open\s+)?problems?',
            r'^what\s+(?:are\s+)?(?:the\s+)?(?:open\s+)?problems?',
            r'^list\s+(?:all\s+)?(?:open\s+)?problems?',
        ],
        IntentType.LIST_WORKFLOWS: [
            r'^(?:kortex\s+)?workflows?$',
            r'^show\s+workflows?',
            r'^list\s+workflows?',
            r'^available\s+workflows?',
        ],
        IntentType.RUN_WORKFLOW: [
            r'^(?:kortex\s+)?run\s+(\S+)',
            r'^execute\s+(?:workflow\s+)?(\S+)',
            r'^(?:kortex\s+)?exec\s+(\S+)',
        ],
        IntentType.UNDO_LAST: [
            r'^(?:kortex\s+)?undo(?:\s+last)?$',
            r'^undo\s+(?:the\s+)?last',
            r'^revert(?:\s+last)?$',
            r'^rollback$',
        ],
        
        # === MEDIUM PATH PATTERNS ===
        IntentType.PROBLEM_CREATE: [
            r'^(?:kortex\s+)?problem\s+["\']?(.+?)["\']?$',
            r'^log\s+(?:a\s+)?problem\s*:?\s*(.+)?',
            r'^(?:there\'?s?\s+)?(?:a\s+)?bug\s+(?:in\s+)?(.+)',
            r'^issue\s*:?\s*(.+)',
            r'^(?:kortex\s+)?bug\s+["\']?(.+?)["\']?$',
        ],
        IntentType.PROBLEM_RESOLVE: [
            r'^(?:kortex\s+)?resolve\s+(\S+)',
            r'^(?:mark\s+)?(?:problem\s+)?(\S+)\s+(?:as\s+)?(?:resolved|fixed|done)',
            r'^fix(?:ed)?\s+(\S+)',
            r'^close\s+(?:problem\s+)?(\S+)',
        ],
        IntentType.DECISION_LOG: [
            r'^(?:kortex\s+)?decide\s+["\']?(.+?)["\']?$',
            r'^(?:we\s+)?decided?\s+(?:to\s+)?(.+)',
            r'^log\s+(?:a\s+)?decision\s*:?\s*(.+)?',
            r'^decision\s*:?\s*(.+)',
        ],
        IntentType.TASK_CREATE: [
            r'^(?:kortex\s+)?task\s+["\']?(.+?)["\']?$',
            r'^create\s+(?:a\s+)?task\s*:?\s*(.+)?',
            r'^add\s+(?:a\s+)?task\s*:?\s*(.+)?',
            r'^todo\s*:?\s*(.+)',
            r'^(?:kortex\s+)?todo\s+["\']?(.+?)["\']?$',
        ],
        IntentType.REPORT: [
            r'^(?:kortex\s+)?report(?:\s+(\w+))?$',
            r'^generate\s+(?:a\s+)?report',
            r'^(?:kortex\s+)?brief$',
            r'^(?:kortex\s+)?summary$',
            r'^daily\s+(?:report|brief|summary)$',
        ],
        IntentType.QUESTION: [
            r'^(?:kortex\s+)?ask\s+["\']?(.+?)["\']?$',
            r'^what\s+(?:is|are|was|were)\s+',
            r'^how\s+(?:do|does|did|can|could|should|would)',
            r'^why\s+(?:did|does|is|are|was|were)',
            r'^where\s+(?:is|are|can|should)',
            r'^when\s+(?:did|does|is|was|should)',
            r'^which\s+',
            r'^can\s+(?:you|i|we)\s+',
            r'^should\s+(?:i|we)\s+',
            r'^explain\s+',
            r'.+\?$',  # Ends with question mark
        ],
        
        # === FULL PATH PATTERNS ===
        IntentType.BOOTSTRAP: [
            r'^(?:kortex\s+)?create\s+(\w+)\s+(?:project\s+)?(?:called\s+)?(\S+)',
            r'^(?:kortex\s+)?new\s+(\w+)\s+(?:project\s+)?(\S+)',
            r'^bootstrap\s+(?:a\s+)?(\w+)(?:\s+(?:project\s+)?(\S+))?',
            r'^init(?:ialize)?\s+(?:a\s+)?(\w+)\s+project(?:\s+(\S+))?',
            r'^scaffold\s+(?:a\s+)?(\w+)(?:\s+(\S+))?',
        ],
        IntentType.DEBUG_LOOP: [
            r'^debug\s+(?:this|the\s+)?(?:error|issue|problem)',
            r'^fix\s+(?:this|the\s+)?(?:error|bug|issue)',
            r'^auto(?:matically)?\s+(?:fix|debug|repair)',
            r'^(?:kortex\s+)?debug$',
            r'^find\s+and\s+fix',
        ],
        IntentType.WORKFLOW_COMPOSE: [
            r'^create\s+(?:a\s+)?(?:new\s+)?workflow',
            r'^compose\s+(?:a\s+)?workflow',
            r'^save\s+(?:this\s+)?(?:as\s+)?(?:a\s+)?workflow',
            r'^define\s+(?:a\s+)?(?:new\s+)?workflow',
            r'^(?:kortex\s+)?workflow\s+create',
        ],
        IntentType.CROSS_PROJECT: [
            r'^(?:search\s+)?(?:all|every|across)\s+projects?',
            r'^--?global\s+',
            r'^in\s+(?:all|other)\s+projects?',
            r'^(?:kortex\s+)?global\s+',
            r'^cross[\s-]?project\s+',
        ],
        
        # === NEW INTENTS ===
        IntentType.CONVERT_FILE: [
            r'^(?:kortex\s+)?convert\s+.+\s+(?:to|into)\s+(?:pdf|docx|word|doc)',
            r'^(?:turn|change|transform)\s+.+\s+(?:to|into)\s+(?:pdf|docx|word|doc)',
            r'^(?:pdf|docx|word)\s+to\s+(?:pdf|docx|word)',
        ],
        IntentType.RENAME_FILE: [
            r'^(?:kortex\s+)?rename\s+(?:file|folder)?\s*.+\s+to\s+',
        ],
        IntentType.OPEN_FOLDER: [
            r'^(?:kortex\s+)?open\s+(?:the\s+)?(?:project|folder|directory|dir)\s+',
            r'^(?:kortex\s+)?open\s+(?:existing\s+)?(?:project|folder)',
        ],
        IntentType.GENERATE_PLAN: [
            r'^(?:give|generate|create|make|write)\s+(?:me\s+)?(?:a\s+)?(?:an?\s+)?(?:implementation\s+)?plan',
            r'^implementation\s+plan',
        ],
        IntentType.LIST_FILES: [
            r'^(?:show|list|display)\s+(?:the\s+)?(?:files|contents)\s+(?:in|of)\s+',
            r"^what\'?s?\s+in\s+",
        ],
        IntentType.SCAFFOLD: [
            r'^(?:create|make|start|scaffold)\s+(?:a\s+)?(?:new\s+)?(?:website|html|react|flask|node|fastapi|django|python)\s+(?:project|app|site)',
            r'^(?:create|make)\s+(?:a\s+)?(?:new\s+)?project\s+.+(?:with|using)\s+(?:html|css|js|react|flask|node|python)',
        ],
    }
    
    # Keywords for fallback classification (lower confidence)
    # Note: Order matters - more specific keywords checked first via list
    KEYWORD_PRIORITY = [
        # Full path first (more specific)
        (IntentType.DEBUG_LOOP, ['debug', 'auto fix', 'find and fix']),
        (IntentType.BOOTSTRAP, ['bootstrap', 'scaffold', 'init project']),
        (IntentType.WORKFLOW_COMPOSE, ['create workflow', 'compose workflow']),
        (IntentType.CROSS_PROJECT, ['global', 'all projects', 'cross project']),
        # Fast path
        (IntentType.SWITCH, ['switch', 'activate', 'open project', 'use project']),
        (IntentType.STATUS, ['status', 'current status']),
        (IntentType.LIST_PROJECTS, ['projects', 'show projects']),
        (IntentType.LIST_PROBLEMS, ['problems', 'issues']),
        (IntentType.LIST_WORKFLOWS, ['workflows', 'available workflows']),
        (IntentType.RUN_WORKFLOW, ['run', 'execute', 'exec']),
        (IntentType.UNDO_LAST, ['undo', 'revert', 'rollback']),
        # Medium path
        (IntentType.PROBLEM_CREATE, ['problem', 'bug', 'issue', 'error']),
        (IntentType.PROBLEM_RESOLVE, ['resolve', 'fixed', 'close']),
        (IntentType.DECISION_LOG, ['decide', 'decided', 'decision']),
        (IntentType.TASK_CREATE, ['task', 'todo', 'add task']),
        (IntentType.REPORT, ['report', 'brief', 'summary']),
        (IntentType.QUESTION, ['what', 'how', 'why', 'where', 'when', 'which', 'ask', '?']),
    ]
    
    # Routing path mapping
    INTENT_TO_PATH = {
        # Fast path (~50ms)
        IntentType.SWITCH: RoutingPath.FAST,
        IntentType.STATUS: RoutingPath.FAST,
        IntentType.LIST_PROJECTS: RoutingPath.FAST,
        IntentType.LIST_PROBLEMS: RoutingPath.FAST,
        IntentType.LIST_WORKFLOWS: RoutingPath.FAST,
        IntentType.RUN_WORKFLOW: RoutingPath.FAST,
        IntentType.UNDO_LAST: RoutingPath.FAST,
        IntentType.LIST_FILES: RoutingPath.FAST,
        IntentType.OPEN_FOLDER: RoutingPath.FAST,
        # Medium path (1-3s)
        IntentType.QUESTION: RoutingPath.MEDIUM,
        IntentType.PROBLEM_CREATE: RoutingPath.MEDIUM,
        IntentType.PROBLEM_RESOLVE: RoutingPath.MEDIUM,
        IntentType.DECISION_LOG: RoutingPath.MEDIUM,
        IntentType.TASK_CREATE: RoutingPath.MEDIUM,
        IntentType.REPORT: RoutingPath.MEDIUM,
        IntentType.CONVERT_FILE: RoutingPath.MEDIUM,
        IntentType.RENAME_FILE: RoutingPath.MEDIUM,
        IntentType.GENERATE_PLAN: RoutingPath.MEDIUM,
        # Full path (5-15s)
        IntentType.BOOTSTRAP: RoutingPath.FULL,
        IntentType.SCAFFOLD: RoutingPath.FULL,
        IntentType.DEBUG_LOOP: RoutingPath.FULL,
        IntentType.WORKFLOW_COMPOSE: RoutingPath.FULL,
        IntentType.CROSS_PROJECT: RoutingPath.FULL,
        # Unknown defaults to medium (will use Planner)
        IntentType.UNKNOWN: RoutingPath.MEDIUM,
    }
    
    def __init__(self):
        # Pre-compile regex patterns for performance
        self._compiled_patterns = {}
        for intent_type, patterns in self.PATTERNS.items():
            self._compiled_patterns[intent_type] = [
                re.compile(p, re.IGNORECASE) for p in patterns
            ]
    
    def classify(self, user_input: str) -> ClassificationResult:
        """
        Classify user input into an intent type and routing path.
        Returns in <1ms typically (well under 50ms target).
        """
        text = user_input.strip()
        text_lower = text.lower()
        
        # Try regex patterns first (most accurate, highest confidence)
        for intent_type, compiled_patterns in self._compiled_patterns.items():
            for pattern in compiled_patterns:
                match = pattern.match(text_lower)
                if match:
                    return ClassificationResult(
                        intent_type=intent_type,
                        routing_path=self.INTENT_TO_PATH[intent_type],
                        confidence=0.95,
                        extracted_params={"groups": match.groups(), "raw": text}
                    )
        
        # Fallback to keyword matching (lower confidence, ordered by priority)
        for intent_type, keywords in self.KEYWORD_PRIORITY:
            for keyword in keywords:
                if keyword in text_lower:
                    return ClassificationResult(
                        intent_type=intent_type,
                        routing_path=self.INTENT_TO_PATH[intent_type],
                        confidence=0.70,
                        extracted_params={"keyword_match": keyword, "raw": text}
                    )
        
        # Unknown - route to medium path (Planner will determine action)
        return ClassificationResult(
            intent_type=IntentType.UNKNOWN,
            routing_path=RoutingPath.MEDIUM,
            confidence=0.30,
            extracted_params={"raw": text}
        )
    
    def classify_cwd_change(self, old_path: str, new_path: str) -> Optional[ClassificationResult]:
        """
        Special classifier for directory change events.
        Called by terminal integration when user cd's to a project.
        """
        # This triggers a project switch if new_path is a registered project
        return ClassificationResult(
            intent_type=IntentType.SWITCH,
            routing_path=RoutingPath.FAST,
            confidence=0.99,
            extracted_params={
                "path": new_path,
                "previous_path": old_path,
                "trigger": "cwd_change"
            }
        )
    
    def get_routing_path(self, intent_type: IntentType) -> RoutingPath:
        """Get the routing path for a given intent type."""
        return self.INTENT_TO_PATH.get(intent_type, RoutingPath.MEDIUM)
    
    def is_fast_path(self, result: ClassificationResult) -> bool:
        """Check if classification result routes to fast path."""
        return result.routing_path == RoutingPath.FAST
    
    def is_full_path(self, result: ClassificationResult) -> bool:
        """Check if classification result routes to full path."""
        return result.routing_path == RoutingPath.FULL


# Singleton instance for easy import
classifier = IntentClassifier()


def classify(user_input: str) -> ClassificationResult:
    """Convenience function to classify without instantiating."""
    return classifier.classify(user_input)
