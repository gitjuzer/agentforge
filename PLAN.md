# AgentForge: SOTA LLM Agent for SWE Project Management

## Vision
An adaptive multi-model LLM agent system that manages software engineering projects using task management, testing, debugging, memory management, and skill-aware model routing — with a web UI and human-in-the-loop collaboration.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│                    Web UI (React)                     │
│  Dashboard │ Task Board │ Chat │ Metrics │ Settings   │
└──────────────────────┬──────────────────────────────┘
                       │ WebSocket + REST
┌──────────────────────▼──────────────────────────────┐
│              Orchestrator (Python/FastAPI)            │
│  ┌──────────┐ ┌───────────┐ ┌─────────────────────┐ │
│  │  Router   │ │  Skill    │ │  Human-in-the-Loop  │ │
│  │ (adaptive │ │  Detector │ │  Gateway            │ │
│  │  model    │ │  & Meter  │ │                     │ │
│  │  select)  │ └───────────┘ └─────────────────────┘ │
│  └──────────┘                                        │
│  ┌──────────────────────────────────────────────────┐│
│  │           Memory Management Layer                ││
│  │  Short-term │ Long-term │ Episodic │ Semantic    ││
│  └──────────────────────────────────────────────────┘│
│  ┌──────────────────────────────────────────────────┐│
│  │           Task Engine (Agile)                    ││
│  │  Sprint │ Kanban │ Backlog │ Estimation          ││
│  └──────────────────────────────────────────────────┘│
│  ┌──────────────────────────────────────────────────┐│
│  │           SWE Tool Suite                         ││
│  │  CodeGen │ Testing │ Debugging │ Review │ Deploy ││
│  └──────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────┘
```

---

## Core Modules

### 1. Adaptive Model Router
- **Task complexity scoring** (1-10) based on token count, reasoning depth, domain
- **Model tiers**: Opus (complex/architectural), Sonnet (standard dev), Haiku (fast/simple)
- **Cost/latency optimizer**: minimize cost while meeting quality threshold
- **Skill-based routing**: route to model with proven capability for task type
- **Fallback escalation**: Haiku → Sonnet → Opus on failure

### 2. Memory Management (with measurement)
- **Short-term**: Conversation context window management with summarization
- **Long-term**: Vector DB (ChromaDB) for persistent project knowledge
- **Episodic**: Task execution history with outcomes for learning
- **Semantic**: Code embeddings for codebase understanding
- **Measurement**: Track recall accuracy, retrieval latency, memory staleness

### 3. Skill Detection & Measurement
- **Benchmark suite**: Per-model capability profiles (coding, reasoning, planning, etc.)
- **Live calibration**: Track success rates by task type per model
- **Skill matrix**: Model × TaskType → confidence score
- **Degradation detection**: Alert when model performance drops

### 4. Task Management (Agile)
- **Sprint planning**: Auto-decompose epics into stories/tasks
- **Kanban board**: Visual task flow with WIP limits
- **Estimation**: Story points via model consensus
- **Retrospectives**: Auto-generated sprint summaries

### 5. SWE Tool Suite
- **Code generation** with test-first approach
- **Automated testing**: Unit, integration, E2E
- **Debugging**: Error analysis, stack trace parsing, fix suggestion
- **Code review**: Style, security, performance analysis
- **CI/CD integration**: GitHub Actions support

### 6. Human-in-the-Loop
- **Approval gates**: Configurable checkpoints requiring human sign-off
- **Override interface**: Human can redirect, reprioritize, or correct agent
- **Pair programming mode**: Real-time collaboration via chat
- **Feedback loop**: Human ratings improve model routing

### 7. Web UI
- **Dashboard**: Project overview, health metrics, cost tracking
- **Task board**: Drag-and-drop Kanban with filters
- **Chat interface**: Direct interaction with agent system
- **Metrics panel**: Model performance, memory stats, skill heatmaps
- **Settings**: Model config, memory policies, approval rules

---

## Tech Stack
- **Backend**: Python 3.12+, FastAPI, SQLAlchemy, Alembic
- **Frontend**: React 18+, TypeScript, TailwindCSS, Zustand
- **Database**: PostgreSQL (tasks/config), ChromaDB (vectors)
- **LLM**: Anthropic Claude API (Opus/Sonnet/Haiku)
- **Real-time**: WebSocket via FastAPI
- **Testing**: pytest, Vitest, Playwright
- **CI/CD**: GitHub Actions

---

## Subagent Task Allocation Strategy

### Principle: Weaker=Faster, optimize parallelism

| Model  | Strength              | Speed    | Cost   | Assigned Work                        |
|--------|-----------------------|----------|--------|--------------------------------------|
| Haiku  | Fast boilerplate      | Fastest  | Lowest | Config, schemas, models, boilerplate |
| Sonnet | Balanced dev          | Medium   | Medium | Core modules, APIs, components       |
| Opus   | Complex architecture  | Slowest  | High   | Router, skill detection, memory mgmt |

### Phase 1 Parallel Tasks (Sprint 0 - Scaffolding)

**Haiku agents (fast, parallel):**
1. Generate project directory structure and pyproject.toml
2. Create SQLAlchemy models (Task, Sprint, Model, SkillScore)
3. Create Pydantic schemas for API request/response
4. Generate React project scaffold with TailwindCSS
5. Write Dockerfile and docker-compose.yml

**Sonnet agents (medium, parallel):**
1. Implement FastAPI application skeleton with routers
2. Build task management CRUD endpoints
3. Create WebSocket handler for real-time updates
4. Implement React dashboard layout and routing
5. Write core test infrastructure (conftest, fixtures)

**Opus agents (deep, sequential/parallel where possible):**
1. Design adaptive model router with skill-based routing
2. Design memory management layer with measurement framework
3. Design skill detection and calibration system
4. Design human-in-the-loop approval gateway

---

## Agile Practices
- **TDD**: Tests written before implementation
- **CI**: All PRs require passing tests
- **Sprint cycles**: 2-week sprints with retrospectives
- **Definition of Done**: Tests pass, reviewed, documented, measured
- **Continuous measurement**: Every component reports metrics
