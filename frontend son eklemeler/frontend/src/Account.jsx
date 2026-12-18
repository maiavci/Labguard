import { useEffect, useState } from "react";
import { api } from "./api.js";
import { ROLE_LABELS, toUsername } from "./accounts.js";
import { formatTime } from "./format.js";

// Backend'deki kural (routes/violations.py): her 3. ihlalde hesap 10 gün dondurulur.
const VIOLATIONS_PER_FREEZE = 3;
const FREEZE_DAYS = 10;
const DAY_MS = 24 * 60 * 60 * 1000;

export default function Account({ user, onExpired, onChangePassword }) {
  const [account, setAccount] = useState(null);
  const [error, setError] = useState("");

  async function load() {
    setError("");
    try {
      setAccount(await api("/api/account"));
    } catch (err) {
      if (err.status === 401) onExpired();
      else setError(err.message);
    }
  }

  useEffect(() => {
    load();
  }, []);

  const frozenUntil = account?.frozen_until ? new Date(account.frozen_until) : null;
  const daysLeft = frozenUntil ? Math.ceil((frozenUntil - new Date()) / DAY_MS) : 0;
  const untilNext = account ? VIOLATIONS_PER_FREEZE - (account.violation_count % VIOLATIONS_PER_FREEZE) : 0;

  return (
    <section>
      <div className="section-head">
        <h2>Hesabım</h2>
        <button className="secondary" onClick={load}>Yenile</button>
      </div>

      <dl className="account">
        <dt>Ad soyad</dt>
        <dd>{user.full_name}</dd>
        <dt>Kullanıcı adı</dt>
        <dd>{toUsername(user.email)}</dd>
        <dt>Yetki</dt>
        <dd>{ROLE_LABELS[user.role] ?? user.role}</dd>
      </dl>

      {error && <p className="error" role="alert">{error}</p>}
      {!account && !error && <p className="muted">Yükleniyor…</p>}

      {account && (
        <div className="sensor-grid">
          <div className={`sensor-card ${account.violation_count ? "warn" : ""}`}>
            <div className="sensor-title">İhlal sayısı</div>
            <div className="sensor-value">{account.violation_count}</div>
            <div className="sensor-name">
              {account.violation_count === 0
                ? "İhlal kaydınız yok"
                : `${untilNext} ihlal daha olursa hesap ${FREEZE_DAYS} gün dondurulur`}
            </div>
          </div>
          <div className={`sensor-card ${frozenUntil ? "bad" : "ok"}`}>
            <div className="sensor-title">Hesap durumu</div>
            <div className="sensor-value">{frozenUntil ? "Donuk" : "Açık"}</div>
            <div className="sensor-name">
              {frozenUntil
                ? `${formatTime(account.frozen_until)} tarihine kadar (${daysLeft} gün). Bu sürede ödünç alamazsınız; iade edebilirsiniz.`
                : "Ödünç alabilirsiniz."}
            </div>
          </div>
        </div>
      )}

      <p className="muted small">
        Her {VIOLATIONS_PER_FREEZE}. ihlalde hesap {FREEZE_DAYS} gün dondurulur. İhlalleri yönetici kaydeder.
      </p>
      <button className="secondary" onClick={onChangePassword}>Şifre değiştir</button>
    </section>
  );
}
