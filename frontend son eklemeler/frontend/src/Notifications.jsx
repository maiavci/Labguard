import { useEffect, useState } from "react";
import { api } from "./api.js";
import { formatTime } from "./format.js";

const TYPE_LABELS = {
  borrowed: "Ödünç alındı",
  due_reminder: "İade hatırlatması",
  thanks: "Teşekkür",
};

const formatDate = (iso) => new Date(iso).toLocaleDateString("tr-TR", { dateStyle: "medium" });

// Bildirimler her kullanıcının kendisine aittir; backend son 50 bildirimi döner.
export default function Notifications({ onExpired, onUnreadChange }) {
  const [items, setItems] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const fail = (err) => (err.status === 401 ? onExpired() : setError(err.message));

  async function load() {
    setError("");
    try {
      const list = await api("/api/notifications");
      setItems(list);
      onUnreadChange?.(list.filter((n) => !n.read).length);
    } catch (err) {
      fail(err);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function markRead(ids) {
    setBusy(true);
    setError("");
    try {
      for (const id of ids) await api(`/api/notifications/${id}/read`, { method: "POST" });
    } catch (err) {
      fail(err);
    } finally {
      setBusy(false);
      await load();
    }
  }

  const unread = items?.filter((n) => !n.read) ?? [];

  return (
    <section>
      <div className="section-head">
        <h2>Bildirimler {items && <span className="muted small">({unread.length} okunmamış)</span>}</h2>
        <span className="actions">
          {unread.length > 0 && (
            <button className="secondary" disabled={busy} onClick={() => markRead(unread.map((n) => n.id))}>
              Tümünü okundu say
            </button>
          )}
          <button className="secondary" disabled={busy} onClick={load}>Yenile</button>
        </span>
      </div>

      {error && <p className="error" role="alert">{error}</p>}
      {!items && !error && <p className="muted">Yükleniyor…</p>}
      {items && items.length === 0 && <p className="muted">Bildirim yok.</p>}

      <ul className="notifications">
        {items?.map((n) => (
          <li key={n.id} className={n.read ? "read" : "unread"}>
            <div>
              <div className="notification-head">
                <span className={`badge ${n.type === "due_reminder" ? "warn" : n.type === "thanks" ? "ok" : ""}`}>
                  {TYPE_LABELS[n.type] ?? n.type}
                </span>
                <span className="muted small">{formatTime(n.created_at)}</span>
              </div>
              <p>{n.message}</p>
              {n.type !== "thanks" && <p className="muted small">Son iade günü: {formatDate(n.due_at)}</p>}
            </div>
            {!n.read && (
              <button className="secondary" disabled={busy} onClick={() => markRead([n.id])}>
                Okundu
              </button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
