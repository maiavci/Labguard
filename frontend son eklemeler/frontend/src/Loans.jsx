import { useEffect, useState } from "react";
import { api } from "./api.js";
import { formatTime } from "./format.js";

const DAY_MS = 24 * 60 * 60 * 1000;

const formatDate = (iso) => new Date(iso).toLocaleDateString("tr-TR", { dateStyle: "medium" });

// Ödünç kaydının durumu: elde mi, gecikmiş mi, iade edilmiş mi.
function loanStatus(loan, now) {
  // "lost" alanı backend'de henüz yok; kayıp kapatma ucu eklenince gelmesi bekleniyor.
  if (loan.lost) return { key: "lost", label: "Kayıp", tone: "bad" };
  const due = new Date(loan.due_at);
  if (loan.returned_at) {
    return new Date(loan.returned_at) > due
      ? { key: "returned", label: "Geç iade edildi", tone: "warn" }
      : { key: "returned", label: "İade edildi", tone: "ok" };
  }
  const days = Math.ceil((due - now) / DAY_MS);
  if (days < 0) return { key: "overdue", label: `${-days} gün gecikti`, tone: "bad" };
  if (days === 0) return { key: "active", label: "Bugün iade edilmeli", tone: "warn" };
  return { key: "active", label: `${days} gün kaldı`, tone: "" };
}

// Elden iade / kayıp: POST /api/admin/loans/{id}/close backend'de henüz yok (bkz. README.md).
const CLOSE_ACTIONS = {
  hand: { button: "Elden iade", reason: "Elden teslim etti", lost: false, done: "elden iade edildi" },
  lost: { button: "Kayıp", reason: "Kaybetti", lost: true, done: "kayıp olarak kapatıldı" },
};

const FILTERS = [
  { key: "all", label: "Tümü" },
  { key: "active", label: "Elde olanlar" },
  { key: "overdue", label: "Gecikenler" },
  { key: "returned", label: "İade edilenler" },
  { key: "lost", label: "Kayıp" },
];

export default function Loans({ isAdmin, onExpired }) {
  const [loans, setLoans] = useState(null);
  const [filter, setFilter] = useState("all");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [closing, setClosing] = useState(null); // { id, action, reason }
  const [busy, setBusy] = useState(false);

  async function load() {
    setError("");
    try {
      setLoans(await api("/api/loans?limit=500"));
    } catch (err) {
      if (err.status === 401) onExpired();
      else setError(err.message);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function closeLoan(loan) {
    const action = CLOSE_ACTIONS[closing.action];
    const reason = closing.reason.trim();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api(`/api/admin/loans/${loan.id}/close`, {
        method: "POST",
        body: { reason, lost: action.lost },
      });
      setClosing(null);
      setNotice(`${loan.equipment_name} (${loan.user_name}) ${action.done}.`);
      await load();
    } catch (err) {
      if (err.status === 401) onExpired();
      // Uç yokken FastAPI "Not Found" döner; kayıt bulunamadığında kendi mesajını yazar.
      else if (err.status === 404 && err.message === "Not Found")
        setError("Ödünç kapatılmadı: backend elden iade ve kayıp kapatmayı henüz desteklemiyor.");
      else setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function actionsCell(loan, status) {
    if (status.key === "returned" || status.key === "lost") return null;
    if (closing?.id === loan.id) {
      const action = CLOSE_ACTIONS[closing.action];
      return (
        <form
          className="close-form"
          onSubmit={(e) => {
            e.preventDefault();
            closeLoan(loan);
          }}
        >
          <input
            aria-label="Açıklama"
            value={closing.reason}
            onChange={(e) => setClosing((old) => ({ ...old, reason: e.target.value }))}
            maxLength={200}
            required
            autoFocus
          />
          <button type="submit" className={action.lost ? "danger" : ""} disabled={busy}>
            {action.button} olarak kapat
          </button>
          <button type="button" className="secondary" onClick={() => setClosing(null)}>Vazgeç</button>
        </form>
      );
    }
    return (
      <span className="actions">
        {Object.entries(CLOSE_ACTIONS).map(([key, action]) => (
          <button
            key={key}
            className={`secondary ${action.lost ? "delete" : ""}`}
            disabled={busy}
            onClick={() => setClosing({ id: loan.id, action: key, reason: action.reason })}
          >
            {action.button}
          </button>
        ))}
      </span>
    );
  }

  const now = new Date();
  const rows = (loans ?? []).map((loan) => ({ loan, status: loanStatus(loan, now) }));
  const count = (key) => rows.filter((r) => r.status.key === key).length;
  const visible = rows.filter(({ status }) =>
    filter === "all"
      ? true
      : filter === "active"
        ? status.key === "active" || status.key === "overdue"
        : status.key === filter,
  );

  return (
    <section>
      <div className="section-head">
        <h2>Ödünç geçmişi</h2>
        <button className="secondary" onClick={load}>Yenile</button>
      </div>
      <p className="muted small">
        {isAdmin ? "Laboratuvardaki bütün ödünç kayıtları." : "Sizin ödünç kayıtlarınız."} Ödünç süresi 15
        gündür.
      </p>

      {loans && (
        <div className="loan-summary">
          <span><strong>{count("active") + count("overdue")}</strong> elde</span>
          <span className={count("overdue") ? "bad" : ""}><strong>{count("overdue")}</strong> gecikmiş</span>
          <span><strong>{count("returned")}</strong> iade edilmiş</span>
          {count("lost") > 0 && <span className="bad"><strong>{count("lost")}</strong> kayıp</span>}
        </div>
      )}

      <nav className="tabs small-tabs" aria-label="Süzgeç">
        {FILTERS.map((f) => (
          <button key={f.key} aria-pressed={filter === f.key} onClick={() => setFilter(f.key)}>
            {f.label}
          </button>
        ))}
      </nav>

      {error && <p className="error" role="alert">{error}</p>}
      {notice && <p className="notice" role="status">{notice}</p>}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Ekipman</th>
              {isAdmin && <th>Kişi</th>}
              <th>Alındı</th>
              <th>Son iade günü</th>
              <th>İade edildi</th>
              <th>Durum</th>
              {isAdmin && <th>İşlem</th>}
            </tr>
          </thead>
          <tbody>
            {visible.map(({ loan, status }) => (
              <tr key={loan.id} className={status.key === "overdue" ? "overdue" : ""}>
                <td>{loan.equipment_name}</td>
                {isAdmin && <td>{loan.user_name}</td>}
                <td>{formatTime(loan.taken_at)}</td>
                <td>{formatDate(loan.due_at)}</td>
                <td>{loan.returned_at ? formatTime(loan.returned_at) : "—"}</td>
                <td>
                  <span className={`badge ${status.tone}`}>{status.label}</span>
                </td>
                {isAdmin && <td>{actionsCell(loan, status)}</td>}
              </tr>
            ))}
            {loans && visible.length === 0 && (
              <tr>
                <td colSpan={isAdmin ? 7 : 5} className="muted">Kayıt yok</td>
              </tr>
            )}
            {!loans && !error && (
              <tr>
                <td colSpan={isAdmin ? 7 : 5} className="muted">Yükleniyor…</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
