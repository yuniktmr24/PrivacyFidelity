export type Modality = 'declare' | 'require' | 'permit' | 'prohibit' | 'unknown'
export type Observability = 'partial' | 'none' | 'unknown'
export interface Candidate {
  id: string
  source_span: { start: number; end: number; exact_text: string }
  actor: string | null
  action: string | null
  data_categories: string[]
  recipient: string | null
  purpose: string | null
  modality: Modality
  condition: string | null
  exceptions: string[]
  temporal_constraints: string[]
  observability: Observability
  unresolved_references: string[]
  rationale: string
  review_required: true
}
export interface Analysis {
  id: string
  schema_version: '0.6.0'
  provenance: 'rules-baseline-v1' | 'ollama-extraction-v1' | 'openai-extraction-v1'
  model_run: null | {
    provider: 'ollama' | 'openai'; model: string; model_digest: string | null; runtime_version: string
    prompt_version: string; prompt_sha256: string; temperature: number | null; context_tokens: number | null; seed: number | null
    input_characters: number; elapsed_seconds: number
    input_tokens: number | null; output_tokens: number | null; estimated_cost_usd: number | null; pricing_version: string | null
  }
  document: {
    id: string; title: string; url: string | null; final_url: string | null
    normalized_text: string; sha256: string; fetched_at: string; extraction_version: string
  }
  commitments: Candidate[]
  reviews: ReviewEvent[]
  review_notes: string[]
  limitations: string[]
  mappings: Record<string, string>[]
}
export interface Job {
  id: string
  status: 'queued' | 'running' | 'completed' | 'failed'
  phase: string
  error: string | null
  report_id: string | null
}

export interface Providers {
  ollama: { available: boolean; model: string; detail: string }
  openai: { available: boolean; model: string; detail: string; models: string[]; budget_limit_usd: number; budget_reserved_usd: number }
  rules: { available: true; model: null; detail: string }
}

export interface ReviewEvent {
  candidate_id: string
  revision: number
  reviewed_at: string
  reviewer: string
  note: string
  decision: 'confirmed' | 'corrected' | 'excluded'
  interpretation: Candidate
}
