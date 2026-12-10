import { apiFetch, errorMessage } from './http'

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
  const response = await apiFetch('/documents')
  if (!response.ok) {
    throw new Error(`No se pudieron cargar los documentos (${response.status})`)
  }
  return response.json()
}

export async function deleteDocument(id: number): Promise<void> {
  const response = await apiFetch(`/documents/${id}`, { method: 'DELETE' })
  if (!response.ok) {
    throw new Error(`No se pudo borrar el documento (${response.status})`)
  }
}

export async function uploadDocument(file: File): Promise<DocumentItem> {
  const body = new FormData()
  body.append('file', file)

  const response = await apiFetch('/documents', { method: 'POST', body })
  if (!response.ok) {
    throw new Error(await errorMessage(response, 'Error al subir el documento'))
  }
  return response.json()
}
