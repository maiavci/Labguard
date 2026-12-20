// Backend ile konuşan yardımcılar. Adresler Vite proxy'si üzerinden backend'e gider.

const TOKEN_KEY = "labguard_token";

export const getToken = () => sessionStorage.getItem(TOKEN_KEY);
export const setToken = (token) => sessionStorage.setItem(TOKEN_KEY, token);
export const clearToken = () => sessionStorage.removeItem(TOKEN_KEY);

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function errorMessage(res) {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
  } catch {
    // gövde JSON değil
  }
  if (res.status === 401) return "Oturum geçersiz";
  if (res.status === 422) return "Girilen bilgiler hatalı biçimde";
  if (res.status >= 500 || res.status === 404) return "Sunucuya ulaşılamadı. Backend çalışıyor mu?";
  return `İstek başarısız (${res.status})`;
}

export async function api(path, { method = "GET", body } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let res;
  try {
    res = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Sunucuya ulaşılamadı. Backend çalışıyor mu?");
  }
  if (!res.ok) throw new ApiError(res.status, await errorMessage(res));
  if (res.status === 204) return null;
  return res.json();
}

/**
 * Canlı akışı (/api/live) dinler. EventSource Authorization başlığı gönderemediği
 * için fetch ile okunur. Bağlantı koparsa 3 saniye sonra yeniden bağlanır.
 * Dönen fonksiyon çağrılınca akış kapanır.
 */
export function subscribeLive({ onMessage, onStatus, onUnauthorized }) {
  const controller = new AbortController();
  let stopped = false;

  async function connect() {
    while (!stopped) {
      try {
        const res = await fetch("/api/live", {
          headers: { Authorization: `Bearer ${getToken()}` },
          signal: controller.signal,
        });
        if (res.status === 401) {
          onUnauthorized();
          return;
        }
        if (!res.ok || !res.body) throw new Error("akış açılamadı");
        onStatus(true);

        const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
        let buffer = "";
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += value;
          const messages = buffer.split("\n\n");
          buffer = messages.pop();
          for (const message of messages) {
            const match = message.match(/^event: (\w+)\ndata: (.*)$/);
            if (match) onMessage(match[1], JSON.parse(match[2]));
          }
        }
      } catch {
        if (stopped) return;
      }
      onStatus(false);
      await new Promise((resolve) => setTimeout(resolve, 3000));
    }
  }

  connect();
  return () => {
    stopped = true;
    controller.abort();
  };
}
