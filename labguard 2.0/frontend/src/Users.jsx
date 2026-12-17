import { useEffect, useState } from "react";
import { api } from "./api.js";
import PasswordInput from "./PasswordInput.jsx";
import { ROLE_LABELS, toEmail, toUsername } from "./accounts.js";

const EMPTY_FORM = { full_name: "", username: "", password: "", role: "user", card_uid: "" };

const otherRole = (user) => (user.role === "admin" ? "user" : "admin");

// Silme ve yetki değiştirme uçları backend'de henüz yok (bkz. README.md). Bugünkü backend
// silmeye 405, yetkiye 422 döner; `unsupported` bu durumda ne yazılacağını belirler.
const ACTIONS = {
  role: {
    question: (u) => `${ROLE_LABELS[otherRole(u)]} yapılsın mı?`,
    request: (u) => api(`/api/admin/users/${u.id}`, { method: "PATCH", body: { role: otherRole(u) } }),
    done: (u) => `${u.full_name} artık ${ROLE_LABELS[otherRole(u)]}.`,
    unsupported: { status: 422, message: "Yetki değiştirilmedi: backend bunu henüz desteklemiyor." },
  },
  close: {
    question: () => "Hesap kapatılsın mı?",
    request: (u) => api(`/api/admin/users/${u.id}/deactivate`, { method: "POST" }),
    done: (u) => `${u.full_name} hesabı kapatıldı.`,
  },
  open: {
    request: (u) => api(`/api/admin/users/${u.id}/activate`, { method: "POST" }),
    done: (u) => `${u.full_name} hesabı yeniden açıldı.`,
  },
  remove: {
    question: () => "Kalıcı olarak silinsin mi?",
    request: (u) => api(`/api/admin/users/${u.id}`, { method: "DELETE" }),
    done: (u) => `${u.full_name} silindi.`,
    unsupported: { status: 405, message: "Kayıt silinmedi: backend kalıcı silmeyi henüz desteklemiyor." },
  },
};

// Yalnızca yöneticiye gösterilir; yetkiyi asıl denetleyen backend'dir.
export default function Users({ currentUser, onExpired }) {
  const [users, setUsers] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [pending, setPending] = useState(null); // onay bekleyen { id, action }
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // İşlemi çalıştırır, ardından listeyi yeniler. Başarılıysa true döner.
  async function run(action, message, unsupported) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await action();
      setUsers(await api("/api/admin/users"));
      setNotice(message);
      return true;
    } catch (err) {
      if (err.status === 401) onExpired();
      else if (err.status === unsupported?.status) setError(unsupported.message);
      else if (err.status === 409 && err.message.startsWith("Bu e-posta"))
        setError("Bu kullanıcı adı ya da kart zaten kayıtlı");
      else setError(err.message);
      return false;
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    api("/api/admin/users")
      .then(setUsers)
      .catch((err) => (err.status === 401 ? onExpired() : setError(err.message)));
  }, [onExpired]);

  const change = (field) => (e) => setForm((old) => ({ ...old, [field]: e.target.value }));

  async function handleCreate(e) {
    e.preventDefault();
    const created = await run(
      () =>
        api("/api/admin/users", {
          method: "POST",
          body: {
            full_name: form.full_name,
            email: toEmail(form.username),
            password: form.password,
            role: form.role,
            card_uid: form.card_uid.trim() || null,
          },
        }),
      `${form.full_name.trim()} kaydedildi (${ROLE_LABELS[form.role]}).`,
    );
    if (created) setForm(EMPTY_FORM);
  }

  function runAction(user, name) {
    const action = ACTIONS[name];
    return run(() => action.request(user), action.done(user), action.unsupported);
  }

  function confirm(user) {
    const { action } = pending;
    setPending(null);
    runAction(user, action);
  }

  return (
    <>
      <section>
        <h2>Yeni kayıt</h2>
        <form className="user-form" onSubmit={handleCreate}>
          <label>
            Ad soyad
            <input value={form.full_name} onChange={change("full_name")} maxLength={100} required />
          </label>
          <label>
            Kullanıcı adı
            <input
              value={form.username}
              onChange={change("username")}
              autoCapitalize="none"
              autoComplete="off"
              spellCheck={false}
              required
            />
          </label>
          <label>
            İlk şifre (en az 8 karakter)
            <PasswordInput
              value={form.password}
              onChange={change("password")}
              autoComplete="new-password"
              minLength={8}
              maxLength={128}
              required
            />
          </label>
          <label>
            Yetki
            <select value={form.role} onChange={change("role")}>
              <option value="user">Görevli</option>
              <option value="admin">Yönetici</option>
            </select>
          </label>
          <label>
            Kart numarası (isteğe bağlı)
            <input value={form.card_uid} onChange={change("card_uid")} maxLength={64} autoComplete="off" />
          </label>
          <button type="submit" disabled={busy}>Kaydet</button>
        </form>
        <p className="muted small">
          İlk şifreyi kişiye siz iletirsiniz. Kişi giriş yaptıktan sonra "Şifre değiştir" ile kendi
          şifresini belirler; yeni şifreyi siz göremezsiniz.
        </p>
        {error && <p className="error" role="alert">{error}</p>}
        {notice && <p className="notice" role="status">{notice}</p>}
      </section>

      <section>
        <h2>Kayıtlı kişiler</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Ad soyad</th>
                <th>Kullanıcı adı</th>
                <th>Yetki</th>
                <th>Kart</th>
                <th>Durum</th>
                <th>İşlem</th>
              </tr>
            </thead>
            <tbody>
              {users?.map((u) => (
                <tr key={u.id} className={u.active ? "" : "closed"}>
                  <td>{u.full_name}</td>
                  <td>{toUsername(u.email)}</td>
                  <td>
                    <span className={`role ${u.role === "admin" ? "admin" : ""}`}>{ROLE_LABELS[u.role]}</span>
                  </td>
                  <td>{u.card_uid ?? "—"}</td>
                  <td>{u.active ? "Açık" : "Kapalı"}</td>
                  <td>
                    {u.id === currentUser.id ? (
                      <span className="muted small">Sizin hesabınız</span>
                    ) : pending?.id === u.id ? (
                      <span className="actions">
                        <span className="small">{ACTIONS[pending.action].question(u)}</span>
                        <button className="danger" disabled={busy} onClick={() => confirm(u)}>Evet</button>
                        <button className="secondary" onClick={() => setPending(null)}>Vazgeç</button>
                      </span>
                    ) : (
                      <span className="actions">
                        <button className="secondary" disabled={busy} onClick={() => setPending({ id: u.id, action: "role" })}>
                          {ROLE_LABELS[otherRole(u)]} yap
                        </button>
                        {u.active ? (
                          <button className="secondary" disabled={busy} onClick={() => setPending({ id: u.id, action: "close" })}>
                            Hesabı kapat
                          </button>
                        ) : (
                          <button className="secondary" disabled={busy} onClick={() => runAction(u, "open")}>
                            Yeniden aç
                          </button>
                        )}
                        <button className="secondary delete" disabled={busy} onClick={() => setPending({ id: u.id, action: "remove" })}>
                          Sil
                        </button>
                      </span>
                    )}
                  </td>
                </tr>
              ))}
              {!users && (
                <tr>
                  <td colSpan="6" className="muted">{error ? "Liste alınamadı" : "Yükleniyor…"}</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <p className="muted small">
          Kapatılan hesap giriş yapamaz ve kartı kabul edilmez. Geçmişi korunur, istenirse yeniden açılır.
        </p>
      </section>
    </>
  );
}
