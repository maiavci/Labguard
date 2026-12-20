# LabGuard

IoT tabanlı akıllı laboratuvar ekipman takip ve güvenlik sistemi.

| Klasör | İçerik |
|---|---|
| [`backend/`](backend/README.md) | Sunucu ve veritabanı (FastAPI + SQLite) |
| [`frontend son eklemeler/frontend/`](<frontend son eklemeler/frontend/README.md>) | Web arayüzü (React + Vite) |
| `firmware/labguard_esp32/` | ESP32 yazılımı |
| `security/` | RFID denemeleri ve güvenlik prototipleri |

Güncel olanlar yukarıdaki klasörlerdir; diğer `backend` ve `frontend` kopyaları eskidir.

Çalıştırma: backend'i [kendi açıklamasındaki](backend/README.md) gibi başlatın (8000),
arayüz klasöründe `npm install` ve `npm run dev` yazın, tarayıcıda http://localhost:3131 adresini açın.
