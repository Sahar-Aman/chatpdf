import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { DocumentItem } from '../api/documents'
import DocumentsPanel from './DocumentsPanel'

const makeDoc = (overrides: Partial<DocumentItem> = {}): DocumentItem => ({
  id: 1,
  filename: 'notas.txt',
  status: 'done',
  error: null,
  chunk_count: 3,
  created_at: '2026-12-10T10:00:00Z',
  ...overrides,
})

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status })

describe('DocumentsPanel', () => {
  afterEach(() => {
    vi.useRealTimers()
    vi.restoreAllMocks()
  })

  it('shows an empty message when there are no documents', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse([]))

    render(<DocumentsPanel />)

    expect(await screen.findByText('Todavía no hay documentos.')).toBeInTheDocument()
  })

  it('lists documents with their status, chunk count and failure reason', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      jsonResponse([
        makeDoc({ id: 1, filename: 'listo.txt', status: 'done', chunk_count: 3 }),
        makeDoc({ id: 2, filename: 'roto.pdf', status: 'failed', error: 'PDF ilegible' }),
      ]),
    )

    render(<DocumentsPanel />)

    const [ready, broken] = await screen.findAllByRole('listitem')
    expect(ready).toHaveTextContent('listo.txt — Listo (3 trozos)')
    expect(broken).toHaveTextContent('roto.pdf — Error: PDF ilegible')
  })

  it('uploads the chosen file and shows it in the list', async () => {
    const stored: DocumentItem[] = []
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (_url, init) => {
      if (init?.method === 'POST') {
        const created = makeDoc({ id: 7, filename: 'nueva.txt', status: 'pending' })
        stored.push(created)
        return jsonResponse(created, 201)
      }
      return jsonResponse(stored)
    })

    render(<DocumentsPanel />)
    await screen.findByText('Todavía no hay documentos.')

    const file = new File(['hola'], 'nueva.txt', { type: 'text/plain' })
    await userEvent.upload(screen.getByLabelText(/Subir documento/), file)

    expect(await screen.findByRole('listitem')).toHaveTextContent('nueva.txt — En cola')
    const postCall = fetchSpy.mock.calls.find(([, init]) => init?.method === 'POST')
    const sentBody = postCall?.[1]?.body as FormData | undefined
    expect(sentBody?.get('file')).toBe(file)
  })

  it('shows the error returned by the server when the upload is rejected', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (_url, init) =>
      init?.method === 'POST'
        ? jsonResponse({ detail: 'Solo se admiten PDF y texto plano' }, 415)
        : jsonResponse([]),
    )

    render(<DocumentsPanel />)
    await screen.findByText('Todavía no hay documentos.')

    await userEvent.upload(
      screen.getByLabelText(/Subir documento/),
      new File(['x'], 'raro.txt', { type: 'text/plain' }),
    )

    expect(await screen.findByRole('alert')).toHaveTextContent('Solo se admiten PDF y texto plano')
  })

  it('deletes a document after confirming and removes it from the list', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    let stored = [makeDoc({ id: 4, filename: 'viejo.txt' })]
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (_url, init) => {
      if (init?.method === 'DELETE') {
        stored = []
        return new Response(null, { status: 204 })
      }
      return jsonResponse(stored)
    })

    render(<DocumentsPanel />)
    await userEvent.click(await screen.findByRole('button', { name: 'Borrar viejo.txt' }))

    expect(await screen.findByText('Todavía no hay documentos.')).toBeInTheDocument()
    const deleteCall = fetchSpy.mock.calls.find(([, init]) => init?.method === 'DELETE')
    expect(String(deleteCall?.[0])).toMatch(/\/documents\/4$/)
  })

  it('does not delete anything when the confirmation is cancelled', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(false)
    const fetchSpy = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValue(jsonResponse([makeDoc({ filename: 'seguro.txt' })]))

    render(<DocumentsPanel />)
    await userEvent.click(await screen.findByRole('button', { name: 'Borrar seguro.txt' }))

    expect(fetchSpy.mock.calls.some(([, init]) => init?.method === 'DELETE')).toBe(false)
    expect(screen.getByText('seguro.txt')).toBeInTheDocument()
  })

  it('keeps polling while a document is being processed until it is done', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const responses = [
      [makeDoc({ filename: 'grande.pdf', status: 'processing' })],
      [makeDoc({ filename: 'grande.pdf', status: 'done', chunk_count: 12 })],
    ]
    let call = 0
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () =>
      jsonResponse(responses[Math.min(call++, responses.length - 1)]),
    )

    render(<DocumentsPanel />)
    expect(await screen.findByRole('listitem')).toHaveTextContent('grande.pdf — Procesando')

    await vi.advanceTimersByTimeAsync(2100)

    expect(await screen.findByText(/12 trozos/)).toBeInTheDocument()
  })
})
