import { useEffect, useState } from "react";
import { api, subscribeLive } from "./api.js";
import { ROLE_LABELS } from "./accounts.js";
import Account from "./Account.jsx";
import Alerts from "./Alerts.jsx";
import Equipment from "./Equipment.jsx";
import EquipmentAdmin from "./EquipmentAdmin.jsx";
import { formatTime } from "./format.js";
import Loans from "./Loans.jsx";
import LoginHistory from "./LoginHistory.jsx";
import Notifications from "./Notifications.jsx";
import Operations from "./Operations.jsx";
import PasswordForm from "./PasswordForm.jsx";
import Users from "./Users.jsx";
import Violations from "./Violations.jsx";

// Backend'de (device.py) aynı değer: bu ağırlık ve üstünde buzzer çalar.
const WEIGHT_ALARM_G = 2000;
const HISTORY_SIZE = 20;

const EVENT_LABELS = {
  door_opened: "Kapak açıldı",
  door_closed: "Kapak kapandı",
  impact: "Darbe algılandı",
  weight_alarm: "Ağırlık alarmı",
};

const formatNumber = (value) => (value == null ? "—" : value.toLocaleString("tr-TR"));

function SensorCard({ title, sensor, value, unit, tone }) {
  return (
    <div className={`sensor-card ${tone ?? ""}`}>
      <div className="sensor-title">{title}</div>
      <div className="sensor-value">
        {value}
        {unit && <span className="unit"> {unit}</span>}
      </div>
      <div className="sensor-name">{sensor}</div>
    </div>
  );
}

export default function Dashboard({ user, onLogout, onExpired }) {
  const isAdmin = user.role === "admin";
  const [tab, setTab] = useState("sensors");
  const [unread, setUnread] = useState(0);

  // Okunmamış bildirim sayısı sekmede görünsün; dakikada bir yenilenir.
  useEffect(() => {
    let stopped = false;
    async function count() {
      try {
        const list = await api("/api/notifications");
        if (!stopped) setUnread(list.filter((n) => !n.read).length);
      } catch (err) {
        if (err.status === 401) onExpired();
      }
    }
    count();
    const timer = setInterval(count, 60_000);
    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [onExpired]);
  const [equipmentVersion, setEquipmentVersion] = useState(0);
  const [readings, setReadings] = useState([]);
  const [events, setEvents] = useState([]);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState("");

  // İlk açılışta geçmiş yüklenir, sonra canlı akış yeni kayıtları ekler.
  useEffect(() => {
    const handleError = (err) => (err.status === 401 ? onExpired() : setError(err.message));
    api(`/api/readings?limit=${HISTORY_SIZE}`).then(setReadings).catch(handleError);
    if (isAdmin) api(`/api/events?limit=${HISTORY_SIZE}`).then(setEvents).catch(handleError);

    return subscribeLive({
      onStatus: setConnected,
      onUnauthorized: onExpired,
      onMessage: (type, data) => {
        if (type === "reading") setReadings((old) => [data, ...old].slice(0, HISTORY_SIZE));
        if (type === "event") setEvents((old) => [data, ...old].slice(0, HISTORY_SIZE));
      },
    });
  }, [isAdmin, onExpired]);

  const latest = readings[0];
  const alarm = latest && latest.weight_g >= WEIGHT_ALARM_G;

  const renderSensors = () => (
    <>
      <Operations onExpired={onExpired} />

      {error && <p className="error" role="alert">{error}</p>}

      <section>
        <div className="section-head">
          <h2>Sensörler</h2>
          <span className={`live ${connected ? "on" : ""}`}>
            {connected ? "Canlı" : "Bağlantı yok"}
          </span>
        </div>

        {latest ? (
          <>
            <div className="sensor-grid">
              <SensorCard
                title="Ağırlık"
                sensor="Load cell"
                value={formatNumber(latest.weight_g)}
                unit="g"
                tone={alarm ? "bad" : ""}
              />
              <SensorCard
                title="Mesafe"
                sensor="VL53L0X"
                value={formatNumber(latest.distance_mm)}
                unit={latest.distance_mm == null ? "" : "mm"}
              />
              <SensorCard
                title="Kapak"
                sensor="Kapak sensörü"
                value={latest.door_open ? "Açık" : "Kapalı"}
                tone={latest.door_open ? "warn" : "ok"}
              />
              <SensorCard
                title="Darbe"
                sensor="MPU6050"
                value={latest.impact ? "Var" : "Yok"}
                tone={latest.impact ? "bad" : "ok"}
              />
            </div>
            {alarm && (
              <p className="error">
                Ağırlık {WEIGHT_ALARM_G.toLocaleString("tr-TR")} g sınırını aştı, buzzer çalıyor.
              </p>
            )}
            <p className="muted small">Son ölçüm: {formatTime(latest.recorded_at)}</p>
          </>
        ) : (
          <p className="muted">Henüz sensör verisi gelmedi.</p>
        )}
      </section>

      <section>
        <h2>Sensörden gelen son veriler</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Zaman</th>
                <th className="num">Ağırlık (g)</th>
                <th className="num">Mesafe (mm)</th>
                <th>Kapak</th>
                <th>Darbe</th>
              </tr>
            </thead>
            <tbody>
              {readings.map((r, i) => (
                // Ölçümlerin id'si yok; aynı saniyede iki ölçüm gelebilir.
                <tr key={`${r.recorded_at}-${i}`}>
                  <td>{formatTime(r.recorded_at)}</td>
                  <td className="num">{formatNumber(r.weight_g)}</td>
                  <td className="num">{formatNumber(r.distance_mm)}</td>
                  <td>{r.door_open ? "Açık" : "Kapalı"}</td>
                  <td>{r.impact ? "Var" : "Yok"}</td>
                </tr>
              ))}
              {readings.length === 0 && (
                <tr>
                  <td colSpan="5" className="muted">Kayıt yok</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {isAdmin && (
        <section>
          <h2>Olaylar</h2>
          <ul className="event-list">
            {events.map((e) => (
              <li key={e.id} className={e.type === "door_opened" || e.type === "door_closed" ? "" : "bad"}>
                <span>{EVENT_LABELS[e.type] ?? e.type}</span>
                <span className="muted small">{formatTime(e.created_at)}</span>
              </li>
            ))}
            {events.length === 0 && <li className="muted">Kayıt yok</li>}
          </ul>
        </section>
      )}
    </>
  );

  return (
    <div className="page">
      <header className="topbar">
        <h1>LabGuard</h1>
        <div className="user-info">
          <span>{user.full_name}</span>
          <span className={`role ${isAdmin ? "admin" : ""}`}>
            {ROLE_LABELS[user.role]}
          </span>
          <button className="secondary" onClick={() => setTab("password")}>Şifre değiştir</button>
          <button className="secondary" onClick={onLogout}>Çıkış</button>
        </div>
      </header>

      <nav className="tabs">
        <button aria-pressed={tab === "sensors"} onClick={() => setTab("sensors")}>Sensörler</button>
        <button aria-pressed={tab === "equipment"} onClick={() => setTab("equipment")}>Ekipman</button>
        <button aria-pressed={tab === "loans"} onClick={() => setTab("loans")}>Ödünç geçmişi</button>
        <button aria-pressed={tab === "account"} onClick={() => setTab("account")}>Hesabım</button>
        <button aria-pressed={tab === "notifications"} onClick={() => setTab("notifications")}>
          Bildirimler{unread > 0 && <span className="count">{unread}</span>}
        </button>
        {isAdmin && (
          <>
            <button aria-pressed={tab === "alerts"} onClick={() => setTab("alerts")}>Uyarılar</button>
            <button aria-pressed={tab === "violations"} onClick={() => setTab("violations")}>İhlal ve dondurma</button>
            <button aria-pressed={tab === "users"} onClick={() => setTab("users")}>Kullanıcılar</button>
            <button aria-pressed={tab === "logins"} onClick={() => setTab("logins")}>Giriş/çıkış kayıtları</button>
          </>
        )}
      </nav>

      {tab === "sensors" && renderSensors()}
      {tab === "equipment" && (
        <>
          {isAdmin && (
            <EquipmentAdmin onExpired={onExpired} onSaved={() => setEquipmentVersion((v) => v + 1)} />
          )}
          <Equipment
            isAdmin={isAdmin}
            onExpired={onExpired}
            onChanged={() => setEquipmentVersion((v) => v + 1)}
            refreshKey={equipmentVersion}
          />
        </>
      )}
      {tab === "account" && (
        <Account user={user} onExpired={onExpired} onChangePassword={() => setTab("password")} />
      )}
      {tab === "notifications" && <Notifications onExpired={onExpired} onUnreadChange={setUnread} />}
      {tab === "loans" && <Loans isAdmin={isAdmin} onExpired={onExpired} />}
      {tab === "alerts" && <Alerts onExpired={onExpired} />}
      {tab === "violations" && <Violations currentUser={user} onExpired={onExpired} />}
      {tab === "users" && <Users currentUser={user} onExpired={onExpired} />}
      {tab === "logins" && <LoginHistory onExpired={onExpired} />}
      {tab === "password" && (
        <PasswordForm onBack={() => setTab("sensors")} onExpired={onExpired} />
      )}
    </div>
  );
}
