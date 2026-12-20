import { useCallback, useEffect, useState } from "react";
import { api, clearToken, getToken } from "./api.js";
import Login from "./Login.jsx";
import Dashboard from "./Dashboard.jsx";

export default function App() {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(Boolean(getToken()));

  // Sayfa yenilenince kayıtlı oturum hâlâ geçerli mi diye bakılır.
  useEffect(() => {
    if (!getToken()) return;
    api("/api/auth/me")
      .then(setUser)
      .catch(() => clearToken())
      .finally(() => setChecking(false));
  }, []);

  async function logout() {
    try {
      await api("/api/auth/logout", { method: "POST" });
    } catch {
      // oturum zaten kapanmış olabilir
    }
    clearToken();
    setUser(null);
  }

  // Panel bunu bağımlılık olarak kullandığı için her çizimde yeniden oluşturulmaz.
  const expire = useCallback(() => {
    clearToken();
    setUser(null);
  }, []);

  if (checking) return <p className="center muted">Yükleniyor…</p>;
  if (!user) return <Login onLogin={setUser} />;
  return <Dashboard user={user} onLogout={logout} onExpired={expire} />;
}
