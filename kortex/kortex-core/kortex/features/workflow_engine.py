import json
from typing import List, Optional
from ..storage.database import get_session
from ..storage import crud
from ..undo.stack import undo_stack
import logging
from ..core.state import RoutingPath
import os
import shutil

# Optional voice features
try:
    import pyttsx3
    PYTTSX3_AVAILABLE = True
except ImportError:
    PYTTSX3_AVAILABLE = False

try:
    import speech_recognition as sr
    SPEECH_RECOGNITION_AVAILABLE = True
except ImportError:
    SPEECH_RECOGNITION_AVAILABLE = False

logger = logging.getLogger(__name__)

class WorkflowEngine:
    """Manage and execute saved workflows"""
    
    def __init__(self):
        self.voice_engine = pyttsx3.init() if PYTTSX3_AVAILABLE else None
        self.recognizer = sr.Recognizer() if SPEECH_RECOGNITION_AVAILABLE else None

    async def save_workflow(
        self, 
        project_id: Optional[str],
        name: str,
        steps: List[dict],
        is_global: bool = False
    ):
        """Save a workflow"""
        async with get_session() as session:
            await undo_stack.record(
                operation_type="db_create",
                table_name="workflows",
                description=f"Save workflow: {name}"
            )
            
            return await crud.create_workflow(
                session,
                project_id=project_id if not is_global else None,
                name=name,
                steps=steps,
                is_global=is_global
            )
    
    async def run_workflow(self, workflow_id: str) -> dict:
        """Execute a workflow"""
        async with get_session() as session:
            workflow = await crud.get_workflow(session, workflow_id)
            if not workflow:
                raise ValueError(f"Workflow not found: {workflow_id}")
            
            # Increment run count
            await crud.update_workflow(session, workflow_id, run_count=workflow.run_count + 1)
            
            # Execute steps via execution node
            from ..core.state import KortexState
            from ..core.nodes.execution import execution_node
            
            state: KortexState = {
                "user_input": f"run workflow {workflow.name}",
                "project_id": workflow.project_id,
                "task_plan": {
                    "intent": f"Execute workflow: {workflow.name}",
                    "tasks": workflow.steps,
                    "confidence": 1.0
                },
                "llm_passes": 0,
                "routing_path": RoutingPath.FAST,
                "intent_type": "execute"
            }
            
            result_state = await execution_node(state)
            
            return {
                "workflow_id": workflow_id,
                "name": workflow.name,
                "results": result_state.get("execution_results", [])
            }
    
    async def promote_to_global(self, workflow_id: str):
        """Make a workflow global"""
        async with get_session() as session:
            await crud.update_workflow(session, workflow_id, is_global=True, project_id=None)
    
    async def list_workflows(self, project_id: str = None, global_only: bool = False):
        """List workflows"""
        async with get_session() as session:
            workflows = await crud.get_workflows(session, project_id, global_only)
            for workflow in workflows:
                if isinstance(workflow.steps, str):
                    try:
                        workflow.steps = json.loads(workflow.steps)
                    except Exception:
                        workflow.steps = []
            return workflows

    def speak(self, text: str):
        """Convert text to speech."""
        if not PYTTSX3_AVAILABLE or not self.voice_engine:
            logger.warning("Text-to-speech not available (pyttsx3 not installed)")
            return
        self.voice_engine.say(text)
        self.voice_engine.runAndWait()

    def listen(self) -> str:
        """Listen for voice commands."""
        if not SPEECH_RECOGNITION_AVAILABLE or not self.recognizer:
            logger.warning("Speech recognition not available (speech_recognition not installed)")
            return ""
        try:
            import speech_recognition as sr
            with sr.Microphone() as source:
                self.speak("Listening...")
                audio = self.recognizer.listen(source)
                command = self.recognizer.recognize_google(audio)
                return command.lower()
        except Exception as e:
            logger.error(f"Speech recognition error: {e}")
            if SPEECH_RECOGNITION_AVAILABLE:
                import speech_recognition as sr
                if isinstance(e, sr.UnknownValueError):
                    self.speak("Sorry, I did not understand that.")
            return ""

    async def execute_voice_command(self):
        """Execute a workflow based on voice command."""
        command = self.listen()
        if "run workflow" in command:
            workflow_name = command.replace("run workflow", "").strip()
            workflows = await self.list_workflows()
            for workflow in workflows:
                if workflow.name.lower() == workflow_name:
                    await self.run_workflow(workflow.id)
                    self.speak(f"Workflow {workflow_name} executed successfully.")
                    return
            self.speak(f"Workflow {workflow_name} not found.")

    def organize_files(self, directory: str):
        """Organize files in a directory by file type."""
        if not os.path.exists(directory):
            self.speak("Directory does not exist.")
            return

        for filename in os.listdir(directory):
            file_path = os.path.join(directory, filename)
            if os.path.isfile(file_path):
                file_type = filename.split('.')[-1]
                target_dir = os.path.join(directory, file_type)
                os.makedirs(target_dir, exist_ok=True)
                shutil.move(file_path, os.path.join(target_dir, filename))
        self.speak("Files organized successfully.")

    def track_file_activity(self, log_file: str, action: str, file_path: str):
        """Log file activity (opened/edited)."""
        with open(log_file, "a") as log:
            log.write(f"{action}: {file_path}\n")

workflow_engine = WorkflowEngine()
