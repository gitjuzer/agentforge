"""Pydantic schemas for brainstorming sessions."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class BrainstormSessionCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    topic: str = Field(..., min_length=1)
    context: Optional[str] = None
    size: str = Field(default="medium", pattern="^(small|medium|large)$")


class BrainstormSessionUpdate(BaseModel):
    title: Optional[str] = None
    phase: Optional[str] = None


class BrainstormIdeaCreate(BaseModel):
    content: str = Field(..., min_length=1)
    source: str = Field(default="human", pattern="^(human|opus|sonnet|haiku)$")
    author_id: Optional[str] = None
    author_nickname: Optional[str] = None
    parent_idea_id: Optional[str] = None
    idea_type: str = Field(default="new", pattern="^(new|build_on|generalize|combine)$")


class BrainstormIdeaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    content: str
    source: str
    round_number: int
    votes: int = 0
    group_label: Optional[str] = None
    is_combined: bool = False
    parent_idea_id: Optional[str] = None
    idea_type: str = "new"
    impact_score: Optional[float] = None
    feasibility_score: Optional[float] = None
    novelty_score: Optional[float] = None
    score_count: int = 0
    created_at: str


class BrainstormSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    topic: str
    context: Optional[str] = None
    method: str = "brainwriting"
    phase: str
    size: str
    max_rounds: int
    current_round: int
    created_by: Optional[str] = None
    created_at: str
    updated_at: str
    idea_count: int = 0


class BrainstormSessionDetail(BrainstormSessionResponse):
    ideas: list[BrainstormIdeaResponse] = []


class GenerateIdeasRequest(BaseModel):
    """Request AI agents to generate ideas for the session."""
    models: list[str] = Field(default=["opus", "sonnet", "haiku"])
    focus: Optional[str] = None


class EvaluateIdeaRequest(BaseModel):
    """Evaluate an idea on 3 criteria (0-10 scale)."""
    impact: float = Field(..., ge=0, le=10)
    feasibility: float = Field(..., ge=0, le=10)
    novelty: float = Field(..., ge=0, le=10)


class IdeaVoteRequest(BaseModel):
    direction: str = Field(..., pattern="^(up|down)$")


class IdeaGroupRequest(BaseModel):
    group_label: str = Field(..., min_length=1, max_length=100)


class MergeIdeasRequest(BaseModel):
    idea_ids: list[str] = Field(..., min_length=1)
    combined_content: str = Field(..., min_length=1)


class HMWResponse(BaseModel):
    """Response from the frame endpoint."""
    questions: list[str]
    ideas_created: int


class ClusterResponse(BaseModel):
    """Response from the auto-cluster endpoint."""
    clusters: dict[str, list[str]]  # label -> list of idea IDs
    ideas_updated: int


class SynthesizeResponse(BaseModel):
    """Response from the synthesize endpoint."""
    proposals: list[BrainstormIdeaResponse]
