import { useEffect, useState } from "react";
import { api } from "./api.js";

const EMPTY_FORM = { name: "", rfid_tag: "", weight_g: "", location: "" };
// Bundan küçük değişiklikler kayıt dışı sayılmaz (backend loans.py, MAX_TOLERANCE_G).
const TOLERANCE_G = 20;

// Yönetici için ekipman ekleme ve düzenleme. Kaydedince onSaved çağrılır.
export default function EquipmentAdmin({ onExpired, onSaved }) {
  const [items, setItems] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [editing, setEditing] = useState(null); // düzenlenen ekipman, yoksa null
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const fail = (err) => (err.status === 401 ? onExpired() : setError(err.message));

  useEffect(() => {
    api("/api/admin/equipment").then(setItems).catch(fail);
  }, []);

  const change = (field) => (e) => setForm((old) => ({ ...old, [field]: e.target.value }));

  function startEdit(item) {
    setEditing(item);
    setForm({ name: item.name, rfid_tag: item.rfid_tag, weight_g: String(item.weight_g), location: item.location });
    setError("");
    setNotice("");
  }

  function stopEdit() {
    setEditing(null);
    setForm(EMPTY_FORM);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    const body = { ...form, weight_g: Number(form.weight_g) };
    try {
      const saved = editing
        ? await api(`/api/admin/equipment/${editing.id}`, { method: "PATCH", body })
        : await api("/api/admin/equipment", { method: "POST", body });
      setItems(await api("/api/admin/equipment"));
      setNotice(`${saved.name} ${editing ? "güncellendi" : "eklendi"}.`);
      stopEdit();
      onSaved();
    } catch (err) {
      fail(err);
    } finally {
      setBusy(false);
    }
  }

  const light = form.weight_g !== "" && Number(form.weight_g) <= TOLERANCE_G;

  return (
    <section>
      <h2>{editing ? `Ekipmanı düzenle: ${editing.name}` : "Ekipman ekle"}</h2>
      <form className="user-form" onSubmit={handleSubmit}>
        <label>
          Ad
          <input value={form.name} onChange={change("name")} maxLength={100} required />
        </label>
        <label>
          RFID etiketi
          <input
            value={form.rfid_tag}
            onChange={change("rfid_tag")}
            maxLength={64}
            autoComplete="off"
            spellCheck={false}
            placeholder="ör. E2001122"
            required
          />
        </label>
        <label>
          Ağırlık (g)
          <input
            type="number"
            value={form.weight_g}
            onChange={change("weight_g")}
            min="0.1"
            max="5000"
            step="any"
            required
          />
        </label>
        <label>
          Konum (dolap / raf)
          <input value={form.location} onChange={change("location")} maxLength={100} placeholder="ör. Dolap 1 - Raf 2" required />
        </label>
        <button type="submit" disabled={busy}>{editing ? "Kaydet" : "Ekle"}</button>
        {editing && (
          <button type="button" className="secondary" onClick={stopEdit} disabled={busy}>Vazgeç</button>
        )}
      </form>
      {light && (
        <p className="muted small">
          {TOLERANCE_G} g ve daha hafif ekipman etiket okutulmadan alınırsa ağırlıktan fark edilmez.
        </p>
      )}
      <p className="muted small">
        RFID etiketi, ESP32'nin gönderdiği numarayla aynı biçimde yazılmalı (ayraçlı ya da ayraçsız).
      </p>
      {error && <p className="error" role="alert">{error}</p>}
      {notice && <p className="notice" role="status">{notice}</p>}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Ad</th>
              <th>RFID etiketi</th>
              <th className="num">Ağırlık (g)</th>
              <th>Konum</th>
              <th>İşlem</th>
            </tr>
          </thead>
          <tbody>
            {items?.map((item) => (
              <tr key={item.id} className={editing?.id === item.id ? "editing" : ""}>
                <td>{item.name}</td>
                <td><code>{item.rfid_tag}</code></td>
                <td className="num">{item.weight_g.toLocaleString("tr-TR")}</td>
                <td>{item.location}</td>
                <td>
                  <button className="secondary" disabled={busy} onClick={() => startEdit(item)}>Düzenle</button>
                </td>
              </tr>
            ))}
            {items?.length === 0 && (
              <tr>
                <td colSpan="5" className="muted">Henüz ekipman eklenmedi</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
