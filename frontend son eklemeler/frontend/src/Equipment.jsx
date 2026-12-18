import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";

// Yazmayı bitirince arama yapılır, her tuşta değil.
const SEARCH_DELAY_MS = 300;

// "lost" alanı backend'de henüz yok; gelirse kayıp ekipman ayrıca gösterilir.
function status(item) {
  if (item.lost) return { label: "Kayıp", tone: "bad" };
  if (item.available) return { label: "Müsait", tone: "ok" };
  return { label: "Ödünçte", tone: "warn" };
}

export default function Equipment({ isAdmin = false, onExpired, onChanged, refreshKey = 0 }) {
  const [query, setQuery] = useState("");
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [confirmId, setConfirmId] = useState(null);
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);
  const latestRequest = useRef(0);

  useEffect(() => {
    const timer = setTimeout(async () => {
      // Yavaş gelen eski bir cevap yeni aramanın üzerine yazmasın.
      const request = ++latestRequest.current;
      try {
        const result = await api(`/api/equipment?q=${encodeURIComponent(query.trim())}`);
        if (request === latestRequest.current) {
          setItems(result);
          setError("");
        }
      } catch (err) {
        if (err.status === 401) onExpired();
        else if (request === latestRequest.current) setError(err.message);
      }
    }, SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [query, onExpired, refreshKey, reload]);

  // POST /api/admin/equipment/{id}/found backend'de henüz yok (bkz. README.md).
  async function markFound(item) {
    setConfirmId(null);
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api(`/api/admin/equipment/${item.id}/found`, { method: "POST" });
      setNotice(`${item.name} bulundu olarak işaretlendi.`);
      setReload((n) => n + 1);
      onChanged?.();
    } catch (err) {
      if (err.status === 401) onExpired();
      // Uç yokken FastAPI "Not Found" döner; kayıt bulunamadığında kendi mesajını yazar.
      else if (err.status === 404 && err.message === "Not Found")
        setError("İşaretlenmedi: backend \"Bulundu\" işlemini henüz desteklemiyor.");
      else setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const counts = items && {
    available: items.filter((i) => status(i).tone === "ok").length,
    total: items.length,
  };

  return (
    <section>
      <div className="section-head">
        <h2>Ekipman listesi</h2>
        {counts && (
          <span className="muted small">
            {counts.total} ekipman, {counts.available} müsait
          </span>
        )}
      </div>

      <input
        className="search"
        type="search"
        placeholder="Ekipman adıyla ara"
        aria-label="Ekipman ara"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />

      {error && <p className="error" role="alert">{error}</p>}
      {notice && <p className="notice" role="status">{notice}</p>}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Ekipman</th>
              <th>Dolap / konum</th>
              <th className="num">Ağırlık (g)</th>
              <th>Durum</th>
              {isAdmin && <th>İşlem</th>}
            </tr>
          </thead>
          <tbody>
            {items?.map((item) => {
              const { label, tone } = status(item);
              return (
                <tr key={item.id}>
                  <td>{item.name}</td>
                  <td>{item.location}</td>
                  <td className="num">{item.weight_g.toLocaleString("tr-TR")}</td>
                  <td>
                    <span className={`badge ${tone}`}>{label}</span>
                  </td>
                  {isAdmin && (
                    <td>
                      {item.lost &&
                        (confirmId === item.id ? (
                          <span className="actions">
                            <span className="small">Bulundu mu?</span>
                            <button disabled={busy} onClick={() => markFound(item)}>Evet</button>
                            <button className="secondary" onClick={() => setConfirmId(null)}>Vazgeç</button>
                          </span>
                        ) : (
                          <button className="secondary" disabled={busy} onClick={() => setConfirmId(item.id)}>
                            Bulundu
                          </button>
                        ))}
                    </td>
                  )}
                </tr>
              );
            })}
            {items?.length === 0 && (
              <tr>
                <td colSpan={isAdmin ? 5 : 4} className="muted">
                  {query.trim() ? "Aramayla eşleşen ekipman yok" : "Kayıtlı ekipman yok"}
                </td>
              </tr>
            )}
            {!items && !error && (
              <tr>
                <td colSpan={isAdmin ? 5 : 4} className="muted">Yükleniyor…</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
