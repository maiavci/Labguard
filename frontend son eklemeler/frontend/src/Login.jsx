import { useState } from "react";
import { api, clearToken, setToken } from "./api.js";
import PasswordInput from "./PasswordInput.jsx";
import { toEmail } from "./accounts.js";

const ROLES = {
  admin: { title: "Yönetici girişi", hint: "Sensörler, ekipman, olay kayıtları ve kullanıcı yönetimi" },
  user: { title: "Görevli girişi", hint: "Sensörler, ekipman ve ödünç/iade" },
};

export default function Login({ onLogin }) {
  const [role, setRole] = useState(null);
  if (role) return <LoginForm role={role} onBack={() => setRole(null)} onLogin={onLogin} />;

  return (
    <main className="login-page">
      <div className="login-card">
        <h1>LabGuard</h1>
        <p className="muted">Nasıl giriş yapmak istiyorsunuz?</p>
        {Object.entries(ROLES).map(([key, { title, hint }]) => (
          <button key={key} type="button" className="role-choice" onClick={() => setRole(key)}>
            <strong>{title}</strong>
            <span className="muted small">{hint}</span>
          </button>
        ))}
      </div>
    </main>
  );
}

function LoginForm({ role, onBack, onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const { token, user } = await api("/api/auth/login", {
        method: "POST",
        body: { email: toEmail(username), password },
      });
      setToken(token);
      if (user.role !== role) {
        // Hesap diğer girişe ait: açılan oturum kapatılır.
        await api("/api/auth/logout", { method: "POST" }).catch(() => {});
        clearToken();
        const other = ROLES[user.role].title;
        setError(`Bu hesap buradan giriş yapamaz. "${other}" ekranını kullanın.`);
        setBusy(false);
        return;
      }
      onLogin(user);
    } catch (err) {
      setError(err.status === 401 ? "Kullanıcı adı veya şifre hatalı" : err.message);
      setBusy(false);
    }
  }

  return (
    <main className="login-page">
      <form className="login-card" onSubmit={handleSubmit}>
        <h1>{ROLES[role].title}</h1>
        <p className="muted">LabGuard laboratuvar ekipman takip sistemi</p>

        <label htmlFor="username">Kullanıcı adı</label>
        <input
          id="username"
          type="text"
          autoCapitalize="none"
          spellCheck={false}
          autoComplete="username"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          required
          autoFocus
        />

        <label htmlFor="password">Şifre</label>
        <PasswordInput
          id="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        {error && <p className="error" role="alert">{error}</p>}

        <button type="submit" disabled={busy}>
          {busy ? "Giriş yapılıyor…" : "Giriş yap"}
        </button>
        <button type="button" className="secondary" onClick={onBack} disabled={busy}>
          Geri
        </button>
      </form>
    </main>
  );
}
