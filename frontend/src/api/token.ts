const KEY = 'chatpdf.token'

// localStorage es sencillo pero legible por cualquier script de la página (riesgo si hubiera
// XSS). La alternativa más segura es una cookie httpOnly emitida por el backend.
export const getToken = (): string | null => localStorage.getItem(KEY)
export const setToken = (token: string): void => localStorage.setItem(KEY, token)
export const clearToken = (): void => localStorage.removeItem(KEY)
