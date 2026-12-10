import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getToken } from '../api/auth'
import AuthPanel from './AuthPanel'

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status })

const me = { id: 1, email: 'ana@example.com', role: 'user' }

async function fillForm(email = 'ana@example.com', password = 'una-clave-larga') {
  await userEvent.type(screen.getByLabelText('Email'), email)
  await userEvent.type(screen.getByLabelText('Contraseña'), password)
}

describe('AuthPanel', () => {
  beforeEach(() => localStorage.clear())
  afterEach(() => vi.restoreAllMocks())

  it('logs in, stores the token and reports the user', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) =>
      String(url).endsWith('/auth/login')
        ? jsonResponse({ access_token: 'tok-123', token_type: 'bearer' })
        : jsonResponse(me),
    )
    const onAuthenticated = vi.fn()

    render(<AuthPanel onAuthenticated={onAuthenticated} />)
    await fillForm()
    await userEvent.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(await vi.waitFor(() => onAuthenticated.mock.calls[0][0])).toEqual(me)
    expect(getToken()).toBe('tok-123')
    const [, init] = fetchSpy.mock.calls[0]
    expect(JSON.parse(String(init?.body))).toEqual({
      email: 'ana@example.com',
      password: 'una-clave-larga',
    })
  })

  it('shows the server message when the credentials are wrong', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      jsonResponse({ detail: 'Email o contraseña incorrectos' }, 401),
    )

    render(<AuthPanel onAuthenticated={vi.fn()} />)
    await fillForm()
    await userEvent.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Email o contraseña incorrectos')
    expect(getToken()).toBeNull()
  })

  it('creates an account and then logs in', async () => {
    const calls: string[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
      const path = String(url).replace(/^.*\/(auth\/\w+)$/, '$1')
      calls.push(path)
      if (path === 'auth/register') return jsonResponse(me, 201)
      if (path === 'auth/login') return jsonResponse({ access_token: 'nuevo', token_type: 'bearer' })
      return jsonResponse(me)
    })
    const onAuthenticated = vi.fn()

    render(<AuthPanel onAuthenticated={onAuthenticated} />)
    await fillForm()
    await userEvent.click(screen.getByRole('button', { name: 'Crear cuenta' }))

    await vi.waitFor(() => expect(onAuthenticated).toHaveBeenCalledWith(me))
    expect(calls).toEqual(['auth/register', 'auth/login', 'auth/me'])
    expect(getToken()).toBe('nuevo')
  })
})
