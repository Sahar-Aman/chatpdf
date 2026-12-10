import { useState } from 'react'
import type { FormEvent } from 'react'
import { askQuestion } from '../api/ask'
import type { AskResponse } from '../api/ask'

type Exchange = { question: string; result: AskResponse }

function ChatPanel() {
  const [question, setQuestion] = useState('')
  const [exchanges, setExchanges] = useState<Exchange[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const text = question.trim()
    if (!text || loading) return

    setQuestion('')
    setError(null)
    setLoading(true)
    try {
      const result = await askQuestion(text)
      setExchanges((previous) => [...previous, { question: text, result }])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error desconocido')
    } finally {
      setLoading(false)
    }
  }

  return (
    <section>
      <h2>Preguntar a tus documentos</h2>

      {exchanges.map(({ question: asked, result }, index) => (
        <article key={index}>
          <p>
            <strong>{asked}</strong>
          </p>
          <p>{result.answer}</p>
          {result.sources.length > 0 && (
            <details open>
              <summary>Fuentes</summary>
              <ul>
                {result.sources.map((source) => (
                  <li key={source.chunk_id}>
                    <strong>[{source.n}]</strong> {source.filename} (trozo {source.position + 1})
                    <blockquote>{source.text}</blockquote>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </article>
      ))}

      {loading && <p>Pensando...</p>}
      {error && <p role="alert">{error}</p>}

      <form onSubmit={handleSubmit}>
        <label>
          Pregunta
          <input value={question} onChange={(event) => setQuestion(event.target.value)} />
        </label>
        <button type="submit" disabled={loading || question.trim() === ''}>
          Preguntar
        </button>
      </form>
    </section>
  )
}

export default ChatPanel
