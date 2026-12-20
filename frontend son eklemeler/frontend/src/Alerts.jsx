import { useEffect, useState } from "react";
import { api } from "./api.js";
import { formatTime } from "./format.js";

const grams = (value) => `${value > 0 ? "+" : ""}${value.toLocaleString("tr-TR")} g`;

function kindLabel(alert) {
  if (alert.operation_id == null) return "Kayıt dışı değişiklik";
  return alert.expected_change_g < 0 ? "Ödünç alma" : "İade";
}

// Backend uyarı cevabında henüz user_name ve equipment_name göndermiyor. Gelirlerse onlar
// kullanılır; gelmezse uyarı bir ödünç kaydına bağlıysa kişi ve ekipman ödünç geçmişinden bulunur.
function who(alert, loans) {
  const loan = loans.get(alert.loan_id);
  return {
    user: alert.user_name ?? loan?.user_name ?? "—",
    equipment: alert.equipment_name ?? loan?.equipment_name ?? "—",
  };
}

export default function Alerts({ onExpired }) {
  const [alerts, setAlerts] = useState(null);
  const [loans, setLoans] = useState(new Map());
  const [pending, setPending] = useState(null); // onay bekleyen { id, applyStock }
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const fail = (err) => (err.status === 401 ? onExpired() : setError(err.message));

  async function load() {
    try {
      const [alertList, loanList] = await Promise.all([
        api("/api/admin/alerts"),
        api("/api/loans?limit=500"),
      ]);
      setAlerts(alertList);
      setLoans(new Map(loanList.map((loan) => [loan.id, loan])));
    } catch (err) {
      fail(err);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function resolve(alert, applyStock) {
    setPending(null);
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api(`/api/admin/alerts/${alert.id}/resolve`, {
        method: "POST",
        body: { apply_stock: applyStock },
      });
      setNotice(applyStock ? "Stok güncellendi, uyarı kapatıldı." : "Stok değiştirilmedi, uyarı kapatıldı.");
      await load();
    } catch (err) {
      fail(err);
    } finally {
      setBusy(false);
    }
  }

  const open = alerts?.filter((a) => !a.resolved_at) ?? [];
  const closed = alerts?.filter((a) => a.resolved_at) ?? [];

  function row(alert) {
    const { user, equipment } = who(alert, loans);
    const isPending = pending?.id === alert.id;
    return (
      <tr key={alert.id}>
        <td>{formatTime(alert.created_at)}</td>
        <td>{kindLabel(alert)}</td>
        <td>{user}</td>
        <td>{equipment}</td>
        <td className="num">{grams(alert.expected_change_g)}</td>
        <td className="num">{grams(alert.measured_change_g)}</td>
        <td>
          {alert.resolved_at ? (
            <span className="muted small">Kapatıldı: {formatTime(alert.resolved_at)}</span>
          ) : isPending ? (
            <span className="actions">
              <span className="small">{pending.applyStock ? "Stok güncellensin mi?" : "Stok olduğu gibi kalsın mı?"}</span>
              <button className="danger" disabled={busy} onClick={() => resolve(alert, pending.applyStock)}>Evet</button>
              <button className="secondary" onClick={() => setPending(null)}>Vazgeç</button>
            </span>
          ) : (
            <span className="actions">
              {/* Kayıt dışı değişiklikte güncellenecek işlem yoktur; backend yalnızca false kabul eder. */}
              {alert.operation_id != null && (
                <button disabled={busy} onClick={() => setPending({ id: alert.id, applyStock: true })}>
                  Stoku güncelle
                </button>
              )}
              <button className="secondary" disabled={busy} onClick={() => setPending({ id: alert.id, applyStock: false })}>
                Güncelleme
              </button>
            </span>
          )}
        </td>
      </tr>
    );
  }

  const head = (
    <thead>
      <tr>
        <th>Zaman</th>
        <th>İşlem</th>
        <th>Kişi</th>
        <th>Ekipman</th>
        <th className="num">Beklenen</th>
        <th className="num">Ölçülen</th>
        <th>Karar</th>
      </tr>
    </thead>
  );

  return (
    <>
      <section>
        <div className="section-head">
          <h2>Ağırlık uyarıları {alerts && <span className="muted small">({open.length} açık)</span>}</h2>
          <button className="secondary" onClick={load} disabled={busy}>Yenile</button>
        </div>
        <p className="muted small">
          Kapak kapandığında ağırlık farkı ekipmanın ağırlığıyla uyuşmazsa uyarı açılır ve stok değişmez.
          Dolabı kontrol edin: işlem gerçekten olduysa <strong>Stoku güncelle</strong>, olmadıysa{" "}
          <strong>Güncelleme</strong> deyin.
        </p>
        {error && <p className="error" role="alert">{error}</p>}
        {notice && <p className="notice" role="status">{notice}</p>}
        {!alerts && !error && <p className="muted">Yükleniyor…</p>}
        {alerts && open.length === 0 && <p className="muted">Açık uyarı yok.</p>}
        {open.length > 0 && (
          <div className="table-wrap">
            <table>
              {head}
              <tbody>{open.map(row)}</tbody>
            </table>
          </div>
        )}
      </section>

      {closed.length > 0 && (
        <section>
          <h2>Kapatılan uyarılar</h2>
          <div className="table-wrap">
            <table>
              {head}
              <tbody>{closed.map(row)}</tbody>
            </table>
          </div>
        </section>
      )}
    </>
  );
}
