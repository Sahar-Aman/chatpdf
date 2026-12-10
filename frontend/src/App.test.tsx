import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getToken, setToken } from './api/auth'
import App from './App'

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

describe('App', () => {
  beforeEach(() => localStorage.clear())
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('shows the login form instead of the app when there is no session', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(json({ status: 'ok' }))

    render(<App />)

    expect(await screen.findByRole('button', { name: 'Entrar' })).toBeInTheDocument()
    expect(screen.queryByText('Documentos')).not.toBeInTheDocument()
  })

  it('shows the app with the user and role when the stored token is valid', async () => {
    setToken('guardado')
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
      if (String(url).endsWith('/auth/me')) {
        const headers = init?.headers as Record<string, string>
        expect(headers.Authorization).toBe('Bearer guardado')
        return json({ id: 1, email: 'jefa@example.com', role: 'admin' })
      }
      return json([])
    })

    render(<App />)

    expect(await screen.findByText(/jefa@example.com/)).toBeInTheDocument()
    expect(screen.getByText(/admin/)).toBeInTheDocument()
    expect(await screen.findByText('Documentos')).toBeInTheDocument()
  })

  it('drops an invalid stored token and asks to log in again', async () => {
    setToken('caducado')
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(json({ detail: 'No autenticado' }, 401))

    render(<App />)

    expect(await screen.findByRole('button', { name: 'Entrar' })).toBeInTheDocument()
    expect(getToken()).toBeNull()
  })

  it('logs out: removes the token and shows the login form', async () => {
    setToken('vivo')
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) =>
      String(url).endsWith('/auth/me')
        ? json({ id: 1, email: 'ana@example.com', role: 'user' })
        : json([]),
    )

    render(<App />)
    await userEvent.click(await screen.findByRole('button', { name: 'Salir' }))

    expect(await screen.findByRole('button', { name: 'Entrar' })).toBeInTheDocument()
    expect(getToken()).toBeNull()
  })

  it('shows the backend as connected when /health responds ok', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) =>
      String(input).endsWith('/health')
        ? new Response(JSON.stringify({ status: 'ok' }), { status: 200 })
        : new Response('[]', { status: 200 }),
    )

    render(<App />)

    expect(await screen.findByText('Backend: conectado')).toBeInTheDocument()
  })

  it('shows the backend as disconnected when the request fails', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('network down'))

    render(<App />)

    expect(await screen.findByText('Backend: sin conexión')).toBeInTheDocument()
  })
})
