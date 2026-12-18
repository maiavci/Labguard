import { useEffect, useState } from "react";
import { api } from "./api.js";
import { toUsername } from "./accounts.js";
import { formatTime } from "./format.js";

const TYPE_LABELS = { login: "Giriş", logout: "Çıkış" };

// GET /api/admin/logins backend'de henüz yok. Beklenen biçim README.md'de;
// uç eklendiğinde bu ekran değişiklik gerekmeden dolar.
export default function LoginHistory({ onExpired }) {
  const [records, setRecords] = useState(null);
  const [missing, setMissing] = useState(false);
  const [error, setError] = useState("");

  async function load() {
    setError("");
    setMissing(false);
    try {
      setRecords(await api("/api/admin/logins?limit=100"));
    } catch (err) {
      if (err.status === 401) onExpired();
      else if (err.status === 404) setMissing(true);
      else setError(err.message);
    }
  }

  useEffect(() => {
    load();
  }, []);

  return (
    <section>
      <div className="section-head">
        <h2>Giriş/çıkış kayıtları</h2>
        <button className="secondary" onClick={load}>Yenile</button>
      </div>

      {error && <p className="error" role="alert">{error}</p>}
      {missing && (
        <p className="muted">
          Backend giriş/çıkış kayıtlarını henüz tutmuyor. Bu özellik backend'e eklendiğinde kayıtlar
          burada görünecek.
        </p>
      )}
      {!records && !missing && !error && <p className="muted">Yükleniyor…</p>}

      {records && !missing && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Zaman</th>
                <th>Ad soyad</th>
                <th>Kullanıcı adı</th>
                <th>İşlem</th>
              </tr>
            </thead>
            <tbody>
              {records.map((r) => (
                <tr key={r.id}>
                  <td>{formatTime(r.created_at)}</td>
                  <td>{r.user_name}</td>
                  <td>{toUsername(r.email)}</td>
                  <td>{TYPE_LABELS[r.type] ?? r.type}</td>
                </tr>
              ))}
              {records.length === 0 && (
                <tr>
                  <td colSpan="4" className="muted">Kayıt yok</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
