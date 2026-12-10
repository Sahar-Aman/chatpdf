import { API_URL } from './client'
import { clearToken, getToken } from './token'

export const SESSION_EXPIRED_EVENT = 'chatpdf:session-expired'

/** fetch contra la API: añade el token de sesión y avisa si el servidor lo rechaza. */
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const token = getToken()
  const headers = {
    ...(init.headers as Record<string, string> | undefined),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  }
  const response = await fetch(`${API_URL}${path}`, { ...init, headers })

  // 401 con token enviado = sesión caducada o inválida. (Sin token es solo "no has entrado".)
  if (response.status === 401 && token) {
    clearToken()
    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
  }
  return response
}

/** Mensaje de error legible a partir de la respuesta de FastAPI. */
export async function errorMessage(response: Response, fallback: string): Promise<string> {
  const problem = await response.json().catch(() => null)
  if (typeof problem?.detail === 'string') return problem.detail
  if (Array.isArray(problem?.detail)) return 'Datos no válidos: revisa el email y la contraseña (mínimo 8 caracteres).'
  return `${fallback} (${response.status})`
}
