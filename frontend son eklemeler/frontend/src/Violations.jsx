import { useEffect, useState } from "react";
import { api } from "./api.js";
import { toUsername } from "./accounts.js";
import { formatTime } from "./format.js";
import Freezes from "./Freezes.jsx";

// Backend'deki kural (routes/violations.py): her 3. ihlalde hesap 10 gün dondurulur.
const VIOLATIONS_PER_FREEZE = 3;
const FREEZE_DAYS = 10;
const REASONS = ["Geç iade", "Kayıp ekipman", "Hasarlı iade", "Kayıt dışı alma"];

const EMPTY = { user_id: "", loan_id: "", reason: "" };

export default function Violations({ currentUser, onExpired }) {
  const [violations, setViolations] = useState(null);
  const [users, setUsers] = useState([]);
  const [loans, setLoans] = useState([]);
  const [form, setForm] = useState(EMPTY);
  const [filterUser, setFilterUser] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [freezeVersion, setFreezeVersion] = useState(0);

  const fail = (err) => (err.status === 401 ? onExpired() : setError(err.message));

  async function load() {
    try {
      const [v, u, l] = await Promise.all([
        api("/api/admin/violations"),
        api("/api/admin/users"),
        api("/api/loans?limit=500"),
      ]);
      setViolations(v);
      setUsers(u);
      setLoans(l);
    } catch (err) {
      fail(err);
    }
  }

  useEffect(() => {
    load();
  }, []);

  const userById = new Map(users.map((u) => [u.id, u]));
  const loanById = new Map(loans.map((l) => [l.id, l]));
  const countFor = (userId) => (violations ?? []).filter((v) => v.user_id === userId).length;
  const selectedUser = form.user_id ? Number(form.user_id) : null;
  // Ödünç cevabında user_id yok; gelirse o kullanılır, yoksa ada göre eşlenir. Yanlış eşleşmeyi
  // backend zaten reddeder ("Bu kullanıcıya ait böyle bir ödünç yok").
  const ownsLoan = (l) =>
    l.user_id != null ? l.user_id === selectedUser : l.user_name === userById.get(selectedUser)?.full_name;
  const userLoans = selectedUser ? loans.filter(ownsLoan) : [];

  const update = (field) => (e) => setForm((old) => ({ ...old, [field]: e.target.value, ...(field === "user_id" ? { loan_id: "" } : {}) }));

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const body = { user_id: selectedUser, reason: form.reason.trim() };
      if (form.loan_id) body.loan_id = Number(form.loan_id);
      await api("/api/admin/violations", { method: "POST", body });
      const user = userById.get(selectedUser);
      const total = countFor(selectedUser) + 1;
      setNotice(
        total % VIOLATIONS_PER_FREEZE === 0
          ? `${user.full_name} için ihlal kaydedildi (${total}. ihlal). Hesap ${FREEZE_DAYS} gün donduruldu.`
          : `${user.full_name} için ihlal kaydedildi (${total}. ihlal).`,
      );
      setForm(EMPTY);
      setFreezeVersion((n) => n + 1);
      await load();
    } catch (err) {
      fail(err);
    } finally {
      setBusy(false);
    }
  }

  const loanLabel = (loan) => (loan ? `${loan.equipment_name} (${formatTime(loan.taken_at)})` : "—");
  const visible = (violations ?? []).filter((v) => !filterUser || v.user_id === Number(filterUser));

  return (
    <>
      <section>
        <h2>Yeni ihlal</h2>
        <p className="muted small">
          Her {VIOLATIONS_PER_FREEZE}. ihlalde hesap {FREEZE_DAYS} gün dondurulur; dondurulan hesap ödünç alamaz.
        </p>
        <form className="user-form" onSubmit={submit}>
          <label>
            Kişi
            <select value={form.user_id} onChange={update("user_id")} required>
              <option value="">Seçin</option>
              {users.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.full_name} ({toUsername(u.email)}) – {countFor(u.id)} ihlal
                </option>
              ))}
            </select>
          </label>
          <label>
            İlgili ödünç (isteğe bağlı)
            <select value={form.loan_id} onChange={update("loan_id")} disabled={!selectedUser}>
              <option value="">Yok</option>
              {userLoans.map((l) => (
                <option key={l.id} value={l.id}>{loanLabel(l)}</option>
              ))}
            </select>
          </label>
          <label>
            Sebep
            <input value={form.reason} onChange={update("reason")} list="violation-reasons" maxLength={500} required />
            <datalist id="violation-reasons">
              {REASONS.map((r) => <option key={r} value={r} />)}
            </datalist>
          </label>
          <div>
            <button type="submit" disabled={busy}>İhlal kaydet</button>
          </div>
        </form>
        {error && <p className="error" role="alert">{error}</p>}
        {notice && <p className="notice" role="status">{notice}</p>}
      </section>

      <Freezes users={users} currentUser={currentUser} refreshKey={freezeVersion} onExpired={onExpired} />

      <section>
        <div className="section-head">
          <h2>İhlaller {violations && <span className="muted small">({visible.length})</span>}</h2>
          <span className="actions">
            <select aria-label="Kişiye göre süz" value={filterUser} onChange={(e) => setFilterUser(e.target.value)}>
              <option value="">Herkes</option>
              {users.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
            </select>
            <button className="secondary" onClick={load}>Yenile</button>
          </span>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Zaman</th>
                <th>Kişi</th>
                <th>Sebep</th>
                <th>İlgili ödünç</th>
                <th>Kaydeden</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((v) => (
                <tr key={v.id}>
                  <td>{formatTime(v.created_at)}</td>
                  <td>{userById.get(v.user_id)?.full_name ?? `#${v.user_id}`}</td>
                  <td>{v.reason}</td>
                  <td>{v.loan_id ? loanLabel(loanById.get(v.loan_id)) : "—"}</td>
                  <td>{userById.get(v.verified_by)?.full_name ?? `#${v.verified_by}`}</td>
                </tr>
              ))}
              {violations && visible.length === 0 && (
                <tr><td colSpan={5} className="muted">İhlal yok</td></tr>
              )}
              {!violations && !error && (
                <tr><td colSpan={5} className="muted">Yükleniyor…</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
