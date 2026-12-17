# LabGuard Arayüzü (React + Vite)

LabGuard'ın web arayüzü. Backend'e dokunmaz, yalnızca onun API'sini kullanır.

## Ekranlar

- **Giriş seçimi:** açılışta Yönetici girişi ya da Görevli girişi seçilir. Hesabın rolü seçilen
  girişle uyuşmazsa giriş kabul edilmez.
- **Giriş:** kullanıcı adı ve şifre. Backend girişi e-posta ile yaptığı için kullanıcı adının
  sonuna `@labguard.local` eklenir (`src/accounts.js`); tam e-posta da yazılabilir. Kullanıcı adıyla
  girecek hesaplar backend'de `ad@labguard.local` e-postasıyla açılmalıdır.
- **Panel:**
  - giriş yapanın adı ve rolü (Yönetici / Görevli), çıkış
  - sensörler: ağırlık (load cell), mesafe (VL53L0X), kapak, darbe (MPU6050)
  - sensörden gelen son 20 veri
  - yalnızca yöneticiye: olaylar (kapak, darbe, ağırlık alarmı)

  Sayfa yenilenmeden canlı güncellenir (`/api/live`).
- **Şifre değiştir:** giriş yapan kişi mevcut şifresini yazarak kendi şifresini değiştirir.
- **Kullanıcılar (yalnızca yönetici):** yetki seçerek kayıt ekleme, hesap kapatma ve yeniden açma.
  Silme ve yetki değiştirme düğmeleri hazır, backend uçları bekleniyor (aşağıda).
- **Giriş/çıkış kayıtları (yalnızca yönetici):** ekran hazır, backend ucu bekleniyor (aşağıda).

## Backend'den beklenen uç: giriş/çıkış kayıtları

`GET /api/admin/logins?limit=100` — yalnızca yönetici, kendi laboratuvarı, yeniden eskiye:

```json
[
  {
    "id": 1,
    "type": "login",
    "user_name": "Ad Soyad",
    "email": "ad@labguard.local",
    "created_at": "2026-12-17T09:30:00Z"
  }
]
```

`type`: `login` ya da `logout`. Uç yokken (404) ekran bunu belirten bir yazı gösterir; eklenince
arayüzde değişiklik gerekmez. Kararlaştırılacak: süresi dolan ya da hesap kapatma / şifre
değişikliğiyle silinen oturumlar çıkış sayılacak mı?

## Backend'den beklenen uçlar: silme ve yetki değiştirme

İkisi de yalnızca yönetici, kendi laboratuvarı, kendi hesabı hariç:

- `DELETE /api/admin/users/{id}` -> `204`. Silinemeyen kayıt (ör. iade edilmemiş ekipman) için
  `409` ve açıklama; açıklama ekranda gösterilir.
- `PATCH /api/admin/users/{id}` `{"role": "admin"}` ya da `{"role": "user"}` -> güncel kullanıcı.

Bugünkü backend bunlara 405 ve 422 döner; arayüz işlemin yapılmadığını yazar. Kararlaştırılacak:
silinen kişinin ödünç ve ihlal geçmişi ne olacak? (Backend şu an geçmişi korumak için hesap silmiyor.)

## Kurulum

Node.js 18 veya üstü gerekir. `frontend` klasöründe:

    npm install

## Çalıştırma

Önce backend'i başlatın (bkz. [backend/README.md](../backend/README.md)), sonra `frontend` klasöründe:

    npm run dev

Arayüz: http://localhost:3131

PowerShell "running scripts is disabled" hatası verirse `npm` yerine `npm.cmd` yazın
(`npm.cmd install`, `npm.cmd run dev`).

`/api` ile başlayan istekleri Vite, `http://localhost:8000`'deki backend'e aktarır
(`vite.config.js`). Bu yüzden backend'de CORS ayarı gerekmez.

ESP32 yokken veri görmek için backend'in sahte ESP32 betiği kullanılabilir:

    .\.venv\Scripts\python -m scripts.simulate_esp32 <cihaz-anahtarı>

## Dosyalar

    src/api.js          backend istekleri ve canlı akış
    src/App.jsx         oturum kontrolü
    src/Login.jsx       giriş ekranı
    src/Dashboard.jsx   sensör paneli
    src/PasswordInput.jsx  göster/gizle düğmeli şifre alanı
    src/PasswordForm.jsx  şifre değiştirme
    src/Users.jsx       kullanıcı yönetimi
    src/LoginHistory.jsx  giriş/çıkış kayıtları
    src/format.js       tarih biçimi
    src/accounts.js     kullanıcı adı ve rol yardımcıları
    src/styles.css      görünüm
