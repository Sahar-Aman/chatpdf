import { apiFetch, errorMessage } from './http'
import { clearToken, setToken } from './token'

export { clearToken, getToken, setToken } from './token'

export type User = { id: number; email: string; role: string }

const jsonInit = (email: string, password: string): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ email, password }),
})

export async function login(email: string, password: string): Promise<void> {
  const response = await apiFetch('/auth/login', jsonInit(email, password))
  if (!response.ok) throw new Error(await errorMessage(response, 'No se pudo iniciar sesión'))
  const { access_token } = await response.json()
  setToken(access_token)
}

export async function register(email: string, password: string): Promise<void> {
  const response = await apiFetch('/auth/register', jsonInit(email, password))
  if (!response.ok) throw new Error(await errorMessage(response, 'No se pudo crear la cuenta'))
}

export async function fetchMe(): Promise<User> {
  const response = await apiFetch('/auth/me')
  if (!response.ok) throw new Error(await errorMessage(response, 'Sesión no válida'))
  return response.json()
}

export const logout = clearToken
