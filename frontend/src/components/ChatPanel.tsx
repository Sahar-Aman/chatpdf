import { useState } from 'react'
import type { FormEvent } from 'react'
import { askAgent, askQuestion } from '../api/ask'
import type { AgentStep, Source, Usage } from '../api/ask'

type Exchange = {
  question: string
  answer: string
  sources: Source[]
  steps: AgentStep[]
  usage?: Usage
}

function formatUsage(usage: Usage): string | null {
  if (usage.calls === 0) return null // no se llamó al modelo: no hay nada que contar
  const tokens = usage.input_tokens + usage.output_tokens
  const cost = usage.cost_usd === null ? 'coste desconocido' : `$${usage.cost_usd.toFixed(4)}`
  return `${tokens} tokens · ${cost}`
}

function ChatPanel() {
  const [question, setQuestion] = useState('')
  const [agentMode, setAgentMode] = useState(false)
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
      const exchange: Exchange = agentMode
        ? { question: text, sources: [], ...(await askAgent(text)) }
        : { question: text, steps: [], ...(await askQuestion(text)) }
      setExchanges((previous) => [...previous, exchange])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error desconocido')
    } finally {
      setLoading(false)
    }
  }

  return (
    <section>
      <h2>Preguntar a tus documentos</h2>

      {exchanges.map((exchange, index) => (
        <article key={index}>
          <p>
            <strong>{exchange.question}</strong>
          </p>
          <p>{exchange.answer}</p>
          {exchange.steps.length > 0 && (
            <details open>
              <summary>Herramientas usadas</summary>
              <ul>
                {exchange.steps.map((step, stepIndex) => (
                  <li key={stepIndex} data-testid="agent-step">
                    {step.ok ? '✓' : '✗'} <code>{step.tool}</code>
                    {!step.ok && <span className="denied"> — {step.result}</span>}
                  </li>
                ))}
              </ul>
            </details>
          )}
          {exchange.sources.length > 0 && (
            <details open>
              <summary>Fuentes</summary>
              <ul>
                {exchange.sources.map((source) => (
                  <li key={source.chunk_id}>
                    <strong>[{source.n}]</strong> {source.filename} (trozo {source.position + 1})
                    <blockquote>{source.text}</blockquote>
                  </li>
                ))}
              </ul>
            </details>
          )}
          {exchange.usage && formatUsage(exchange.usage) && (
            <p className="usage">{formatUsage(exchange.usage)}</p>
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
      <label className="toggle">
        <input
          type="checkbox"
          checked={agentMode}
          onChange={(event) => setAgentMode(event.target.checked)}
        />
        Modo agente (puede usar herramientas, según tu rol)
      </label>
    </section>
  )
}

export default ChatPanel
