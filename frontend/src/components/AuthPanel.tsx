import { useState } from 'react'
import type { FormEvent } from 'react'
import { fetchMe, login, register } from '../api/auth'
import type { User } from '../api/auth'

type Props = { onAuthenticated: (user: User) => void }

function AuthPanel({ onAuthenticated }: Props) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function run(createAccount: boolean) {
    setError(null)
    setBusy(true)
    try {
      if (createAccount) await register(email, password)
      await login(email, password)
      onAuthenticated(await fetchMe())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error desconocido')
    } finally {
      setBusy(false)
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    void run(false)
  }

  return (
    <section>
      <h2>Inicia sesión</h2>
      <form onSubmit={handleSubmit} className="auth-form">
        <label>
          Email
          <input
            type="text"
            value={email}
            autoComplete="username"
            onChange={(event) => setEmail(event.target.value)}
          />
        </label>
        <label>
          Contraseña
          <input
            type="password"
            value={password}
            autoComplete="current-password"
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        <button type="submit" disabled={busy || !email || !password}>
          Entrar
        </button>
        <button
          type="button"
          className="secondary"
          disabled={busy || !email || !password}
          onClick={() => void run(true)}
        >
          Crear cuenta
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
    </section>
  )
}

export default AuthPanel
