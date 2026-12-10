import { useEffect, useState } from 'react'
import { clearToken, fetchMe, getToken, logout } from './api/auth'
import type { User } from './api/auth'
import { fetchHealth } from './api/health'
import { SESSION_EXPIRED_EVENT } from './api/http'
import AuthPanel from './components/AuthPanel'
import ChatPanel from './components/ChatPanel'
import DocumentsPanel from './components/DocumentsPanel'

type Status = 'loading' | 'ok' | 'error'

const LABELS: Record<Status, string> = {
  loading: 'comprobando...',
  ok: 'conectado',
  error: 'sin conexión',
}

function App() {
  const [status, setStatus] = useState<Status>('loading')
  const [user, setUser] = useState<User | null>(null)
  const [restoring, setRestoring] = useState(() => getToken() !== null)

  useEffect(() => {
    fetchHealth()
      .then((data) => setStatus(data.status === 'ok' ? 'ok' : 'error'))
      .catch(() => setStatus('error'))
  }, [])

  // Si hay un token guardado, se comprueba con el servidor antes de enseñar la app.
  useEffect(() => {
    if (!getToken()) return
    fetchMe()
      .then(setUser)
      .catch(() => clearToken())
      .finally(() => setRestoring(false))
  }, [])

  // El servidor rechazó el token en algún momento: volver a la pantalla de login.
  useEffect(() => {
    const onExpired = () => setUser(null)
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired)
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired)
  }, [])

  function handleLogout() {
    logout()
    setUser(null)
  }

  return (
    <main>
      <h1>chatpdf</h1>
      <p>Backend: {LABELS[status]}</p>

      {restoring ? (
        <p>Cargando sesión...</p>
      ) : user ? (
        <>
          <div className="session">
            <p>
              Sesión: {user.email} ({user.role})
            </p>
            <button type="button" className="secondary" onClick={handleLogout}>
              Salir
            </button>
          </div>
          <DocumentsPanel />
          <ChatPanel />
        </>
      ) : (
        <AuthPanel onAuthenticated={setUser} />
      )}
    </main>
  )
}

export default App
