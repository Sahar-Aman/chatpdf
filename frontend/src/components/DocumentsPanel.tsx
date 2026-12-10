import { useCallback, useEffect, useState } from 'react'
import type { ChangeEvent } from 'react'
import { deleteDocument, listDocuments, uploadDocument } from '../api/documents'
import type { DocumentItem, DocumentStatus } from '../api/documents'

const POLL_INTERVAL_MS = 2000

const STATUS_LABELS: Record<DocumentStatus, string> = {
  pending: 'En cola',
  processing: 'Procesando',
  done: 'Listo',
  failed: 'Error',
}

const isInProgress = (doc: DocumentItem) => doc.status === 'pending' || doc.status === 'processing'

function DocumentsPanel() {
  const [documents, setDocuments] = useState<DocumentItem[]>([])
  const [error, setError] = useState<string | null>(null)
  const [uploading, setUploading] = useState(false)

  const refresh = useCallback(async () => {
    try {
      setDocuments(await listDocuments())
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error desconocido')
    }
  }, [])

  useEffect(() => {
    let active = true
    listDocuments()
      .then((items) => active && setDocuments(items))
      .catch((err) => active && setError(err instanceof Error ? err.message : 'Error desconocido'))
    return () => {
      active = false
    }
  }, [])

  // Mientras haya documentos procesándose, se consulta el estado cada pocos segundos.
  const hasPending = documents.some(isInProgress)
  useEffect(() => {
    if (!hasPending) return
    const timer = setInterval(() => void refresh(), POLL_INTERVAL_MS)
    return () => clearInterval(timer)
  }, [hasPending, refresh])

  async function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const input = event.target
    const file = input.files?.[0]
    if (!file) return

    setUploading(true)
    try {
      await uploadDocument(file)
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error desconocido')
    } finally {
      setUploading(false)
      input.value = ''
    }
  }

  async function handleDelete(doc: DocumentItem) {
    if (!window.confirm(`¿Borrar "${doc.filename}" y todos sus trozos?`)) return
    try {
      await deleteDocument(doc.id)
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error desconocido')
    }
  }

  return (
    <section>
      <h2>Documentos</h2>

      <label>
        Subir documento (PDF o texto)
        <input
          type="file"
          accept=".pdf,.txt,application/pdf,text/plain"
          onChange={handleFileChange}
          disabled={uploading}
        />
      </label>

      {error && <p role="alert">{error}</p>}

      {documents.length === 0 ? (
        <p>Todavía no hay documentos.</p>
      ) : (
        <ul>
          {documents.map((doc) => (
            <li key={doc.id}>
              <strong>{doc.filename}</strong> — {STATUS_LABELS[doc.status]}
              {doc.status === 'done' && ` (${doc.chunk_count} trozos)`}
              {doc.status === 'failed' && doc.error && `: ${doc.error}`}{' '}
              <button
                type="button"
                aria-label={`Borrar ${doc.filename}`}
                onClick={() => void handleDelete(doc)}
              >
                Borrar
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

export default DocumentsPanel
