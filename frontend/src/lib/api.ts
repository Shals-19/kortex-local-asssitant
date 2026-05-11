export const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const BASE = `${API_URL}/api/v1`;

export type Personality = {
  id: string;
  name: string;
  system_prompt: string;
  verbosity: "terse" | "medium" | "verbose";
  response_format: "prose" | "markdown" | "bullet_points";
  tone_tags: string[];
  is_default: boolean;
};

export type Project = {
  id: string;
  name: string;
  description: string;
  status: string;
  personality_id: string | null;
  file_count: number;
  workflow_count: number;
  task_count: number;
};

export type Message = {
  id: string;
  role: string;
  content: string;
  source: string;
  token_count: number;
  metadata: { sources?: string[] };
  created_at: string;
};

export type FileRecord = {
  id: string;
  filename: string;
  file_type: string;
  file_size: number;
  chunk_count: number;
  indexed: boolean;
};

export type Task = {
  id: string;
  title: string;
  description: string;
  status: "open" | "in_progress" | "resolved" | "deferred";
  priority: "low" | "medium" | "high";
};

export type Workflow = {
  id: string;
  name: string;
  description: string;
  version: number;
  commands: Array<{ step: number; cmd: string; on_fail: "abort" | "continue" | "report" }>;
  status: string;
  run_count: number;
};

export type Settings = {
  tts_enabled: boolean;
  tts_voice: string;
  stt_enabled: boolean;
  vad_silence_ms: number;
  voice_input_mode: "push_to_talk" | "continuous";
  retrieval_top_k: number;
  similarity_threshold: number;
};

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    headers: init?.body instanceof FormData ? undefined : { "Content-Type": "application/json" },
    ...init
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || response.statusText);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}
