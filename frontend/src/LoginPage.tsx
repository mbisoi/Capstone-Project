import { useState, type FormEvent } from 'react'
import { useAuth } from './auth-context'

export default function LoginPage() {
  const { signIn } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [visible, setVisible] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setLoading(true)
    try {
      await signIn(username.trim(), password)
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) {
        setError('Unable to sign in. Check your credentials and connection.')
      }
    } finally {
      setPassword('')
      setLoading(false)
    }
  }

  return (
    <main className="login-page">
      <section className="login-card" aria-labelledby="login-title">
        <div className="brand-mark" aria-hidden="true">NP</div>
        <p className="login-eyebrow">Network operations</p>
        <h1 id="login-title">Welcome to NetPulse</h1>
        <p className="login-subtitle">Sign in to access your network dashboard.</p>
        <form className="login-form" onSubmit={(event) => void submit(event)}>
          <label className="form-field" htmlFor="login-username">Username
            <input id="login-username" autoComplete="username" required value={username}
              onChange={(event) => setUsername(event.target.value)} />
          </label>
          <label className="form-field" htmlFor="login-password">Password
            <input id="login-password" autoComplete="current-password" required
              type={visible ? 'text' : 'password'} value={password}
              onChange={(event) => setPassword(event.target.value)} />
          </label>
          <button className="password-toggle" type="button" onClick={() => setVisible(!visible)}
            aria-pressed={visible}>{visible ? 'Hide password' : 'Show password'}</button>
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="primary-button login-submit" type="submit" disabled={loading}>
            {loading ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
      </section>
    </main>
  )
}
