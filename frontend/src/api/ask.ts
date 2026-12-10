import { API_URL } from './client'

export type Source = {
  n: number
  chunk_id: number
  document_id: number
  filename: string
  position: number
  text: string
  score: number
}

export type AskResponse = {
  answer: string
  sources: Source[]
}

export async function askQuestion(question: string): Promise<AskResponse> {
  const response = await fetch(`${API_URL}/ask`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  })
  if (!response.ok) {
    const problem = await response.json().catch(() => null)
    throw new Error(problem?.detail ?? `Error al consultar (${response.status})`)
  }
  return response.json()
}
