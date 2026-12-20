# LabGuard Backend (FastAPI + SQLite)

LabGuard projesinin sunucu ve veritabanı bölümü.

Şu an kapsam: veritabanı modelleri, ESP32 ölçüm ucu, giriş, yönetici işlemleri, okuma uçları, canlı akış, ödünç/iade, ağırlık doğrulaması uygulama içi bildirimler, ihlal ve hesap dondurma.

## Dosya düzeni

    app/                uygulama kodu
      main.py             uygulamanın girişi
      routes/             API uçları (device.py: ESP32)
      models.py           veritabanı tabloları
      schemas.py          istek ve yanıt biçimleri
      loans.py            ödünç/iade ve ağırlık doğrulaması
      security.py         parola, oturum, yetki
    scripts/            laboratuvar ve yönetici ekleme, sahte ESP32
    tests/              otomatik testler
    gereklilikler.txt   ekipten beklenen bilgiler

## Kurulum

Python 3.10 veya üstü gerekir (https://www.python.org/downloads/ — kurarken
"Add python.exe to PATH" seçeneğini işaretleyin). `backend` klasöründe, PowerShell ile:

    python -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt

macOS/Linux'ta `.\.venv\Scripts\python` yerine `.venv/bin/python` yazın.

## Çalıştırma

    .\.venv\Scripts\python -m scripts.create_lab "Elektronik Laboratuvarı"
    .\.venv\Scripts\python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 --timeout-graceful-shutdown 3

- İlk komut ESP32 anahtarını **bir kez** yazdırır; not alın. Yazdırdığı `id` ile yönetici ekleyin:

      .\.venv\Scripts\python -m scripts.create_admin 1 admin@ornek.com "Ad Soyad"

- Deneme ekranı: http://localhost:8000/docs
- `--host 0.0.0.0`, ESP32'nin aynı ağdan erişebilmesi içindir. ESP32'ye `localhost`
  yerine bilgisayarın IP adresini yazın. Trafik şifresizdir, yalnızca güvendiğiniz ağda kullanın.
- Veritabanı, komutu çalıştırdığınız klasördeki `labguard.db` dosyasıdır
  (`DATABASE_URL` ortam değişkeniyle değiştirilebilir).

## Test

    .\.venv\Scripts\python -m pytest

## POST /api/sensor

    X-Device-Key: <anahtar>
    Content-Type: application/json

    {"weight_g": 950, "distance_mm": 120, "door_open": false, "impact": false}

`distance_mm` ve `impact` isteğe bağlıdır. Yanıt `201 {"buzzer": false}`;
ağırlık 2000 g ve üzerindeyse `true`.

| Durum | Kod |
|---|---|
| Anahtar yok ya da yanlış | 401 |
| Eksik ya da hatalı türde veri | 422 |

Kapak açıldı/kapandı, ağırlık alarmı (eşik ilk aşıldığında) ve darbe `events` tablosuna yazılır.

## Giriş ve yönetici uçları

| Metot | Yol | Kim |
|---|---|---|
| POST | /api/auth/login | herkes, `{email, password}` -> `{token, user}` |
| GET | /api/auth/me | oturum |
| POST | /api/auth/logout | oturum |
| GET, POST | /api/admin/users | yönetici |
| PATCH | /api/admin/users/{id} | yönetici (`full_name`, `card_uid`, `role`; kendi yetkisi hariç) |
| DELETE | /api/admin/users/{id} | yönetici (kendisi hariç; geçmişi olan hesap silinmez, `409`) |
| GET | /api/admin/logins?limit=100 | yönetici (giriş/çıkış kayıtları, yeniden eskiye) |
| GET, POST | /api/admin/equipment | yönetici |
| PATCH | /api/admin/equipment/{id} | yönetici |

Oturum isteklerinde `Authorization: Bearer <token>` gönderilir; oturum 12 saat sürer.
`/docs` ekranında sağ üstteki **Authorize** düğmesine token'ı yapıştırın.
Aynı adresten bir hesaba 15 dakikada 5 hatalı deneme yapılırsa `429` döner.

| Metot | Yol | Kim |
|---|---|---|
| POST | /api/auth/password `{current_password, new_password}` | oturum |
| POST | /api/admin/users/{id}/password `{password}` | yönetici (unutulan parola) |
| POST | /api/admin/users/{id}/deactivate, /activate | yönetici (hesap kapatma / açma) |

Giriş/çıkış kayıtlarına başarılı girişler ve `/api/auth/logout` yazılır; süresi dolan ya da
hesap kapatma / parola değişikliğiyle düşen oturumlar çıkış sayılmaz.

Ödünç, işlem, ihlal gibi kaydı olmayan hesap silinebilir. Kapatılan hesap silinmez, geçmişi korunur; giriş yapamaz ve kartı kabul edilmez.
İade etmediği ekipman olan ya da yöneticinin kendi hesabı kapatılamaz.

## İzleme uçları (frontend için)

Hepsi oturum ister ve yalnızca kullanıcının laboratuvarını döner. Zamanlar UTC'dir (`...Z`).

| Yol | Kim | Döner |
|---|---|---|
| GET /api/status | oturum | son ölçüm, yoksa `null` |
| GET /api/readings?limit=100 | oturum | ölçüm geçmişi (yeniden eskiye) |
| GET /api/events?limit=100 | yönetici | kapak, darbe, alarm kayıtları |
| GET /api/equipment?q= | oturum | ekipman arama: konum, `available` |
| GET /api/loans?limit=100 | oturum | ödünç geçmişi; kullanıcı yalnızca kendisininkini görür. Her kayıtta `user_id` ve `lost` (kayıp olarak kapatıldıysa `true`) |
| GET /api/live | oturum | canlı akış (SSE): `reading`, yöneticiye `event` ve `alert` |

`EventSource` `Authorization` başlığı gönderemediği için canlı akış `fetch` ile okunur:

```js
const res = await fetch("http://localhost:8000/api/live", {
  headers: { Authorization: `Bearer ${token}` },
});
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
    if (match) console.log(match[1], JSON.parse(match[2]));
  }
}
```

Frontend `http://localhost:5173` dışında bir adresten çalışacaksa `CORS_ORIGINS` ayarlanmalı.

## Ödünç alma ve iade

1. ESP32 iki okuyucudaki numaraları gönderir: `POST /api/rfid` (`X-Device-Key`)
   `{"card_uid": "04A1B2C3", "rfid_tag": "E2001122"}` -> `{"id": 7, "kind": "borrow"}`.
   Numaralar, yöneticinin kaydettiğiyle aynı biçimde (ayraçsız ya da ayraçlı) yazılmalıdır.
2. Kullanıcı onaylar: `POST /api/operations/7/confirm` (kapak kapalı olmalı).
3. Kapak açılıp kapanınca ağırlık farkı ekipman ağırlığıyla karşılaştırılır (tolerans: ağırlığın %10'u, en fazla 20 g).
   Tutarsa stok güncellenir; tutmazsa stok değişmez ve uyarı açılır.

| Metot | Yol | Kim |
|---|---|---|
| GET | /api/operations | oturum (kendi son 20 işlemi) |
| POST | /api/operations/{id}/confirm, /cancel | işlemin sahibi |
| GET | /api/admin/alerts | yönetici |
| POST | /api/admin/alerts/{id}/resolve `{"apply_stock": true}` | yönetici |

**Donanım için:** ESP32 `POST /api/sensor` isteğini kapak her değiştiğinde ve en geç 30 saniyede
bir göndermeli (60 saniyeden eski ölçümle onay verilmez). Kapak kapandıktan sonra ağırlığın
oturmasını (1-2 sn) bekleyip `door_open: false` göndermeli.

Sınırlar: her seferinde tek ekipman; onaylanmayan ya da kapak açılmayan işlem 5 dakikada düşer.
**Kayıt dışı değişiklik:** onaylı işlem yokken kapak açılıp kapanır ve ağırlık 20 g'dan fazla
değişirse `operation_id` değeri `null` olan bir uyarı açılır (yöneticinin dolaba ekipman
yerleştirmesi de buna dahildir). Bu uyarı yalnızca `apply_stock: false` ile kapatılır.

### Elle iade ve kayıp ekipman

| Metot | Yol | Kim |
|---|---|---|
| POST | /api/admin/loans/{id}/close `{"reason": "...", "lost": false}` | yönetici (elden iade: `false`, kayıp: `true`) |
| POST | /api/admin/equipment/{id}/found | yönetici (kayıp ekipman bulundu) |

Kayıp ekipman `GET /api/equipment` yanıtında `available: false, lost: true` görünür ve ödünç verilemez.

## Bildirimler

| Metot | Yol | Kim |
|---|---|---|
| GET | /api/notifications | oturum (kendi son 50 bildirimi) |
| POST | /api/notifications/{id}/read | bildirimin sahibi |

Ödünç alınca süre bildirimi, 15. (son) günde hatırlatma, zamanında iadede teşekkür oluşur.
Hatırlatma, kullanıcı bildirimlerini istediğinde üretilir; e-posta gönderilmez.

## İhlal ve dondurma

| Metot | Yol | Kim |
|---|---|---|
| GET | /api/account | oturum (kendi ihlal sayısı, `frozen_until`) |
| GET, POST | /api/admin/violations `{user_id, reason, loan_id?}` | yönetici |
| GET | /api/admin/freezes | yönetici |
| POST | /api/admin/freezes/{id}/lift `{"reason": "..."}` | yönetici |

İhlaller otomatik oluşmaz, yönetici kaydeder. Her üçüncü ihlalde hesap 10 gün dondurulur.
Dondurulmuş kullanıcı giriş yapabilir ve elindekini iade edebilir, yeni ekipman alamaz.
Bir ödünç için en fazla bir ihlal kaydedilir. Kayıt silme henüz yok.

## ESP32 olmadan deneme

Sunucu açıkken ikinci bir pencerede:

    .\.venv\Scripts\python -m scripts.simulate_esp32 <cihaz-anahtarı>

Örnek ödünç alma: `okut C1 T1` -> arayüzden (ya da `/docs`) onayla -> `ac` -> `agirlik 650` -> `kapat`.
Kart (`C1`) kullanıcıya, etiket (`T1`) ekipmana yönetici tarafından kaydedilmiş olmalıdır;
örnekteki 650 g, başlangıçtaki 1000 g'dan 350 g'lık ekipmanın alınmış halidir.

## Laboratuvar ayrımı

Her tabloda `lab_id` vardır ve başka laboratuvarın kaydına bağlantı veritabanında engellenir.
Ölçümün laboratuvarı yalnızca cihaz anahtarından belirlenir. Yönetici uçları yalnızca kendi laboratuvarını
görür; yeni eklenecek her sorgu da oturumdaki kullanıcının `lab_id` değeriyle süzülmelidir.

## Varsayım

Her laboratuvarda tek dolap/ESP32 vardır. Birden fazla olacaksa bir `cabinets` tablosu gerekir.
