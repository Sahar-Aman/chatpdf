import { apiFetch, errorMessage } from './http'

export type Source = {
  n: number
  chunk_id: number
  document_id: number
  filename: string
  position: number
  text: string
  score: number
}

export type Usage = {
  calls: number
  input_tokens: number
  output_tokens: number
  cost_usd: number | null // null = precio del modelo desconocido
}

export type AskResponse = {
  answer: string
  sources: Source[]
  usage: Usage
}

export type AgentStep = {
  tool: string
  input: Record<string, unknown>
  ok: boolean
  result: string
}

export type AgentResponse = {
  answer: string
  steps: AgentStep[]
  usage: Usage
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const response = await apiFetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!response.ok) {
    throw new Error(await errorMessage(response, 'Error al consultar'))
  }
  return response.json()
}

export const askQuestion = (question: string) => post<AskResponse>('/ask', { question })

export const askAgent = (message: string) => post<AgentResponse>('/agent', { message })
