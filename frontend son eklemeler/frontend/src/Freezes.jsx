import { useEffect, useState } from "react";
import { api } from "./api.js";
import { formatTime } from "./format.js";

const DAY_MS = 24 * 60 * 60 * 1000;

function freezeStatus(freeze, now) {
  if (freeze.lifted_at) return { key: "lifted", label: "Erken açıldı", tone: "ok" };
  const starts = new Date(freeze.starts_at);
  const ends = new Date(freeze.ends_at);
  if (ends <= now) return { key: "ended", label: "Süresi doldu", tone: "" };
  // Art arda dondurmada yenisi öncekinin bitiminde başlar.
  if (starts > now) return { key: "waiting", label: "Sırada", tone: "warn" };
  return { key: "active", label: `Donmuş, ${Math.ceil((ends - now) / DAY_MS)} gün kaldı`, tone: "bad" };
}

// Dondurmalar (her 3. ihlalde 10 gün). Yönetici sebep yazarak erken açabilir; kendi dondurmasını açamaz.
export default function Freezes({ users, currentUser, refreshKey = 0, onExpired }) {
  const [freezes, setFreezes] = useState(null);
  const [showAll, setShowAll] = useState(false);
  const [lifting, setLifting] = useState(null); // { id, reason }
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const fail = (err) => (err.status === 401 ? onExpired() : setError(err.message));

  async function load() {
    try {
      setFreezes(await api("/api/admin/freezes"));
    } catch (err) {
      fail(err);
    }
  }

  useEffect(() => {
    load();
  }, [refreshKey]);

  const nameOf = (id) => users.find((u) => u.id === id)?.full_name ?? `#${id}`;

  async function lift(freeze) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api(`/api/admin/freezes/${freeze.id}/lift`, {
        method: "POST",
        body: { reason: lifting.reason.trim() },
      });
      setLifting(null);
      setNotice(`${nameOf(freeze.user_id)} kullanıcısının dondurması açıldı.`);
      await load();
    } catch (err) {
      fail(err);
    } finally {
      setBusy(false);
    }
  }

  const now = new Date();
  const rows = (freezes ?? []).map((f) => ({ freeze: f, status: freezeStatus(f, now) }));
  const current = rows.filter((r) => r.status.key === "active" || r.status.key === "waiting");
  const visible = showAll ? rows : current;

  function actionCell(freeze, status) {
    if (status.key !== "active" && status.key !== "waiting") {
      return freeze.lifted_at ? (
        <span className="muted small">
          {nameOf(freeze.lifted_by)}: {freeze.lift_reason}
        </span>
      ) : null;
    }
    if (freeze.user_id === currentUser.id) return <span className="muted small">Kendi hesabınız</span>;
    if (lifting?.id === freeze.id) {
      return (
        <form
          className="close-form"
          onSubmit={(e) => {
            e.preventDefault();
            lift(freeze);
          }}
        >
          <input
            aria-label="Açma sebebi"
            placeholder="Açma sebebi"
            value={lifting.reason}
            onChange={(e) => setLifting((old) => ({ ...old, reason: e.target.value }))}
            maxLength={500}
            required
            autoFocus
          />
          <button type="submit" disabled={busy}>Aç</button>
          <button type="button" className="secondary" onClick={() => setLifting(null)}>Vazgeç</button>
        </form>
      );
    }
    return (
      <button className="secondary" disabled={busy} onClick={() => setLifting({ id: freeze.id, reason: "" })}>
        Dondurmayı aç
      </button>
    );
  }

  return (
    <section>
      <div className="section-head">
        <h2>Dondurulan hesaplar {freezes && <span className="muted small">({current.length} süren)</span>}</h2>
        <span className="actions">
          <label className="small">
            <input type="checkbox" checked={showAll} onChange={(e) => setShowAll(e.target.checked)} /> Geçmişi de göster
          </label>
          <button className="secondary" onClick={load} disabled={busy}>Yenile</button>
        </span>
      </div>
      <p className="muted small">Dondurulan hesap ödünç alamaz. Erken açmak için sebep yazılması gerekir.</p>
      {error && <p className="error" role="alert">{error}</p>}
      {notice && <p className="notice" role="status">{notice}</p>}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Kişi</th>
              <th>Başlangıç</th>
              <th>Bitiş</th>
              <th>Durum</th>
              <th>İşlem</th>
            </tr>
          </thead>
          <tbody>
            {visible.map(({ freeze, status }) => (
              <tr key={freeze.id}>
                <td>{nameOf(freeze.user_id)}</td>
                <td>{formatTime(freeze.starts_at)}</td>
                <td>{formatTime(freeze.ends_at)}</td>
                <td><span className={`badge ${status.tone}`}>{status.label}</span></td>
                <td>{actionCell(freeze, status)}</td>
              </tr>
            ))}
            {freezes && visible.length === 0 && (
              <tr><td colSpan={5} className="muted">{showAll ? "Dondurma kaydı yok" : "Donmuş hesap yok"}</td></tr>
            )}
            {!freezes && !error && (
              <tr><td colSpan={5} className="muted">Yükleniyor…</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
