// ─── Auth ────────────────────────────────────────────────────────────────────

export type UserRole = 'admin' | 'developer' | 'viewer'

export interface AuthUser {
  id: string
  email: string
  displayName: string
  nickname?: string
  role: UserRole
  isActive: boolean
  createdAt: string
}

// ─── Task & Sprint ───────────────────────────────────────────────────────────

export type TaskStatus = 'backlog' | 'todo' | 'in_progress' | 'review' | 'done'
export type TaskPriority = 'low' | 'medium' | 'high' | 'critical'
export type ModelName = 'opus' | 'sonnet' | 'haiku' | 'auto'

export interface Task {
  id: string
  title: string
  description?: string
  status: TaskStatus
  priority: TaskPriority
  storyPoints: number
  assignedModel?: ModelName
  sprintId?: string
  assignee?: string
  assigneeId?: string
  progress: number
  subtaskTotal: number
  subtaskDone: number
  tags: string[]
  createdAt: string
  updatedAt: string
  completedAt?: string
}

export interface Sprint {
  id: string
  name: string
  goal?: string
  status: 'planning' | 'active' | 'review' | 'done'
  startDate: string
  endDate: string
  taskIds: string[]
  velocity?: number
  capacityPoints: number
}

// ─── Model & Skills ───────────────────────────────────────────────────────────

export interface ModelProfile {
  name: ModelName
  displayName: string
  contextWindow: number
  costPer1kInputTokens: number
  costPer1kOutputTokens: number
  enabled: boolean
  maxCostPerTask: number
  totalSpend: number
  totalTasks: number
  avgSuccessRate: number
}

export interface SkillScore {
  skillName: string
  model: ModelName
  score: number       // 0–100
  sampleCount: number
  lastUpdated: string
}

// ─── Chat ─────────────────────────────────────────────────────────────────────

export type MessageRole = 'user' | 'agent' | 'system'

export interface ChatMessage {
  id: string
  role: MessageRole
  content: string
  model?: ModelName
  timestamp: string
  taskId?: string
  thinking?: string
  tokens?: {
    input: number
    output: number
  }
}

export interface ChatSession {
  id: string
  title: string
  createdAt: string
  updatedAt: string
  messages: ChatMessage[]
  activeModel: ModelName
}

// ─── Memory ───────────────────────────────────────────────────────────────────

export type MemoryTier = 'working' | 'episodic' | 'semantic' | 'procedural'

export interface MemoryEntry {
  id: string
  tier: MemoryTier
  content: string
  source: string
  relevanceScore: number
  accessCount: number
  createdAt: string
  expiresAt?: string
  tags: string[]
}

// ─── Metrics ──────────────────────────────────────────────────────────────────

export interface ModelMetrics {
  model: ModelName
  period: string
  tasksCompleted: number
  tasksAttempted: number
  successRate: number
  avgResponseTime: number   // ms
  totalInputTokens: number
  totalOutputTokens: number
  totalCost: number
  skillBreakdown: Record<string, number>
}

export interface CostEntry {
  date: string
  model: ModelName
  cost: number
  tokens: number
}

// ─── Settings ─────────────────────────────────────────────────────────────────

export interface ModelConfig {
  model: ModelName
  enabled: boolean
  maxCostPerTask: number
  maxTokensPerTask: number
  preferredFor: string[]
}

export interface MemoryPolicy {
  workingMemoryTtlHours: number
  episodicMemoryMaxEntries: number
  semanticMemoryEnabled: boolean
  autoConsolidation: boolean
}

export interface ApprovalGateConfig {
  requireApprovalAboveCost: number
  requireApprovalForDeploy: boolean
  requireApprovalForExternal: boolean
  autoApproveKnownPatterns: boolean
}

export interface AppSettings {
  apiKey: string
  backendUrl: string
  modelConfigs: ModelConfig[]
  memoryPolicy: MemoryPolicy
  approvalGate: ApprovalGateConfig
  theme: 'dark' | 'light' | 'system'
  notifications: boolean
}

// ─── Brainstorm ──────────────────────────────────────────────────────────────

export type BrainstormSize = 'small' | 'medium' | 'large'
export type BrainstormPhase = 'diverge' | 'cluster' | 'vote' | 'combine' | 'done'
export type IdeaSource = 'human' | 'opus' | 'sonnet' | 'haiku'

export interface BrainstormSession {
  id: string
  title: string
  topic: string
  context?: string
  phase: BrainstormPhase
  size: BrainstormSize
  maxRounds: number
  currentRound: number
  createdBy?: string
  createdAt: string
  updatedAt: string
  ideaCount: number
}

export interface BrainstormIdea {
  id: string
  sessionId: string
  content: string
  source: IdeaSource
  authorId?: string
  authorNickname?: string
  roundNumber: number
  votes: number
  groupLabel?: string
  isCombined: boolean
  parentIdeaId?: string
  createdAt: string
}

export interface BrainstormSessionDetail extends BrainstormSession {
  ideas: BrainstormIdea[]
}

// ─── API Responses ────────────────────────────────────────────────────────────

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  pageSize: number
  hasMore: boolean
}

export interface ApiError {
  code: string
  message: string
  details?: Record<string, unknown>
}

// ─── UI State ─────────────────────────────────────────────────────────────────

export interface FilterState {
  status?: TaskStatus[]
  priority?: TaskPriority[]
  model?: ModelName[]
  sprintId?: string
  search?: string
}

export interface WebSocketMessage {
  type: 'task_update' | 'chat_message' | 'agent_status' | 'metric_update' | 'error' | 'sprint_update' | 'brainstorm_update' | 'observation' | 'pong' | 'ack'
  payload: unknown
  timestamp: string
}
