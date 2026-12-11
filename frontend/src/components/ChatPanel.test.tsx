import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { setToken } from '../api/auth'
import type { AskResponse } from '../api/ask'
import ChatPanel from './ChatPanel'

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status })

const usage = { calls: 1, input_tokens: 2000, output_tokens: 400, cost_usd: 0.016 }

const answer: AskResponse = {
  usage,
  answer: 'La biblioteca abre a las 9 [1].',
  sources: [
    {
      n: 1,
      chunk_id: 10,
      document_id: 3,
      filename: 'guia.txt',
      position: 2,
      text: 'La biblioteca central abre de lunes a viernes de 9:00 a 21:00.',
      score: 0.82,
    },
  ],
}

async function ask(question: string) {
  await userEvent.type(screen.getByLabelText('Pregunta'), question)
  await userEvent.click(screen.getByRole('button', { name: 'Preguntar' }))
}

describe('ChatPanel', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('sends the question and shows the answer with its cited sources', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse(answer))

    render(<ChatPanel />)
    await ask('¿Cuándo abre la biblioteca?')

    expect(await screen.findByText('La biblioteca abre a las 9 [1].')).toBeInTheDocument()
    const source = screen.getByRole('listitem')
    expect(within(source).getByText(/guia\.txt/)).toBeInTheDocument()
    expect(source).toHaveTextContent('[1]')
    expect(source).toHaveTextContent('La biblioteca central abre de lunes a viernes')

    const [url, init] = fetchSpy.mock.calls[0]
    expect(String(url)).toMatch(/\/ask$/)
    expect(init?.method).toBe('POST')
    expect(JSON.parse(String(init?.body))).toEqual({ question: '¿Cuándo abre la biblioteca?' })
  })

  it('sends the session token with the request', async () => {
    setToken('mi-token')
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse(answer))

    render(<ChatPanel />)
    await ask('hola')
    await screen.findByText(/abre a las 9/)

    const headers = fetchSpy.mock.calls[0][1]?.headers as Record<string, string>
    expect(headers.Authorization).toBe('Bearer mi-token')
    localStorage.clear()
  })

  it('in agent mode calls /agent and shows which tools were used and which were denied', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      jsonResponse({
        usage,
        answer: 'No he podido borrarlo: no tengo permiso.',
        steps: [
          { tool: 'search_documents', input: { query: 'informe' }, ok: true, result: '[]' },
          {
            tool: 'delete_document',
            input: { document_id: 3 },
            ok: false,
            result: "Sin permiso: 'delete_document' requiere rol de administrador.",
          },
        ],
      }),
    )

    render(<ChatPanel />)
    await userEvent.click(screen.getByLabelText(/Modo agente/))
    await ask('borra el contrato')

    expect(await screen.findByText(/no tengo permiso/)).toBeInTheDocument()
    const [url, init] = fetchSpy.mock.calls[0]
    expect(String(url)).toMatch(/\/agent$/)
    expect(JSON.parse(String(init?.body))).toEqual({ message: 'borra el contrato' })

    const steps = screen.getAllByTestId('agent-step')
    expect(steps[0]).toHaveTextContent('search_documents')
    expect(steps[0]).toHaveTextContent('✓')
    expect(steps[1]).toHaveTextContent('delete_document')
    expect(steps[1]).toHaveTextContent('✗')
    expect(steps[1]).toHaveTextContent('requiere rol de administrador')
  })

  it('shows how many tokens the answer used and what it cost', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse(answer))

    render(<ChatPanel />)
    await ask('hola')

    expect(await screen.findByText(/2400 tokens/)).toHaveTextContent('$0.0160')
  })

  it('says the cost is unknown when the server has no price for the model', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      jsonResponse({ ...answer, usage: { ...usage, cost_usd: null } }),
    )

    render(<ChatPanel />)
    await ask('hola')

    expect(await screen.findByText(/coste desconocido/)).toBeInTheDocument()
  })

  it('does not allow sending an empty question', () => {
    render(<ChatPanel />)

    expect(screen.getByRole('button', { name: 'Preguntar' })).toBeDisabled()
  })

  it('clears the input and disables the button while waiting for the answer', async () => {
    let resolve: (response: Response) => void = () => {}
    vi.spyOn(globalThis, 'fetch').mockReturnValue(
      new Promise<Response>((r) => {
        resolve = r
      }),
    )

    render(<ChatPanel />)
    await ask('hola')

    expect(screen.getByLabelText('Pregunta')).toHaveValue('')
    expect(screen.getByRole('button', { name: 'Preguntar' })).toBeDisabled()
    expect(screen.getByText('Pensando...')).toBeInTheDocument()

    resolve(jsonResponse(answer))
    expect(await screen.findByText(/abre a las 9/)).toBeInTheDocument()
    expect(screen.queryByText('Pensando...')).not.toBeInTheDocument()
  })

  it('shows the error returned by the server', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      jsonResponse({ detail: 'Falta ANTHROPIC_API_KEY en la configuración del servidor.' }, 503),
    )

    render(<ChatPanel />)
    await ask('hola')

    expect(await screen.findByRole('alert')).toHaveTextContent('Falta ANTHROPIC_API_KEY')
  })

  it('keeps previous exchanges so the conversation can be read back', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(jsonResponse({ answer: 'Primera respuesta', sources: [] }))
      .mockResolvedValueOnce(jsonResponse({ answer: 'Segunda respuesta', sources: [] }))

    render(<ChatPanel />)
    await ask('uno')
    await screen.findByText('Primera respuesta')
    await ask('dos')

    expect(await screen.findByText('Segunda respuesta')).toBeInTheDocument()
    expect(screen.getByText('Primera respuesta')).toBeInTheDocument()
    expect(screen.getByText('uno')).toBeInTheDocument()
    expect(screen.getByText('dos')).toBeInTheDocument()
  })
})
