/**
 * API Client Service for AgentForge
 * Provides typed async functions for all backend interactions
 */

const API_BASE = '/api';

function getAuthHeaders(): Record<string, string> {
  const token = localStorage.getItem('agentforge-auth-token');
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
}

/**
 * Custom error class for API errors
 */
export class ApiError extends Error {
  constructor(
    public status: number,
    public statusText: string,
    message: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

/**
 * Generic GET request
 */
export async function get<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'GET',
    headers: getAuthHeaders(),
  });

  if (response.status === 401 && !path.startsWith('/auth/')) {
    localStorage.removeItem('agentforge-auth-token');
    window.location.href = '/login';
    throw new ApiError(401, 'Unauthorized', 'Session expired');
  }

  if (!response.ok) {
    throw new ApiError(
      response.status,
      response.statusText,
      `GET ${path} failed: ${response.statusText}`,
    );
  }

  return response.json();
}

/**
 * Generic POST request
 */
export async function post<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: body ? JSON.stringify(body) : undefined,
  });

  if (response.status === 401 && !path.startsWith('/auth/')) {
    localStorage.removeItem('agentforge-auth-token');
    window.location.href = '/login';
    throw new ApiError(401, 'Unauthorized', 'Session expired');
  }

  if (!response.ok) {
    throw new ApiError(
      response.status,
      response.statusText,
      `POST ${path} failed: ${response.statusText}`,
    );
  }

  return response.json();
}

/**
 * Generic PATCH request
 */
export async function patch<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'PATCH',
    headers: getAuthHeaders(),
    body: body ? JSON.stringify(body) : undefined,
  });

  if (response.status === 401 && !path.startsWith('/auth/')) {
    localStorage.removeItem('agentforge-auth-token');
    window.location.href = '/login';
    throw new ApiError(401, 'Unauthorized', 'Session expired');
  }

  if (!response.ok) {
    throw new ApiError(
      response.status,
      response.statusText,
      `PATCH ${path} failed: ${response.statusText}`,
    );
  }

  return response.json();
}

/**
 * Generic DELETE request
 */
export async function del(path: string): Promise<void> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'DELETE',
    headers: getAuthHeaders(),
  });

  if (response.status === 401 && !path.startsWith('/auth/')) {
    localStorage.removeItem('agentforge-auth-token');
    window.location.href = '/login';
    throw new ApiError(401, 'Unauthorized', 'Session expired');
  }

  if (!response.ok) {
    throw new ApiError(
      response.status,
      response.statusText,
      `DELETE ${path} failed: ${response.statusText}`,
    );
  }
}

/**
 * Task Management APIs
 */

export interface TaskFilters {
  sprintId?: string;
  status?: string;
  assignee?: string;
  priority?: string;
}

export interface TaskData {
  title: string;
  description?: string;
  sprintId?: string;
  status?: string;
  priority?: string;
  storyPoints?: number;
  assignee?: string;
}

export interface Task extends TaskData {
  id: string;
  progress?: number;
  subtaskTotal?: number;
  subtaskDone?: number;
  createdAt: string;
  updatedAt: string;
}

// Backend returns snake_case; map to camelCase
interface BackendTask {
  id: string;
  title: string;
  description?: string;
  status?: string;
  priority?: string;
  story_points?: number;
  sprint_id?: string;
  assignee?: string;
  model_used?: string;
  parent_id?: string;
  progress?: number;
  subtask_total?: number;
  subtask_done?: number;
  created_at: string;
  updated_at: string;
}

function mapTask(t: BackendTask): Task {
  return {
    id: t.id,
    title: t.title,
    description: t.description,
    status: t.status,
    priority: t.priority,
    storyPoints: t.story_points,
    sprintId: t.sprint_id,
    assignee: t.assignee,
    progress: t.progress ?? 0,
    subtaskTotal: t.subtask_total ?? 0,
    subtaskDone: t.subtask_done ?? 0,
    createdAt: t.created_at,
    updatedAt: t.updated_at,
  };
}

// Backend sends snake_case; convert outgoing camelCase to snake_case
function toBackendTask(data: Partial<TaskData>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  if (data.title !== undefined) out.title = data.title;
  if (data.description !== undefined) out.description = data.description;
  if (data.status !== undefined) out.status = data.status;
  if (data.priority !== undefined) {
    const priorityMap: Record<string, number> = { low: 4, medium: 3, high: 2, critical: 1 };
    out.priority = typeof data.priority === 'string' ? (priorityMap[data.priority] ?? 3) : data.priority;
  }
  if (data.storyPoints !== undefined) out.story_points = data.storyPoints;
  if (data.sprintId !== undefined) out.sprint_id = data.sprintId;
  if (data.assignee !== undefined) out.assignee = data.assignee;
  return out;
}

export async function fetchTasks(filters?: TaskFilters): Promise<Task[]> {
  const params = new URLSearchParams();
  if (filters) {
    if (filters.status) params.append('status', filters.status);
    if (filters.assignee) params.append('assignee', filters.assignee);
    if (filters.sprintId) params.append('sprint_id', filters.sprintId);
  }
  const query = params.toString() ? `?${params.toString()}` : '';
  // Backend returns { items: [...], total, page, page_size }
  const resp = await get<{ items: BackendTask[]; total: number }>(`/tasks/${query}`);
  return resp.items.map(mapTask);
}

export async function fetchTask(id: string): Promise<Task> {
  const raw = await get<BackendTask>(`/tasks/${id}`);
  return mapTask(raw);
}

export async function createTask(data: TaskData): Promise<Task> {
  const raw = await post<BackendTask>('/tasks/', toBackendTask(data));
  return mapTask(raw);
}

export async function updateTask(id: string, data: Partial<TaskData>): Promise<Task> {
  const raw = await patch<BackendTask>(`/tasks/${id}`, toBackendTask(data));
  return mapTask(raw);
}

export async function deleteTask(id: string): Promise<void> {
  return del(`/tasks/${id}`);
}

export async function moveTask(id: string, newStatus: string): Promise<Task> {
  const raw = await post<BackendTask>(`/tasks/${id}/move`, { new_status: newStatus });
  return mapTask(raw);
}

/**
 * Sprint Management APIs
 */

export interface SprintData {
  name: string;
  description?: string;
  startDate?: string;
  endDate?: string;
}

export interface Sprint {
  id: string;
  name: string;
  goal?: string;
  status: string;
  startDate: string;
  endDate: string;
  createdAt: string;
  updatedAt: string;
}

interface BackendSprint {
  id: string;
  name: string;
  goal?: string;
  status: string;
  start_date?: string;
  end_date?: string;
  created_at: string;
  updated_at: string;
}

interface SprintListResponse {
  items: BackendSprint[];
  total: number;
  page: number;
  page_size: number;
}

function mapSprint(s: BackendSprint): Sprint {
  return {
    id: s.id,
    name: s.name,
    goal: s.goal,
    status: s.status,
    startDate: s.start_date ?? '',
    endDate: s.end_date ?? '',
    createdAt: s.created_at,
    updatedAt: s.updated_at,
  };
}

export async function fetchSprints(): Promise<Sprint[]> {
  const resp = await get<SprintListResponse>('/sprints/');
  return resp.items.map(mapSprint);
}

export async function createSprint(data: SprintData): Promise<Sprint> {
  const payload = {
    name: data.name,
    goal: data.description || undefined,
    start_date: data.startDate,
    end_date: data.endDate,
  };
  const raw = await post<BackendSprint>('/sprints/', payload);
  return mapSprint(raw);
}

export async function updateSprint(id: string, data: Partial<SprintData>): Promise<Sprint> {
  // Backend expects snake_case
  const payload: Record<string, unknown> = {};
  if (data.name !== undefined) payload.name = data.name;
  if (data.description !== undefined) payload.goal = data.description;
  if (data.startDate !== undefined) payload.start_date = data.startDate;
  if (data.endDate !== undefined) payload.end_date = data.endDate;
  const raw = await patch<BackendSprint>(`/sprints/${id}`, payload);
  return mapSprint(raw);
}

export async function deleteSprint(id: string): Promise<void> {
  return del(`/sprints/${id}`);
}

export async function startSprint(id: string): Promise<Sprint> {
  const raw = await post<BackendSprint>(`/sprints/${id}/start`, {});
  return mapSprint(raw);
}

export async function completeSprint(id: string): Promise<Sprint> {
  const raw = await post<BackendSprint>(`/sprints/${id}/complete`, {});
  return mapSprint(raw);
}

/**
 * Skill Matrix APIs
 */

// Backend returns: { matrix: { model: { skill: score } }, last_calibrated }
export interface SkillMatrixResponse {
  matrix: Record<string, Record<string, number>>;
  last_calibrated: string | null;
}

// Flattened entry for UI consumption
export interface SkillMatrixEntry {
  skillId: string;
  agentId: string;
  proficiency: number;
  lastUpdated: string;
}

export async function fetchSkillMatrix(): Promise<SkillMatrixEntry[]> {
  const resp = await get<SkillMatrixResponse>('/skills/matrix');
  const entries: SkillMatrixEntry[] = [];
  for (const [model, skills] of Object.entries(resp.matrix)) {
    for (const [skill, score] of Object.entries(skills)) {
      entries.push({
        agentId: model,
        skillId: skill,
        proficiency: score,
        lastUpdated: resp.last_calibrated ?? '',
      });
    }
  }
  return entries;
}

export interface CalibrationRequest {
  model_name?: string;
}

export async function triggerCalibration(request: CalibrationRequest): Promise<{ success: boolean; message: string }> {
  return post<{ success: boolean; message: string }>('/skills/calibrate', request);
}

/**
 * Memory Management APIs
 */

// Matches backend MemoryStats response
export interface MemoryStats {
  total_entries: number;
  by_type: Record<string, number>;
  avg_relevance: number;
  oldest_entry: string | null;
  storage_efficiency: number;
}

export async function fetchMemoryStats(): Promise<MemoryStats> {
  return get<MemoryStats>('/memory/stats');
}

export interface MemorySearchResult {
  id: string;
  content: string;
  type: string;
  score: number;
  timestamp: string;
}

export async function searchMemory(
  query: string,
  type?: string,
  topK?: number,
): Promise<MemorySearchResult[]> {
  return post<MemorySearchResult[]>('/memory/search', {
    query,
    memory_type: type,
    top_k: topK ?? 5,
  });
}

export interface MemoryCreateData {
  content: string;
  memory_type: string;
  relevance_score?: number;
}

// Backend response for a stored memory entry
interface BackendMemoryResponse {
  id: string;
  memory_type: string;
  content: string;
  relevance_score: number;
  created_at: string;
  accessed_at: string;
  access_count: number;
}

export async function createMemory(data: MemoryCreateData): Promise<BackendMemoryResponse> {
  return post<BackendMemoryResponse>('/memory/', {
    content: data.content,
    memory_type: data.memory_type,
    relevance_score: data.relevance_score ?? 0.5,
  });
}

export async function deleteMemory(id: string): Promise<void> {
  return del(`/memory/${id}`);
}

export async function clearAllMemory(): Promise<void> {
  return del('/memory/');
}

/**
 * Chat/LLM APIs
 */

export interface ChatMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
}

export interface ChatResponse {
  id: string;
  content: string;
  model: string;
  tokensUsed: number;
  timestamp: string;
}

export async function sendChatMessage(
  messages: ChatMessage[],
  model?: string,
  maxTokens?: number,
): Promise<ChatResponse> {
  return post<ChatResponse>('/chat', {
    messages,
    model,
    maxTokens,
  });
}

/**
 * Auth APIs
 */

export interface LoginRequest { email: string; password: string }
export interface RegisterRequest { email: string; password: string; display_name: string }
export interface AuthUser {
  id: string;
  email: string;
  display_name: string;
  nickname?: string;
  role: 'admin' | 'developer' | 'viewer';
  is_active: boolean;
  created_at: string;
}
export interface AuthTokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: AuthUser;
}

export async function login(data: LoginRequest): Promise<AuthTokenResponse> {
  return post<AuthTokenResponse>('/auth/login', data);
}

export async function register(data: RegisterRequest): Promise<AuthTokenResponse> {
  return post<AuthTokenResponse>('/auth/register', data);
}

export async function getMe(): Promise<AuthUser> {
  return get<AuthUser>('/auth/me');
}

export async function fetchUsers(): Promise<AuthUser[]> {
  return get<AuthUser[]>('/users/');
}

/**
 * Brainstorm APIs
 */

interface BackendBrainstormSession {
  id: string;
  title: string;
  topic: string;
  context?: string;
  phase: string;
  size: string;
  max_rounds: number;
  current_round: number;
  created_by?: string;
  created_at: string;
  updated_at: string;
  idea_count: number;
}

interface BackendBrainstormIdea {
  id: string;
  session_id: string;
  content: string;
  source: string;
  author_id?: string;
  author_nickname?: string;
  round_number: number;
  idea_type: string;
  impact_score: number | null;
  feasibility_score: number | null;
  novelty_score: number | null;
  score_count: number;
  group_label?: string;
  is_combined: boolean;
  parent_idea_id?: string;
  critique_flag?: string;
  critique_reason?: string;
  created_at: string;
}

export interface BrainstormSession {
  id: string;
  title: string;
  topic: string;
  context?: string;
  phase: string;
  size: string;
  maxRounds: number;
  currentRound: number;
  createdBy?: string;
  createdAt: string;
  updatedAt: string;
  ideaCount: number;
}

export interface BrainstormIdea {
  id: string;
  sessionId: string;
  content: string;
  source: string;
  authorId?: string;
  authorNickname?: string;
  roundNumber: number;
  ideaType: string;
  impactScore: number | null;
  feasibilityScore: number | null;
  noveltyScore: number | null;
  scoreCount: number;
  groupLabel?: string;
  isCombined: boolean;
  parentIdeaId?: string;
  critiqueFlag?: string;
  critiqueReason?: string;
  createdAt: string;
}

export interface BrainstormSessionDetail extends BrainstormSession {
  ideas: BrainstormIdea[];
}

function mapBrainstormSession(s: BackendBrainstormSession): BrainstormSession {
  return {
    id: s.id,
    title: s.title,
    topic: s.topic,
    context: s.context,
    phase: s.phase,
    size: s.size,
    maxRounds: s.max_rounds,
    currentRound: s.current_round,
    createdBy: s.created_by,
    createdAt: s.created_at,
    updatedAt: s.updated_at,
    ideaCount: s.idea_count,
  };
}

function mapBrainstormIdea(i: BackendBrainstormIdea): BrainstormIdea {
  return {
    id: i.id,
    sessionId: i.session_id,
    content: i.content,
    source: i.source,
    authorId: i.author_id,
    authorNickname: i.author_nickname,
    roundNumber: i.round_number,
    ideaType: i.idea_type ?? 'new',
    impactScore: i.impact_score ?? null,
    feasibilityScore: i.feasibility_score ?? null,
    noveltyScore: i.novelty_score ?? null,
    scoreCount: i.score_count ?? 0,
    groupLabel: i.group_label,
    isCombined: i.is_combined,
    parentIdeaId: i.parent_idea_id,
    critiqueFlag: i.critique_flag,
    critiqueReason: i.critique_reason,
    createdAt: i.created_at,
  };
}

export async function fetchBrainstormSessions(): Promise<BrainstormSession[]> {
  const resp = await get<{ items: BackendBrainstormSession[]; total: number }>('/brainstorm/');
  return resp.items.map(mapBrainstormSession);
}

export async function getBrainstormSession(id: string): Promise<BrainstormSessionDetail> {
  const resp = await get<BackendBrainstormSession & { ideas: BackendBrainstormIdea[] }>(`/brainstorm/${id}`);
  return {
    ...mapBrainstormSession(resp),
    ideas: resp.ideas.map(mapBrainstormIdea),
  };
}

export async function createBrainstormSession(data: {
  title: string;
  topic: string;
  context?: string;
  size?: string;
}): Promise<BrainstormSession> {
  const resp = await post<BackendBrainstormSession>('/brainstorm/', data);
  return mapBrainstormSession(resp);
}

export async function addBrainstormIdea(
  sessionId: string,
  content: string,
  authorId?: string,
  authorNickname?: string,
  ideaType?: string,
  parentIdeaId?: string,
): Promise<BrainstormIdea> {
  const resp = await post<BackendBrainstormIdea>(`/brainstorm/${sessionId}/ideas`, {
    content,
    source: 'human',
    author_id: authorId,
    author_nickname: authorNickname,
    idea_type: ideaType ?? 'new',
    parent_idea_id: parentIdeaId,
  });
  return mapBrainstormIdea(resp);
}

export async function generateBrainstormIdeas(
  sessionId: string,
  models?: string[],
  focus?: string,
): Promise<{ round: number; ideasGenerated: number; ideas: BrainstormIdea[] }> {
  const resp = await post<{
    round: number;
    ideas_generated: number;
    ideas: BackendBrainstormIdea[];
  }>(`/brainstorm/${sessionId}/generate`, { models, focus });
  return {
    round: resp.round,
    ideasGenerated: resp.ideas_generated,
    ideas: resp.ideas.map(mapBrainstormIdea),
  };
}

export async function voteBrainstormIdea(
  sessionId: string,
  ideaId: string,
  direction: 'up' | 'down',
): Promise<BrainstormIdea> {
  const resp = await patch<BackendBrainstormIdea>(`/brainstorm/${sessionId}/ideas/${ideaId}/vote`, { direction });
  return mapBrainstormIdea(resp);
}

export async function groupBrainstormIdea(
  sessionId: string,
  ideaId: string,
  groupLabel: string,
): Promise<BrainstormIdea> {
  const resp = await patch<BackendBrainstormIdea>(`/brainstorm/${sessionId}/ideas/${ideaId}`, { group_label: groupLabel });
  return mapBrainstormIdea(resp);
}

export async function combineBrainstormIdeas(
  sessionId: string,
  ideaIds: string[],
  combinedContent: string,
): Promise<BrainstormIdea> {
  const resp = await post<BackendBrainstormIdea>(`/brainstorm/${sessionId}/combine`, {
    idea_ids: ideaIds,
    combined_content: combinedContent,
  });
  return mapBrainstormIdea(resp);
}

export async function updateBrainstormSession(
  id: string,
  data: { title?: string; phase?: string },
): Promise<BrainstormSession> {
  const resp = await patch<BackendBrainstormSession>(`/brainstorm/${id}`, data);
  return mapBrainstormSession(resp);
}

export async function deleteBrainstormSession(id: string): Promise<void> {
  return del(`/brainstorm/${id}`);
}

export async function frameSession(sessionId: string): Promise<{ questions: string[] }> {
  return post<{ questions: string[] }>(`/brainstorm/${sessionId}/frame`);
}

export async function autoClusterSession(sessionId: string): Promise<{ clusters: Record<string, string[]>; ideasUpdated: number }> {
  const resp = await post<{ clusters: Record<string, string[]>; ideas_updated: number }>(`/brainstorm/${sessionId}/auto-cluster`);
  return { clusters: resp.clusters, ideasUpdated: resp.ideas_updated };
}

export interface CritiqueResult {
  cluster_critiques: Record<string, {
    reality_check: string;
    right_tool: string;
    opportunity_cost: string;
    who_uses_it: string;
    verdict: string;
    summary: string;
  }>;
  idea_flags: Record<string, { flag: string; reason: string }>;
  flagged: { kill: number; challenge: number; defend: number };
}

export async function critiqueSession(sessionId: string): Promise<CritiqueResult> {
  return post<CritiqueResult>(`/brainstorm/${sessionId}/critique`);
}

export interface ConvertResult {
  created: number;
  tasks: { id: string; title: string; status: string; brainstorm_idea_id: string | null }[];
}

export async function convertIdeasToTasks(
  sessionId: string,
  ideaIds: string[],
  sprintId?: string,
  defaultPriority?: number,
): Promise<ConvertResult> {
  return post<ConvertResult>(`/brainstorm/${sessionId}/convert`, {
    idea_ids: ideaIds,
    sprint_id: sprintId,
    default_priority: defaultPriority ?? 3,
  });
}

export async function evaluateIdea(
  sessionId: string,
  ideaId: string,
  scores: { impact: number; feasibility: number; novelty: number },
): Promise<BrainstormIdea> {
  const resp = await post<BackendBrainstormIdea>(`/brainstorm/${sessionId}/ideas/${ideaId}/evaluate`, scores);
  return mapBrainstormIdea(resp);
}

export async function aiEvaluateSession(sessionId: string): Promise<{ evaluated: number; totalIdeas: number }> {
  const resp = await post<{ evaluated: number; total_ideas: number }>(`/brainstorm/${sessionId}/ai-evaluate`);
  return { evaluated: resp.evaluated, totalIdeas: resp.total_ideas };
}

export async function synthesizeSession(sessionId: string): Promise<BrainstormIdea[]> {
  const resp = await post<{ proposals: BackendBrainstormIdea[] }>(`/brainstorm/${sessionId}/synthesize`);
  return resp.proposals.map(mapBrainstormIdea);
}

// ─── Chat Messages ──────────────────────────────────────────────────────────

interface BackendChatMessage {
  id: string;
  role: string;
  content: string;
  model: string | null;
  author_id: string | null;
  author_nickname: string | null;
  timestamp: string;
  tokens: { input: number; output: number };
}

export interface ChatMessageAPI {
  id: string;
  role: string;
  content: string;
  model?: string;
  authorId?: string;
  authorNickname?: string;
  timestamp: string;
  tokens?: { input: number; output: number };
}

function mapChatMessage(m: BackendChatMessage): ChatMessageAPI {
  return {
    id: m.id,
    role: m.role,
    content: m.content,
    model: m.model || undefined,
    authorId: m.author_id || undefined,
    authorNickname: m.author_nickname || undefined,
    timestamp: m.timestamp,
    tokens: m.tokens,
  };
}

export async function fetchChatMessages(): Promise<ChatMessageAPI[]> {
  const resp = await get<{ items: BackendChatMessage[] }>('/chat/messages');
  return resp.items.map(mapChatMessage);
}

// ─── Model Metrics ──────────────────────────────────────────────────────────

export interface ModelMetricsData {
  model: string;
  totalTasks: number;
  successRate: number;
  avgLatencyMs: number;
  totalCost: number;
  totalTokens: number;
}

export interface CostHistoryEntry {
  date: string;
  opus: number;
  sonnet: number;
  haiku: number;
}

export interface ModelMetricsResponse {
  models: ModelMetricsData[];
  costHistory: CostHistoryEntry[];
}

export async function fetchModelMetrics(): Promise<ModelMetricsResponse> {
  return get<ModelMetricsResponse>('/models/metrics');
}

// ─── Chat Messages (continued) ──────────────────────────────────────────────

export async function postChatMessage(data: {
  role: string;
  content: string;
  model?: string;
  author_id?: string;
  author_nickname?: string;
}): Promise<ChatMessageAPI> {
  const resp = await post<BackendChatMessage>('/chat/messages', data);
  return mapChatMessage(resp);
}

// ─── Dashboard Metrics ──────────────────────────────────────────────────────

export interface DashboardMetrics {
  task_summary: {
    total: number
    by_status: Record<string, number>
    by_priority: Record<string, number>
    avg_story_points: number
    completion_rate: number
  }
  velocity: {
    tasks_done_last_7d: number
    tasks_done_last_30d: number
    story_points_done_last_7d: number
    story_points_done_last_30d: number
    avg_cycle_time_hours: number
  }
  sprint_health: {
    active_sprint: string | null
    sprint_progress: number
    tasks_in_sprint: number
    done_in_sprint: number
  }
  agent_activity: {
    total_agents: number
    active_agents: number
    total_chat_messages: number
    agent_messages_last_24h: number
  }
  brainstorm_stats: {
    total_sessions: number
    total_ideas: number
    avg_ideas_per_session: number
  }
}

export async function fetchDashboardMetrics(): Promise<DashboardMetrics> {
  return get<DashboardMetrics>('/metrics/dashboard')
}

// ─── Observation Bus ─────────────────────────────────────────────────────────

export interface AgentObservation {
  id: string;
  agentId: string;
  agentModel: string;
  observationType: string;
  topic: string;
  content: string;
  confidence: number;
  taskId: string | null;
  metadataJson: string | null;
  createdAt: string;
}

export interface ObservationStats {
  totalObservations: number;
  byType: Record<string, number>;
  byModel: Record<string, number>;
  byTopic: Record<string, number>;
  recentObservations: AgentObservation[];
}

interface BackendObservation {
  id: string;
  agent_id: string;
  agent_model: string;
  observation_type: string;
  topic: string;
  content: string;
  confidence: number;
  task_id: string | null;
  metadata_json: string | null;
  created_at: string;
}

interface BackendObservationStats {
  total_observations: number;
  by_type: Record<string, number>;
  by_model: Record<string, number>;
  by_topic: Record<string, number>;
  recent_observations: BackendObservation[];
}

function mapObservation(o: BackendObservation): AgentObservation {
  return {
    id: o.id,
    agentId: o.agent_id,
    agentModel: o.agent_model,
    observationType: o.observation_type,
    topic: o.topic,
    content: o.content,
    confidence: o.confidence,
    taskId: o.task_id,
    metadataJson: o.metadata_json,
    createdAt: o.created_at,
  };
}

export async function fetchObservations(params?: {
  topic?: string;
  agentModel?: string;
  observationType?: string;
  hours?: number;
  limit?: number;
}): Promise<AgentObservation[]> {
  const query = new URLSearchParams();
  if (params?.topic) query.set('topic', params.topic);
  if (params?.agentModel) query.set('agent_model', params.agentModel);
  if (params?.observationType) query.set('observation_type', params.observationType);
  if (params?.hours) query.set('hours', String(params.hours));
  if (params?.limit) query.set('limit', String(params.limit));
  const qs = query.toString();
  const data = await get<BackendObservation[]>(`/observations/${qs ? `?${qs}` : ''}`);
  return data.map(mapObservation);
}

export async function fetchObservationStats(hours?: number): Promise<ObservationStats> {
  const qs = hours ? `?hours=${hours}` : '';
  const data = await get<BackendObservationStats>(`/observations/stats${qs}`);
  return {
    totalObservations: data.total_observations,
    byType: data.by_type,
    byModel: data.by_model,
    byTopic: data.by_topic,
    recentObservations: data.recent_observations.map(mapObservation),
  };
}

export async function fetchObservationTopics(): Promise<string[]> {
  return get<string[]>('/observations/topics');
}

// ─── Settings APIs ───────────────────────────────────────────────────────────

export interface AppSettingsData {
  modelConfigs: { model: string; enabled: boolean; maxCostPerTask: number; maxTokens: number }[];
  memoryPolicy: {
    workingMemoryTtlHours: number;
    episodicMemoryMaxEntries: number;
    semanticMemoryEnabled: boolean;
    autoConsolidation: boolean;
  };
  approvalGate: {
    requireApprovalAboveCost: number;
    requireApprovalForDeploy: boolean;
    requireApprovalForExternal: boolean;
    autoApproveKnownPatterns: boolean;
  };
}

export async function fetchSettings(): Promise<AppSettingsData> {
  return get<AppSettingsData>('/settings/');
}

export async function saveSettings(data: AppSettingsData): Promise<AppSettingsData> {
  const response = await fetch(`${API_BASE}/settings/`, {
    method: 'PUT',
    headers: getAuthHeaders(),
    body: JSON.stringify(data),
  });
  if (response.status === 401) {
    localStorage.removeItem('agentforge-auth-token');
    window.location.href = '/login';
    throw new ApiError(401, 'Unauthorized', 'Session expired');
  }
  if (!response.ok) throw new ApiError(response.status, response.statusText, 'Save failed');
  return response.json();
}
