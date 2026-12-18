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
  const [resetting, setResetting] = useState(null); // şifresi sıfırlanan { id, password }
  const [editing, setEditing] = useState(null); // düzenlenen { id, full_name, card_uid }
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // İşlemi çalıştırır, ardından listeyi yeniler. Başarılıysa true döner.
  async function run(action, message, unsupported, conflict = "Bu kullanıcı adı ya da kart zaten kayıtlı") {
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
      else if (err.status === 409 && err.message.startsWith("Bu e-posta")) setError(conflict);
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

  // Şifresini unutan kişiye yeni şifre. Backend kişinin açık oturumlarını da kapatır.
  async function resetPassword(e, user) {
    e.preventDefault();
    if (resetting.password.length < 8) {
      setNotice("");
      setError("Yeni şifre en az 8 karakter olmalı.");
      return;
    }
    const done = await run(
      () => api(`/api/admin/users/${user.id}/password`, { method: "POST", body: { password: resetting.password } }),
      `${user.full_name} için yeni şifre kaydedildi. Şifreyi kişiye iletin; açık oturumları kapatıldı.`,
    );
    if (done) setResetting(null);
  }

  // Ad ve kart numarası sonradan düzeltilir. Kart boş bırakılırsa kişinin kartı kaldırılır.
  async function saveEdit(e, user) {
    e.preventDefault();
    const fullName = editing.full_name.trim();
    const card = editing.card_uid.trim();
    const done = await run(
      () =>
        api(`/api/admin/users/${user.id}`, {
          method: "PATCH",
          body: { full_name: fullName, card_uid: card || null },
        }),
      `${fullName} kaydı güncellendi.`,
      undefined,
      "Bu kart numarası başka bir kişide kayıtlı",
    );
    if (done) setEditing(null);
  }

  function startEdit(user) {
    setPending(null);
    setResetting(null);
    setEditing({ id: user.id, full_name: user.full_name, card_uid: user.card_uid ?? "" });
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
              {users?.map((u) => {
                const isEditing = editing?.id === u.id;
                return (
                <tr key={u.id} className={`${u.active ? "" : "closed"} ${isEditing ? "editing" : ""}`}>
                  <td>
                    {isEditing ? (
                      <input
                        form="edit-user"
                        aria-label="Ad soyad"
                        value={editing.full_name}
                        onChange={(e) => setEditing((old) => ({ ...old, full_name: e.target.value }))}
                        maxLength={100}
                        required
                        autoFocus
                      />
                    ) : (
                      u.full_name
                    )}
                  </td>
                  <td>{toUsername(u.email)}</td>
                  <td>
                    <span className={`role ${u.role === "admin" ? "admin" : ""}`}>{ROLE_LABELS[u.role]}</span>
                  </td>
                  <td>
                    {isEditing ? (
                      <input
                        form="edit-user"
                        aria-label="Kart numarası"
                        placeholder="Kart yok"
                        value={editing.card_uid}
                        onChange={(e) => setEditing((old) => ({ ...old, card_uid: e.target.value }))}
                        maxLength={64}
                        autoComplete="off"
                      />
                    ) : (
                      u.card_uid ?? "—"
                    )}
                  </td>
                  <td>{u.active ? "Açık" : "Kapalı"}</td>
                  <td>
                    {u.id === currentUser.id ? (
                      <span className="muted small">Sizin hesabınız</span>
                    ) : isEditing ? (
                      <form id="edit-user" className="actions" onSubmit={(e) => saveEdit(e, u)}>
                        <button type="submit" disabled={busy}>Kaydet</button>
                        <button type="button" className="secondary" onClick={() => setEditing(null)}>Vazgeç</button>
                      </form>
                    ) : resetting?.id === u.id ? (
                      <form className="close-form" onSubmit={(e) => resetPassword(e, u)}>
                        <PasswordInput
                          aria-label="Yeni şifre"
                          placeholder="Yeni şifre (en az 8 karakter)"
                          value={resetting.password}
                          onChange={(e) => setResetting((old) => ({ ...old, password: e.target.value }))}
                          autoComplete="new-password"
                          minLength={8}
                          maxLength={128}
                          required
                          autoFocus
                        />
                        <button type="submit" disabled={busy}>Kaydet</button>
                        <button type="button" className="secondary" onClick={() => setResetting(null)}>Vazgeç</button>
                      </form>
                    ) : pending?.id === u.id ? (
                      <span className="actions">
                        <span className="small">{ACTIONS[pending.action].question(u)}</span>
                        <button className="danger" disabled={busy} onClick={() => confirm(u)}>Evet</button>
                        <button className="secondary" onClick={() => setPending(null)}>Vazgeç</button>
                      </span>
                    ) : (
                      <span className="actions">
                        <button className="secondary" disabled={busy} onClick={() => startEdit(u)}>
                          Düzenle
                        </button>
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
                        <button
                          className="secondary"
                          disabled={busy}
                          onClick={() => {
                            setPending(null);
                            setEditing(null);
                            setResetting({ id: u.id, password: "" });
                          }}
                        >
                          Şifre sıfırla
                        </button>
                        <button className="secondary delete" disabled={busy} onClick={() => setPending({ id: u.id, action: "remove" })}>
                          Sil
                        </button>
                      </span>
                    )}
                  </td>
                </tr>
                );
              })}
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
          Şifresini unutan kişiye "Şifre sıfırla" ile yeni şifre verin; kişi girdikten sonra kendi
          şifresini belirlemeli.
        </p>
      </section>
    </>
  );
}
