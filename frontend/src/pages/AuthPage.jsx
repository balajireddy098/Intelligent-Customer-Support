import { useState } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { workspacePath } from "../components/ProtectedRoute";

export function LoginPage() {
  return <AuthForm mode="login" />;
}

export function RegisterPage() {
  return <AuthForm mode="register" />;
}

function AuthForm({ mode }) {
  const { user, login, register } = useAuth();
  const location = useLocation();
  const [form, setForm] = useState({
    email: "",
    password: "",
    displayName: "",
  });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const isRegister = mode === "register";

  if (user) {
    return <Navigate to={workspacePath(user.role)} replace />;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      if (isRegister) {
        await register(form);
      } else {
        await login({ email: form.email, password: form.password });
      }
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSubmitting(false);
    }
  }

  function updateField(event) {
    setForm((current) => ({
      ...current,
      [event.target.name]: event.target.value,
    }));
  }

  return (
    <div className="auth-page">
      <section className="auth-intro">
        <span className="brand-mark">ICS</span>
        <p className="eyebrow">Intelligent customer support</p>
        <h1>One secure workspace for every support role.</h1>
        <p>
          Sign in with your authenticated account to access the workspace
          assigned to your role.
        </p>
      </section>

      <main className="auth-card">
        <div>
          <p className="eyebrow">{isRegister ? "New customer" : "Customer and employee access"}</p>
          <h2>{isRegister ? "Create an account" : "Sign in to your account"}</h2>
          {!isRegister && (
            <p className="auth-role-note">
              Customers, support agents and managers can sign in using their
              assigned credentials.
            </p>
          )}
        </div>

        <form onSubmit={handleSubmit}>
          {isRegister && (
            <label>
              Display name
              <input
                name="displayName"
                value={form.displayName}
                onChange={updateField}
                minLength="1"
                maxLength="100"
                required
                autoComplete="name"
              />
            </label>
          )}
          <label>
            Email address
            <input
              name="email"
              type="email"
              value={form.email}
              onChange={updateField}
              minLength="3"
              maxLength="255"
              required
              autoComplete="email"
            />
          </label>
          <label>
            Password
            <div className="password-field">
              <input
                name="password"
                type={showPassword ? "text" : "password"}
                value={form.password}
                onChange={updateField}
                minLength="8"
                maxLength="128"
                required
                autoComplete={isRegister ? "new-password" : "current-password"}
              />
              <button
                type="button"
                onClick={() => setShowPassword((visible) => !visible)}
              >
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
          </label>

          {error && <div className="form-error" role="alert">{error}</div>}

          <button className="button button-primary" disabled={submitting}>
            {submitting
              ? "Please wait..."
              : isRegister
                ? "Create customer account"
                : "Sign in"}
          </button>
        </form>

        <p className="auth-switch">
          {isRegister ? "Already have an account?" : "New customer? "}
          <Link to={isRegister ? "/login" : "/register"}>
            {isRegister ? "Sign in" : "Create an account"}
          </Link>
        </p>
        {location.state?.from && (
          <p className="auth-note">Sign in to continue to your requested page.</p>
        )}
      </main>
    </div>
  );
}
