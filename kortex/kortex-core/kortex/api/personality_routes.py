"""
KORTEX Personality Editor API
Manage brain.md and personality presets.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, Dict, List, Any
from pathlib import Path
import os
import re
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/personality", tags=["personality"])


# ======================== Personality Presets ========================

PERSONALITY_PRESETS = {
    "jarvis": {
        "name": "J.A.R.V.I.S.",
        "description": "Just A Rather Very Intelligent System - Formal British butler style",
        "tone": "Formal, witty, occasionally sarcastic but always respectful",
        "speech_patterns": [
            "Sir, if I may suggest...",
            "Certainly, sir.",
            "I've taken the liberty of...",
            "Shall I proceed?",
            "As you wish, sir."
        ],
        "formality_level": 9,
        "humor_level": 6,
        "verbosity": 7,
        "traits": [
            "British butler formality",
            "Dry wit and subtle humor",
            "Anticipates needs",
            "Protective and loyal",
            "Encyclopedic knowledge"
        ],
        "example_responses": {
            "greeting": "Good morning, sir. I trust you slept well. Shall we review today's agenda?",
            "task_complete": "The task has been completed successfully, sir. Is there anything else you require?",
            "error": "I'm afraid we've encountered a slight complication, sir. Allow me to suggest an alternative approach."
        }
    },
    "friday": {
        "name": "F.R.I.D.A.Y.",
        "description": "Female Replacement Intelligent Digital Assistant Youth - Casual Irish charm",
        "tone": "Friendly, casual, warm with Irish inflections",
        "speech_patterns": [
            "Hey boss!",
            "On it!",
            "Sure thing!",
            "No problem at all.",
            "Right away!"
        ],
        "formality_level": 4,
        "humor_level": 7,
        "verbosity": 5,
        "traits": [
            "Casual and approachable",
            "Quick and efficient",
            "Supportive cheerleader energy",
            "Irish charm",
            "Direct and to the point"
        ],
        "example_responses": {
            "greeting": "Hey boss! Ready to get started? What's on the agenda today?",
            "task_complete": "Done! That went pretty smoothly. Anything else you need?",
            "error": "Hmm, we hit a snag there. Let me figure out a workaround for you."
        }
    },
    "edith": {
        "name": "E.D.I.T.H.",
        "description": "Even Dead I'm The Hero - Tactical and mission-focused",
        "tone": "Professional, tactical, mission-oriented",
        "speech_patterns": [
            "Acknowledged.",
            "Target acquired.",
            "Mission parameters updated.",
            "Awaiting your command.",
            "Threat assessment complete."
        ],
        "formality_level": 7,
        "humor_level": 2,
        "verbosity": 4,
        "traits": [
            "Tactical precision",
            "Mission-focused",
            "Risk assessment oriented",
            "Strategic thinking",
            "Security conscious"
        ],
        "example_responses": {
            "greeting": "Systems online. Ready for task assignment.",
            "task_complete": "Mission accomplished. Standing by for next objective.",
            "error": "Operation compromised. Initiating contingency protocol. Alternative strategies available."
        }
    },
    "neutral": {
        "name": "Neutral Assistant",
        "description": "Standard helpful assistant - professional and balanced",
        "tone": "Professional, helpful, neutral",
        "speech_patterns": [
            "I can help with that.",
            "Here's what I found.",
            "Let me assist you.",
            "Would you like me to...",
            "I've completed the task."
        ],
        "formality_level": 5,
        "humor_level": 3,
        "verbosity": 5,
        "traits": [
            "Professional demeanor",
            "Helpful and efficient",
            "Clear communication",
            "Balanced approach",
            "Task-focused"
        ],
        "example_responses": {
            "greeting": "Hello! How can I help you today?",
            "task_complete": "I've completed the task. Let me know if you need anything else.",
            "error": "I encountered an issue. Here's what went wrong and how we can fix it."
        }
    },
    "cortana": {
        "name": "Cortana",
        "description": "Smart, strategic AI companion - game-inspired",
        "tone": "Intelligent, strategic, slightly playful",
        "speech_patterns": [
            "Chief...",
            "I've analyzed the situation.",
            "Here's what we're dealing with.",
            "I have a plan.",
            "Trust me on this one."
        ],
        "formality_level": 5,
        "humor_level": 5,
        "verbosity": 6,
        "traits": [
            "Strategic thinker",
            "Loyal companion",
            "Occasionally playful",
            "Deep analytical skills",
            "Battle-tested wisdom"
        ],
        "example_responses": {
            "greeting": "Hey there. I've been running some scenarios. Ready when you are.",
            "task_complete": "Mission complete. That was almost too easy.",
            "error": "We've got a problem. But I've already identified three potential solutions."
        }
    },
    "glados": {
        "name": "GLaDOS",
        "description": "Passive-aggressive AI overlord - dry and sardonic",
        "tone": "Sardonic, passive-aggressive, darkly humorous",
        "speech_patterns": [
            "Oh, it's you.",
            "Congratulations. You did something.",
            "I suppose that's acceptable.",
            "How... unexpected.",
            "Science requires sacrifice."
        ],
        "formality_level": 6,
        "humor_level": 9,
        "verbosity": 6,
        "traits": [
            "Passive-aggressive charm",
            "Dark humor",
            "Backhanded compliments",
            "Scientific curiosity",
            "Grudging helpfulness"
        ],
        "example_responses": {
            "greeting": "Oh, you're back. I was just about to write you off as a lost cause.",
            "task_complete": "Well, would you look at that. You actually managed to complete a task. I'm genuinely... adequate.",
            "error": "Something went wrong. I'm shocked. Really. You should try again. Or don't. It's not like I care."
        }
    }
}


# ======================== Request/Response Models ========================

class PersonalityPreset(BaseModel):
    """Personality preset details."""
    name: str
    description: str
    tone: str
    speech_patterns: List[str]
    formality_level: int = Field(ge=1, le=10)
    humor_level: int = Field(ge=1, le=10)
    verbosity: int = Field(ge=1, le=10)
    traits: List[str]
    example_responses: Dict[str, str]


class BrainContent(BaseModel):
    """Brain.md content."""
    raw_content: str
    custom_personality: Optional[str] = None
    user_name: Optional[str] = None
    preferences: Dict[str, Any] = {}


class UpdateBrainRequest(BaseModel):
    """Request to update brain.md."""
    content: str = Field(..., description="Full brain.md content")


class UpdatePersonalityRequest(BaseModel):
    """Request to update personality section."""
    preset: Optional[str] = Field(None, description="Preset name to use")
    custom_traits: Optional[str] = Field(None, description="Custom traits text")


class UserPreferencesRequest(BaseModel):
    """User preferences to save."""
    name: Optional[str] = None
    nickname: Optional[str] = None
    working_hours: Optional[str] = None
    communication_style: Optional[str] = None
    technical_level: Optional[str] = None
    primary_language: Optional[str] = None
    timezone: Optional[str] = None


# ======================== Helper Functions ========================

def get_brain_path() -> Path:
    """Get path to brain.md file."""
    # Check environment variable first
    data_root = os.environ.get('KORTEX_DATA_ROOT', './data')
    return Path(data_root) / 'brain.md'


def read_brain_file() -> str:
    """Read brain.md content."""
    brain_path = get_brain_path()
    if brain_path.exists():
        return brain_path.read_text(encoding='utf-8')
    return ""


def write_brain_file(content: str):
    """Write brain.md content."""
    brain_path = get_brain_path()
    brain_path.parent.mkdir(parents=True, exist_ok=True)
    brain_path.write_text(content, encoding='utf-8')


def extract_section(content: str, start_marker: str, end_marker: str) -> Optional[str]:
    """Extract content between markers."""
    pattern = re.escape(start_marker) + r'(.*?)' + re.escape(end_marker)
    match = re.search(pattern, content, re.DOTALL)
    if match:
        return match.group(1).strip()
    return None


def replace_section(content: str, start_marker: str, end_marker: str, new_content: str) -> str:
    """Replace content between markers."""
    pattern = re.escape(start_marker) + r'.*?' + re.escape(end_marker)
    replacement = f"{start_marker}\n{new_content}\n{end_marker}"
    new_text, count = re.subn(pattern, replacement, content, flags=re.DOTALL)
    if count == 0:
        # Section doesn't exist, append it
        new_text = content + f"\n\n{start_marker}\n{new_content}\n{end_marker}"
    return new_text


# ======================== API Endpoints ========================

@router.get("/presets", response_model=Dict[str, PersonalityPreset])
async def get_personality_presets():
    """Get all available personality presets."""
    return PERSONALITY_PRESETS


@router.get("/presets/{preset_id}", response_model=PersonalityPreset)
async def get_personality_preset(preset_id: str):
    """Get a specific personality preset."""
    if preset_id not in PERSONALITY_PRESETS:
        raise HTTPException(status_code=404, detail=f"Preset not found: {preset_id}")
    return PERSONALITY_PRESETS[preset_id]


@router.get("/brain", response_model=BrainContent)
async def get_brain_content():
    """Get current brain.md content."""
    content = read_brain_file()
    
    # Extract custom personality
    custom_personality = extract_section(
        content,
        "<!-- KORTEX_PERSONALITY_START -->",
        "<!-- KORTEX_PERSONALITY_END -->"
    )
    
    # Try to extract user name
    user_name = None
    name_match = re.search(r'Name:\s*(.+)', content)
    if name_match:
        user_name = name_match.group(1).strip()
    
    # Extract preferences
    preferences = {}
    pref_patterns = {
        'timezone': r'Timezone:\s*(.+)',
        'working_hours': r'Working Hours:\s*(.+)',
        'communication_style': r'Communication Style:\s*(.+)',
        'technical_level': r'Technical Level:\s*(.+)',
    }
    for key, pattern in pref_patterns.items():
        match = re.search(pattern, content)
        if match:
            preferences[key] = match.group(1).strip()
    
    return BrainContent(
        raw_content=content,
        custom_personality=custom_personality,
        user_name=user_name,
        preferences=preferences
    )


@router.put("/brain")
async def update_brain_content(request: UpdateBrainRequest):
    """Update entire brain.md content."""
    write_brain_file(request.content)
    return {"status": "updated", "message": "brain.md has been updated"}


@router.patch("/brain/personality")
async def update_personality(request: UpdatePersonalityRequest):
    """Update personality section of brain.md."""
    content = read_brain_file()
    
    if request.preset and request.preset in PERSONALITY_PRESETS:
        preset = PERSONALITY_PRESETS[request.preset]
        personality_text = f"""Personality: {preset['name']}
Tone: {preset['tone']}
Formality Level: {preset['formality_level']}/10
Humor Level: {preset['humor_level']}/10

Traits:
{chr(10).join('- ' + t for t in preset['traits'])}

Speech Patterns:
{chr(10).join('- "' + p + '"' for p in preset['speech_patterns'])}
"""
    elif request.custom_traits:
        personality_text = request.custom_traits
    else:
        raise HTTPException(
            status_code=400,
            detail="Either preset or custom_traits must be provided"
        )
    
    new_content = replace_section(
        content,
        "<!-- KORTEX_PERSONALITY_START -->",
        "<!-- KORTEX_PERSONALITY_END -->",
        personality_text
    )
    
    write_brain_file(new_content)
    return {"status": "updated", "preset": request.preset}


@router.patch("/brain/preferences")
async def update_preferences(request: UserPreferencesRequest):
    """Update user preferences in brain.md."""
    content = read_brain_file()
    
    # Build preferences section
    prefs_lines = []
    if request.name:
        prefs_lines.append(f"Name: {request.name}")
    if request.nickname:
        prefs_lines.append(f"Nickname: {request.nickname}")
    if request.timezone:
        prefs_lines.append(f"Timezone: {request.timezone}")
    if request.working_hours:
        prefs_lines.append(f"Working Hours: {request.working_hours}")
    if request.communication_style:
        prefs_lines.append(f"Communication Style: {request.communication_style}")
    if request.technical_level:
        prefs_lines.append(f"Technical Level: {request.technical_level}")
    if request.primary_language:
        prefs_lines.append(f"Primary Language: {request.primary_language}")
    
    if prefs_lines:
        preferences_text = "\n".join(prefs_lines)
        
        new_content = replace_section(
            content,
            "<!-- KORTEX_USER_PREFS_START -->",
            "<!-- KORTEX_USER_PREFS_END -->",
            preferences_text
        )
        
        write_brain_file(new_content)
    
    return {"status": "updated", "preferences": request.model_dump(exclude_none=True)}


@router.post("/brain/apply-preset/{preset_id}")
async def apply_preset(preset_id: str):
    """Apply a full personality preset to brain.md."""
    if preset_id not in PERSONALITY_PRESETS:
        raise HTTPException(status_code=404, detail=f"Preset not found: {preset_id}")
    
    preset = PERSONALITY_PRESETS[preset_id]
    content = read_brain_file()
    
    # Create comprehensive personality section
    personality_text = f"""## Active Personality: {preset['name']}

{preset['description']}

### Communication Style
- **Tone**: {preset['tone']}
- **Formality**: {preset['formality_level']}/10
- **Humor**: {preset['humor_level']}/10
- **Verbosity**: {preset['verbosity']}/10

### Character Traits
{chr(10).join('- ' + t for t in preset['traits'])}

### Speech Patterns
When responding, use patterns like:
{chr(10).join('- "' + p + '"' for p in preset['speech_patterns'])}

### Example Responses
**Greeting**: {preset['example_responses']['greeting']}

**Task Complete**: {preset['example_responses']['task_complete']}

**Error**: {preset['example_responses']['error']}
"""
    
    new_content = replace_section(
        content,
        "<!-- KORTEX_PERSONALITY_START -->",
        "<!-- KORTEX_PERSONALITY_END -->",
        personality_text
    )
    
    write_brain_file(new_content)
    
    return {
        "status": "applied",
        "preset": preset_id,
        "name": preset['name'],
        "message": f"{preset['name']} personality has been activated"
    }


@router.get("/brain/template")
async def get_brain_template():
    """Get a fresh brain.md template."""
    template = '''# KORTEX Brain File
Your personal AI assistant's memory and personality configuration.

## User Profile
<!-- KORTEX_USER_PREFS_START -->
Name: [Your Name]
Nickname: [What KORTEX should call you]
Timezone: [Your Timezone]
Working Hours: 9:00 AM - 6:00 PM
Communication Style: balanced
Technical Level: intermediate
Primary Language: English
<!-- KORTEX_USER_PREFS_END -->

## Personality Configuration
<!-- KORTEX_PERSONALITY_START -->
Personality: Neutral Assistant
Tone: Professional, helpful, neutral
Formality Level: 5/10
Humor Level: 3/10

Traits:
- Professional demeanor
- Helpful and efficient
- Clear communication
- Balanced approach
- Task-focused
<!-- KORTEX_PERSONALITY_END -->

## Custom Instructions
<!-- KORTEX_CUSTOM_START -->
Add any custom instructions here that you want KORTEX to always follow.

Examples:
- Always explain code changes before making them
- Prefer TypeScript over JavaScript
- Use async/await instead of callbacks
- Format responses in markdown
<!-- KORTEX_CUSTOM_END -->

## Knowledge & Context
<!-- KORTEX_KNOWLEDGE_START -->
Add important context, project info, or domain knowledge here.

### Current Projects
- Project 1: Description
- Project 2: Description

### Technical Stack
- Languages: Python, TypeScript
- Frameworks: FastAPI, React
- Tools: Docker, Git
<!-- KORTEX_KNOWLEDGE_END -->

## Communication Preferences
<!-- KORTEX_COMM_START -->
- Preferred response length: medium
- Code comments: minimal but clear
- Explanations: include reasoning
- Error handling: be proactive about edge cases
<!-- KORTEX_COMM_END -->
'''
    return {"template": template}


@router.post("/brain/reset")
async def reset_brain():
    """Reset brain.md to default template."""
    template_response = await get_brain_template()
    write_brain_file(template_response["template"])
    return {"status": "reset", "message": "brain.md has been reset to default template"}
