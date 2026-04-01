"""
Kortex Brain Reader
Loads and parses brain.md files to inject into LLM context.
"""

from pathlib import Path
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


class BrainReader:
    """
    Reads brain.md files and extracts structured context for LLM.
    
    This is the counterpart to BrainWriter - while BrainWriter generates
    brain.md from SQLite, BrainReader loads it back to inject into LLM context.
    """
    
    def __init__(self, data_dir: Path):
        """
        Initialize the BrainReader.
        
        Args:
            data_dir: Base directory for Kortex data files
        """
        self.data_dir = Path(data_dir)
        
    def read_global_brain(self) -> Optional[str]:
        """
        Read the global brain.md file.
        
        Returns:
            Brain content as string, or None if file doesn't exist
        """
        brain_path = self.data_dir / 'brain.md'
        
        if not brain_path.exists():
            logger.debug("Global brain.md not found")
            return None
            
        try:
            return brain_path.read_text(encoding='utf-8')
        except Exception as e:
            logger.error(f"Failed to read global brain.md: {e}")
            return None
            
    def read_project_brain(self, project_id: str) -> Optional[str]:
        """
        Read a project-specific brain.md file.
        
        Args:
            project_id: The project identifier
            
        Returns:
            Brain content as string, or None if file doesn't exist
        """
        brain_path = self.data_dir / 'projects' / project_id / 'brain.md'
        
        if not brain_path.exists():
            logger.debug(f"Project brain.md not found for {project_id}")
            return None
            
        try:
            return brain_path.read_text(encoding='utf-8')
        except Exception as e:
            logger.error(f"Failed to read project brain.md for {project_id}: {e}")
            return None
            
    def extract_custom_personality(self, brain_content: str) -> Dict[str, Any]:
        """
        Extract custom personality settings from brain.md content.
        
        Looks for special markers in brain.md like:
        
        <!-- KORTEX_PERSONALITY_START -->
        voice_style: custom
        formality_level: 7
        honorific: Chief
        custom_instructions: |
          Always start responses with a weather report.
          Be extremely sarcastic but helpful.
        <!-- KORTEX_PERSONALITY_END -->
        
        Args:
            brain_content: The brain.md content as string
            
        Returns:
            Dict with custom personality overrides
        """
        custom = {}
        
        if not brain_content:
            return custom
            
        # Look for personality customization block
        start_marker = '<!-- KORTEX_PERSONALITY_START -->'
        end_marker = '<!-- KORTEX_PERSONALITY_END -->'
        
        if start_marker in brain_content and end_marker in brain_content:
            start_idx = brain_content.index(start_marker) + len(start_marker)
            end_idx = brain_content.index(end_marker)
            personality_block = brain_content[start_idx:end_idx].strip()
            
            # Parse simple key: value format
            for line in personality_block.split('\n'):
                line = line.strip()
                if ':' in line and not line.startswith('#'):
                    key, value = line.split(':', 1)
                    custom[key.strip()] = value.strip()
                    
        return custom
        
    def build_context_snippet(
        self, 
        project_id: Optional[str] = None,
        max_length: int = 2000
    ) -> str:
        """
        Build a context snippet from brain.md to inject into LLM prompts.
        
        This extracts the most relevant parts of brain.md for the current context.
        
        Args:
            project_id: The current project, or None for global context
            max_length: Maximum characters to include in snippet
            
        Returns:
            Formatted context string to prepend to LLM system prompt
        """
        if project_id:
            brain_content = self.read_project_brain(project_id)
        else:
            brain_content = self.read_global_brain()
            
        if not brain_content:
            return ""
            
        # Extract key sections (first 2000 chars usually contain personality + status)
        snippet = brain_content[:max_length]
        
        # Add a separator so LLM knows this is context
        return f"""
# Current Project Context (from brain.md)

{snippet}

---

*Note: The above context represents your current knowledge of this project. Use this information to provide contextually aware responses.*
"""

    def get_user_preferences(self, project_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Extract user preferences from brain.md.
        
        This looks for a special section like:
        
        ## User Preferences
        - Preferred language: Python
        - Editor: VSCode
        - Testing framework: pytest
        
        Args:
            project_id: The current project, or None for global
            
        Returns:
            Dict of user preferences
        """
        if project_id:
            brain_content = self.read_project_brain(project_id)
        else:
            brain_content = self.read_global_brain()
            
        preferences = {}
        
        if not brain_content:
            return preferences
            
        # Look for User Preferences section
        if '## User Preferences' in brain_content:
            start_idx = brain_content.index('## User Preferences')
            # Find next section or end
            next_section = brain_content.find('\n## ', start_idx + 1)
            if next_section == -1:
                pref_section = brain_content[start_idx:]
            else:
                pref_section = brain_content[start_idx:next_section]
                
            # Parse bullet points
            for line in pref_section.split('\n'):
                line = line.strip()
                if line.startswith('- ') and ':' in line:
                    # Format: "- Preferred language: Python"
                    key_value = line[2:]  # Remove "- "
                    key, value = key_value.split(':', 1)
                    preferences[key.strip().lower().replace(' ', '_')] = value.strip()
                    
        return preferences
