import { useState } from "react";
import { api } from "./api.js";
import PasswordInput from "./PasswordInput.jsx";

const EMPTY_FORM = { current: "", next: "", repeat: "" };

export default function PasswordForm({ onBack, onExpired }) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  const change = (field) => (e) => setForm((old) => ({ ...old, [field]: e.target.value }));

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setDone(false);
    if (form.next !== form.repeat) {
      setError("Yeni şifreler aynı değil");
      return;
    }
    setBusy(true);
    try {
      await api("/api/auth/password", {
        method: "POST",
        body: { current_password: form.current, new_password: form.next },
      });
      setForm(EMPTY_FORM);
      setDone(true);
    } catch (err) {
      if (err.status === 401) onExpired();
      else setError(err.status === 403 ? "Mevcut şifre hatalı" : err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section>
      <h2>Şifre değiştir</h2>
      <form className="user-form" onSubmit={handleSubmit}>
        <label>
          Mevcut şifre
          <PasswordInput
            autoComplete="current-password"
            value={form.current}
            onChange={change("current")}
            maxLength={128}
            required
            autoFocus
          />
        </label>
        <label>
          Yeni şifre (en az 8 karakter)
          <PasswordInput
            autoComplete="new-password"
            value={form.next}
            onChange={change("next")}
            minLength={8}
            maxLength={128}
            required
          />
        </label>
        <label>
          Yeni şifre (tekrar)
          <PasswordInput
            autoComplete="new-password"
            value={form.repeat}
            onChange={change("repeat")}
            maxLength={128}
            required
          />
        </label>
        <button type="submit" disabled={busy}>Şifreyi değiştir</button>
        <button type="button" className="secondary" onClick={onBack}>Geri</button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      {done && (
        <p className="notice" role="status">Şifreniz değiştirildi. Diğer cihazlardaki oturumlarınız kapatıldı.</p>
      )}
    </section>
  );
}
