import { API_URL } from './client'

export type DocumentStatus = 'pending' | 'processing' | 'done' | 'failed'

export type DocumentItem = {
  id: number
  filename: string
  status: DocumentStatus
  error: string | null
  chunk_count: number
  created_at: string
}

export async function listDocuments(): Promise<DocumentItem[]> {
  const response = await fetch(`${API_URL}/documents`)
  if (!response.ok) {
    throw new Error(`No se pudieron cargar los documentos (${response.status})`)
  }
  return response.json()
}

export async function deleteDocument(id: number): Promise<void> {
  const response = await fetch(`${API_URL}/documents/${id}`, { method: 'DELETE' })
  if (!response.ok) {
    throw new Error(`No se pudo borrar el documento (${response.status})`)
  }
}

export async function uploadDocument(file: File): Promise<DocumentItem> {
  const body = new FormData()
  body.append('file', file)

  const response = await fetch(`${API_URL}/documents`, { method: 'POST', body })
  if (!response.ok) {
    const problem = await response.json().catch(() => null)
    throw new Error(problem?.detail ?? `Error al subir el documento (${response.status})`)
  }
  return response.json()
}
