import { useState, type FormEvent } from "react";
import { getErrorMessage, login, register } from "../services/api";

type AuthPageProps = {
  onAuthenticated: () => void;
};

export default function AuthPage({ onAuthenticated }: AuthPageProps) {
  const [isRegister, setIsRegister] = useState(false);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      if (isRegister) {
        await register(name.trim(), email.trim(), password);
      }

      await login(email.trim(), password);
      onAuthenticated();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="page">
      <section className="panel" style={{ maxWidth: 440, margin: "60px auto" }}>
        <div className="panel__heading">
          <h1>{isRegister ? "Create Account" : "Welcome Back"}</h1>
          <p>
            {isRegister
              ? "Register to access the employee support ticket system."
              : "Sign in to manage your support tickets."}
          </p>
        </div>

        <form onSubmit={handleSubmit}>
          {isRegister && (
            <div className="field">
              <label className="field__label" htmlFor="auth-name">Name</label>
              <input
                id="auth-name"
                className="field__input"
                value={name}
                onChange={(event) => setName(event.target.value)}
                required
                autoComplete="name"
              />
            </div>
          )}

          <div className="field">
            <label className="field__label" htmlFor="auth-email">Email</label>
            <input
              id="auth-email"
              className="field__input"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
              autoComplete="email"
            />
          </div>

          <div className="field">
            <label className="field__label" htmlFor="auth-password">Password</label>
            <input
              id="auth-password"
              className="field__input"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
              minLength={isRegister ? 12 : undefined}
              autoComplete={isRegister ? "new-password" : "current-password"}
            />
            {isRegister && (
              <p className="field__hint">Use at least 12 characters.</p>
            )}
          </div>

          {error && <p className="alert alert--error">{error}</p>}

          <div className="form-actions">
            <button
              className="button button--primary"
              type="submit"
              disabled={loading}
            >
              {loading
                ? "Please wait..."
                : isRegister
                  ? "Create Account"
                  : "Sign In"}
            </button>
          </div>
        </form>

        <p style={{ marginTop: 20 }}>
          {isRegister ? "Already have an account?" : "New to the system?"}{" "}
          <button
            type="button"
            className="button"
            onClick={() => {
              setIsRegister(!isRegister);
              setError("");
            }}
          >
            {isRegister ? "Sign In" : "Register"}
          </button>
        </p>
      </section>
    </main>
  );
}
