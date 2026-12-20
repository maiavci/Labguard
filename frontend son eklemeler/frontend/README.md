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
- **Ödünç / iade (herkes):** kart okutulup kapak açılır, ekipman alınır ya da konur ve etiketi
  okutulur; işlem ekranda çıkar. Onay gerekmez. Kapak kapanınca ağırlık kontrol edilir ve sonuç
  listede görünür. Liste 2 saniyede bir yenilenir.
- **Ekipman (herkes):** adla arama, konum (dolap), ağırlık ve durum: Müsait / Ödünçte / Kayıp.
  Yönetici kayıp ekipmanı "Bulundu" ile yeniden müsait yapar.
  Yönetici aynı sekmede ekipman ekler ve düzenler: ad, RFID etiketi, ağırlık, konum.
- **Ödünç geçmişi:** yönetici herkesinkini, görevli yalnızca kendisininkini görür. Kalan gün,
  gecikme ve geç iade gösterilir; Elde olanlar / Gecikenler / İade edilenler / Kayıp süzgeci vardır.
  Yönetici iade edilmemiş kaydı açıklama yazarak "Elden iade" ya da "Kayıp" olarak kapatır.
- **Hesabım:** herkes kendi bilgilerini, ihlal sayısını, bir sonraki dondurmaya kaç ihlal
  kaldığını ve hesabı donuksa ne zamana kadar donuk olduğunu görür.
- **Bildirimler:** herkesin kendi bildirimleri (ödünç alındı, iade hatırlatması, teşekkür).
  Sekmede okunmamış sayısı görünür; tek tek ya da hepsi birden okundu sayılır.
- **İhlal ve dondurma (yalnızca yönetici):** kişi, sebep ve isteğe bağlı ilgili ödünçle ihlal girilir;
  liste kişiye göre süzülür. Her 3. ihlalde hesap 10 gün dondurulur (backend kuralı).
  Aynı sekmede dondurulan hesaplar listelenir; yönetici sebep yazarak dondurmayı erken açar
  (kendi dondurmasını açamaz).
- **Uyarılar (yalnızca yönetici):** ağırlığı tutmayan işlemler; kişi, ekipman, beklenen ve ölçülen
  fark. "Stoku güncelle" ya da "Güncelleme" ile kapatılır. Kayıt dışı değişiklikte yalnızca
  "Güncelleme" vardır.
- **Şifre değiştir:** giriş yapan kişi mevcut şifresini yazarak kendi şifresini değiştirir.
- **Kullanıcılar (yalnızca yönetici):** yetki seçerek kayıt ekleme, hesap kapatma ve yeniden açma,
  şifresini unutana yeni şifre verme (Şifre sıfırla; kişinin açık oturumları kapanır), ad ve
  kart numarasını düzenleme (kart boş bırakılırsa kaldırılır).
  Yetki değiştirme ve silme (geçmişi olan kişi silinmez, hesabı kapatılır).
- **Giriş/çıkış kayıtları (yalnızca yönetici):** kim ne zaman girdi ve çıkış yaptı.

## Arayüzün kullandığı uçlar

Hepsi kökteki `backend/` klasöründe var (17 Aralık 2026 güncellemesi). Ayrıntılar:
[backend/README.md](../backend/README.md) ve [GUNCELLEMELER.md](../GUNCELLEMELER.md).

- Giriş/çıkış kayıtları: `GET /api/admin/logins?limit=100`
- Kullanıcı silme ve yetki: `DELETE /api/admin/users/{id}`, `PATCH /api/admin/users/{id}` `{"role": ...}`
- Ad ve kart düzenleme: `PATCH /api/admin/users/{id}` `{"full_name": ..., "card_uid": ...}`
- Şifre sıfırlama: `POST /api/admin/users/{id}/password`
- Elden iade ve kayıp: `POST /api/admin/loans/{id}/close` `{"reason": ..., "lost": false|true}`
- Bulundu: `POST /api/admin/equipment/{id}/found`
- Uyarılar: `GET /api/admin/alerts` (`user_name`, `equipment_name` ile), `POST /api/admin/alerts/{id}/resolve`
- Ödünç geçmişi: `GET /api/loans` (`user_id` ve `lost` ile)
- Bildirimler, ihlaller, dondurmalar, hesabım: `/api/notifications`, `/api/admin/violations`,
  `/api/admin/freezes`, `/api/account`

## Kurulum

Node.js 22.12 veya üstü gerekir (https://nodejs.org). `frontend` klasöründe:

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
    src/Account.jsx     hesabım (ihlal sayısı, dondurma)
    src/Alerts.jsx      ağırlık uyarıları (yönetici)
    src/App.jsx         oturum kontrolü
    src/Login.jsx       giriş ekranı
    src/Dashboard.jsx   sensör paneli
    src/Equipment.jsx   ekipman listesi
    src/EquipmentAdmin.jsx  ekipman ekleme ve düzenleme (yönetici)
    src/Freezes.jsx     dondurulan hesaplar (yönetici)
    src/Operations.jsx  ödünç/iade onayı
    src/PasswordInput.jsx  göster/gizle düğmeli şifre alanı
    src/Notifications.jsx bildirimler
    src/PasswordForm.jsx  şifre değiştirme
    src/Violations.jsx  ihlaller (yönetici)
    src/Users.jsx       kullanıcı yönetimi
    src/Loans.jsx       ödünç geçmişi
    src/LoginHistory.jsx  giriş/çıkış kayıtları
    src/format.js       tarih biçimi
    src/accounts.js     kullanıcı adı ve rol yardımcıları
    src/styles.css      görünüm
