"""
Task Engine - Core execution loop with Devil's Advocate interception.
"""

import logging
from typing import Dict, Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import Task
from app.services.human_gateway import ApprovalGate, GateAction, ApprovalStatus
from app.router.adaptive_router import route_task

logger = logging.getLogger(__name__)


async def execute_task_with_debate(
    task: Task,
    initial_solution: str,
    db_session: AsyncSession,
    approval_gate: ApprovalGate,
) -> str:
    """
    Execute a task, applying Devil's Advocate Mode for Architectural/Design tasks
    before requesting HitL approval.
    """
    final_solution = initial_solution
    description_lower = (task.description or "").lower()
    
    # Check if task requires debate (Architectural/Design tasks)
    is_architectural = "architecture" in description_lower or "design" in description_lower
    
    if is_architectural:
        logger.info("Task %s identified as Architectural. Triggering Devil's Advocate.", task.id)
        
        # 1. Ask Devil's Advocate Persona for critique (Mocked LLM call)
        critique = f"[DevilsAdvocate] The proposed solution for '{task.title}' has potential scalability bottlenecks and lacks security considerations."
        logger.info("Critique received: %s", critique)
        
        # 2. Original Agent modifies/defends (Mocked LLM call)
        defense = "[FeatureDeveloper] I have updated the design to include horizontal scaling and zero-trust auth based on the critique."
        logger.info("Defense received: %s", defense)
        
        # 3. Synthesize debate
        final_solution = f"=== ORIGINAL ===\n{initial_solution}\n\n=== CRITIQUE ===\n{critique}\n\n=== DEFENSE/UPDATE ===\n{defense}"
        
        # Store debate transcript in memory (placeholder logic)
        logger.info("Debate transcript stored in episodic memory for task %s.", task.id)

    # Intercept before taking action using Human-in-the-Loop gateway
    approval_req = await approval_gate.request_approval(
        GateAction.CODE_EXECUTION,
        context={"task_id": str(task.id), "proposed_solution": final_solution}
    )
    
    if approval_req.status in (ApprovalStatus.APPROVED, ApprovalStatus.AUTO_APPROVED):
        logger.info("Task %s solution approved.", task.id)
        return final_solution
    else:
        logger.warning("Task %s solution rejected by human.", task.id)
        return "Task rejected."
