from ..state import KortexState
from ...storage.personalities import get_personality, format_with_personality


async def response_formatter_node(state: KortexState) -> KortexState:
    """Format response with personality styling"""
    
    personality_preset = state.get("personality_preset", "jarvis")
    personality = get_personality(personality_preset)
    
    # Get raw response
    raw_response = state.get("response", "")
    
    # Check for errors
    if state.get("error"):
        raw_response = f"Error: {state['error']}"
        
    # Check for pending permissions
    if state.get("permissions_pending"):
        pending = state["permissions_pending"]
        raw_response = _format_permission_request(pending, personality)
        
    # Check execution results
    if state.get("execution_results"):
        results = state["execution_results"]
        if not raw_response:
            raw_response = _format_execution_results(results)
            
    # Apply personality formatting
    formatted = format_with_personality(raw_response, personality_preset, {
        "project_name": state.get("project_context", {}).get("name"),
        "time_of_day": _get_time_of_day()
    })
    
    return {**state, "response": formatted}


def _format_permission_request(pending: list, personality) -> str:
    """Format permission approval requests"""
    lines = [f"Authorization required for {len(pending)} action(s):"]
    for p in pending:
        tier_label = {1: "SAFE", 2: "PROJECT", 3: "SYSTEM"}[p["tier"]]
        lines.append(f"  [{tier_label}] {p['description']}")
    lines.append("\nApprove? (y/n/details)")
    return "\n".join(lines)


def _format_execution_results(results: list) -> str:
    """Format execution results for display"""
    successful = [r for r in results if r.get("success")]
    failed = [r for r in results if not r.get("success")]
    
    if not failed:
        return f"Completed {len(successful)} task(s) successfully."
    else:
        return f"Completed {len(successful)}, {len(failed)} failed."


def _get_time_of_day() -> str:
    from datetime import datetime
    hour = datetime.now().hour
    if hour < 12:
        return "morning"
    elif hour < 17:
        return "afternoon"
    else:
        return "evening"
