import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import { formatTime } from "./format.js";

// Canlı akış işlemleri göndermediği için liste birkaç saniyede bir yenilenir.
const POLL_MS = 2000;
const RECENT_SIZE = 5;

const KIND_LABELS = { borrow: "Ödünç alma", return: "İade" };

const STATUS_LABELS = {
  awaiting_confirm: "Onay bekliyor",
  awaiting_door: "Kapak bekleniyor",
  completed: "Tamamlandı",
  mismatch: "Ağırlık tutmadı, yöneticiye bildirildi",
  cancelled: "İptal edildi",
  expired: "Süresi doldu",
};

const DOOR_HINT = {
  borrow: "Kapağı açın, ekipmanı alın ve kapağı kapatın.",
  return: "Kapağı açın, ekipmanı yerine koyun ve kapağı kapatın.",
};

const statusTone = (status) =>
  status === "completed" ? "ok" : status === "mismatch" ? "bad" : "";

// Kart okutulunca oluşan ödünç/iade işlemini kişinin kendisi onaylar ya da iptal eder.
export default function Operations({ onExpired }) {
  const [operations, setOperations] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const onExpiredRef = useRef(onExpired);
  onExpiredRef.current = onExpired;

  async function load() {
    try {
      setOperations(await api("/api/operations"));
    } catch (err) {
      if (err.status === 401) onExpiredRef.current();
      else setError(err.message);
    }
  }

  useEffect(() => {
    let stopped = false;
    let timer;
    async function tick() {
      await load();
      if (!stopped) timer = setTimeout(tick, POLL_MS);
    }
    tick();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, []);

  async function act(op, action) {
    setBusy(true);
    setError("");
    try {
      await api(`/api/operations/${op.id}/${action}`, { method: "POST" });
    } catch (err) {
      if (err.status === 401) return onExpiredRef.current();
      setError(err.message);
    }
    await load();
    setBusy(false);
  }

  if (!operations) return null;
  const active = operations.find((op) => op.status === "awaiting_confirm" || op.status === "awaiting_door");
  const recent = operations.filter((op) => op !== active).slice(0, RECENT_SIZE);

  return (
    <section className={active ? "operation-active" : ""}>
      <h2>Ödünç / iade</h2>

      {active ? (
        <div className="operation">
          <div>
            <strong>{KIND_LABELS[active.kind]}: {active.equipment_name}</strong>
            <div className="muted small">Kart okutuldu: {formatTime(active.created_at)}</div>
          </div>
          {active.status === "awaiting_confirm" ? (
            <>
              <p>Bu işlemi siz mi başlattınız? Onaylamadan önce kapağın kapalı olması gerekir.</p>
              <div className="actions">
                <button disabled={busy} onClick={() => act(active, "confirm")}>Onayla</button>
                <button className="secondary" disabled={busy} onClick={() => act(active, "cancel")}>İptal</button>
              </div>
              <p className="muted small">5 dakika içinde onaylanmazsa işlem düşer.</p>
            </>
          ) : (
            <>
              <p>Onaylandı. {DOOR_HINT[active.kind]}</p>
              <p className="muted small">Kapak kapanınca ağırlık kontrol edilir ve sonuç burada görünür.</p>
              <div className="actions">
                <button className="secondary" disabled={busy} onClick={() => act(active, "cancel")}>İptal</button>
              </div>
            </>
          )}
        </div>
      ) : (
        <p className="muted">
          Bekleyen işlem yok. Ekipman almak ya da iade etmek için kartınızı ve ekipmanın etiketini
          dolaptaki okuyuculara okutun; işlem burada onayınıza gelir.
        </p>
      )}

      {error && <p className="error" role="alert">{error}</p>}

      {recent.length > 0 && (
        <ul className="event-list">
          {recent.map((op) => (
            <li key={op.id}>
              <span>
                {KIND_LABELS[op.kind]}: {op.equipment_name}{" "}
                <span className={`status ${statusTone(op.status)}`}>{STATUS_LABELS[op.status] ?? op.status}</span>
              </span>
              <span className="muted small">{formatTime(op.created_at)}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
