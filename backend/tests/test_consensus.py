import pytest
from app.core.consensus import resolve_consensus

@pytest.mark.asyncio
async def test_resolve_consensus():
    agent_responses = {
        "feature_developer": "Use JWT with refresh tokens.",
        "security_auditor": "Critique: Must implement CSRF tokens."
    }
    task_desc = "Implement authentication system"
    
    result = await resolve_consensus(task_desc, agent_responses)
    
    assert "Consensus reached" in result
    assert "feature_developer" in result
    assert "security_auditor" in result
    assert "[Synthesized by opus]" in result
