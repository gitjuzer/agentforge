import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from app.services.task_engine import execute_task_with_debate
from app.models.database import Task
from app.services.human_gateway import ApprovalGate, GateAction, ApprovalRequest, ApprovalStatus


@pytest.mark.asyncio
async def test_execute_task_with_debate():
    # Setup
    task = Task(
        id=str(uuid4()),
        title="Implement Auth",
        description="Architecture design for OAuth2"
    )
    
    initial_solution = "Proposed OAuth2 solution."
    
    mock_db = AsyncMock()
    mock_gate = MagicMock(spec=ApprovalGate)
    
    mock_req = ApprovalRequest(
        action=GateAction.CODE_EXECUTION,
        status=ApprovalStatus.APPROVED
    )
    mock_gate.request_approval = AsyncMock(return_value=mock_req)
    
    # Execute
    result = await execute_task_with_debate(task, initial_solution, mock_db, mock_gate)
    
    # Verify
    assert "=== CRITIQUE ===" in result
    assert "=== DEFENSE/UPDATE ===" in result
    mock_gate.request_approval.assert_called_once()
    
    # Assert contextual information was passed
    args, kwargs = mock_gate.request_approval.call_args
    assert args[0] == GateAction.CODE_EXECUTION
    assert "proposed_solution" in kwargs["context"]
    assert "=== CRITIQUE ===" in kwargs["context"]["proposed_solution"]
