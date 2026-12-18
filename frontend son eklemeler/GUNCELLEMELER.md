# LabGuard güncellemeleri

## 17 Aralık 2026

### Yeni

- **Giriş/çıkış kayıtları.** `GET /api/admin/logins?limit=100` (yönetici).
  Başarılı girişler ve "Çıkış" ile kapatılan oturumlar yazılır; süresi dolan oturum çıkış sayılmaz.
- **Kullanıcı silme.** `DELETE /api/admin/users/{id}` (yönetici). Kişi kendini silemez.
  Ödünç, ihlal gibi geçmişi olan hesap silinmez (`409`), onun yerine hesap kapatılır.
- **Yetki değiştirme.** `PATCH /api/admin/users/{id}` `{"role": "admin"}` ya da `{"role": "user"}`
  (yönetici). Kişi kendi yetkisini değiştiremez.
- **Elle iade.** `POST /api/admin/loans/{id}/close` `{"reason": "Elden teslim etti", "lost": false}`
  (yönetici). Cihaz olmadan ödüncü kapatır.
- **Kayıp ekipman.** Aynı uç `"lost": true` ile ekipmanı kayıp işaretler; kayıp ekipman ödünç
  verilemez. Bulununca `POST /api/admin/equipment/{id}/found` (yönetici).
- **Uyarılarda kişi ve ekipman adı.** `GET /api/admin/alerts` ve canlı akıştaki `alert` artık
  `user_name` ve `equipment_name` döner. Kayıt dışı değişiklikte ikisi de `null`.

### Düzeltilen

- **Hafif ekipman alınmadan "alındı" sayılıyordu.** Ağırlık toleransı sabit ±50 g'dı. Artık
  ekipman ağırlığının %10'u, en fazla 20 g (`security` dalındaki formül). Kayıt dışı
  değişiklik uyarısının eşiği de 50 g'dan 20 g'a indi.
- **Giriş kilidi herkesi etkiliyordu.** Vite proxy'si istemci IP'sini iletmediği için bir kişinin
  5 hatalı denemesi o hesabı herkese kapatıyordu. `vite.config.js`'e `xfwd: true` eklendi.

### Frontend için notlar

- Giriş/çıkış kayıtları, silme ve yetki değiştirme ekranları için frontend'de değişiklik gerekmez.
- `GET /api/equipment` yanıtına `lost` alanı eklendi (kayıpsa `available` da `false`).
- Eklenecek düğmeler: ödünç listesinde "Elden iade" ve "Kayıp", kayıp ekipmanda "Bulundu".
- Uyarı ekranında `user_name` ve `equipment_name` doğrudan gösterilebilir.
- Canlıya alırken Vite yerine başka bir proxy kullanılırsa o da `X-Forwarded-For` göndermeli.

### Cihaz gelince bakılacak

- 20 g ve %10 değerleri gerçek load cell ile denenmeli. Sensör gürültüsü büyükse yanlış uyarı
  çıkar; ayar `backend/app/loans.py` içinde `MAX_TOLERANCE_G` ve `TOLERANCE_RATIO`.
- 20 g'dan hafif bir şey kayıt dışı alınırsa uyarı oluşmaz.

### Sonraya kalanlar

- Ekipman silme
- Ekipmanı "bakımda" işaretleme
- Ekipman bazlı yetki (kim neyi alabilir)
- İhlal silme
- Repodaki ikinci backend kopyasının (`labguard 2.0/backend`) kaldırılması. Bu güncellemeler
  yalnızca kökteki `backend/` klasöründe.
