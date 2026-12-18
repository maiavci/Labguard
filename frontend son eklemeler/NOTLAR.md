# LabGuard – Çalışma notları

## 18 Aralık 2026 – Bugün yapılanlar

### Arayüze eklenen ekranlar ve düğmeler

- **Ağırlık uyarıları (yönetici)**
  - Kapak kapandığında ağırlık tutmazsa açılan uyarılar listelenir.
  - Her uyarıda zaman, işlem türü, kişi, ekipman, beklenen ve ölçülen ağırlık farkı görünür.
  - "Stoku güncelle": işlem gerçekten olduysa stok işlenir.
  - "Güncelleme": stok olduğu gibi kalır.
  - Kayıt dışı değişiklikte (kimse işlem başlatmadan ağırlık değişirse) yalnızca "Güncelleme" vardır.
  - Kapatılan uyarılar altta ayrı listede durur.

- **Ödünç geçmişi (herkes)**
  - Kim ne almış, ne zaman alınmış, son iade günü, ne zaman iade edilmiş.
  - Durum: "12 gün kaldı", "Bugün iade edilmeli", "3 gün gecikti", "İade edildi", "Geç iade edildi", "Kayıp".
  - Gecikenler kırmızı satırla gösterilir; üstte "elde / gecikmiş / iade edilmiş / kayıp" sayıları var.
  - Süzgeç: Tümü, Elde olanlar, Gecikenler, İade edilenler, Kayıp.
  - Yönetici herkesi, görevli yalnızca kendini görür.

- **Elden iade ve Kayıp (yönetici)**
  - Ödünç geçmişinde iade edilmemiş kaydın yanında iki düğme.
  - Açıklama yazılarak kapatılır ("Elden teslim etti", "Kaybetti" hazır gelir, değiştirilebilir).

- **Bulundu (yönetici)**
  - Ekipman listesinde kayıp ekipmanın yanında. Basınca ekipman yeniden "Müsait" olur.

- **Bildirimler (herkes)**
  - Ödünç alındı, iade hatırlatması, teşekkür bildirimleri.
  - Sekmede okunmamış sayısı görünür (dakikada bir yenilenir).
  - Tek tek "Okundu" ya da "Tümünü okundu say".

- **İhlal ve dondurma (yönetici)**
  - Yeni ihlal: kişi, sebep (hazır öneriler var) ve isteğe bağlı ilgili ödünç.
  - İhlal listesi kişiye göre süzülebilir.
  - Her 3. ihlalde hesap 10 gün dondurulur; ekranda bu yazılır.
  - Dondurulan hesaplar: kim, ne zamana kadar, kaç gün kaldı, sırada bekleyen dondurma.
  - Yönetici sebep yazarak dondurmayı erken açar (kendi dondurmasını açamaz).

- **Hesabım (herkes)**
  - Ad, kullanıcı adı, yetki.
  - İhlal sayısı ve bir sonraki dondurmaya kaç ihlal kaldığı.
  - Hesap açık mı, donuksa ne zamana kadar.

- **Kullanıcılar ekranına eklenenler (yönetici)**
  - "Şifre sıfırla": şifresini unutan kişiye yeni şifre verilir, kişinin açık oturumları kapanır.
  - "Düzenle": kişinin adı ve kart numarası satırda düzeltilir; kart boş bırakılırsa kaldırılır.

### Backend tarafı

- Arkadaşımızın yeni backend'i (eksik uçlar eklenmiş sürüm) bilgisayara alındı.
  Artık arayüzün kullandığı bütün uçlar backend'de var.
- Ödünç listesine iki bilgi eklendi:
  - `lost`: ödünç kayıp olarak kapatıldıysa "Kayıp" görünsün diye.
  - `user_id`: ihlal girerken ödünçler kişiye adla değil numarayla eşlensin diye.
- Bu ikisi için test yazıldı. Backend'in 44 testinin hepsi geçiyor.

### Denemeler

- Her yeni ekran ayrı bir deneme veritabanında, gerçek backend'le denendi.
- Sonunda arayüzün tamamı yeni backend'le baştan sona denendi; yönetici ve görevli
  olarak bütün sekmeler hatasız açıldı.

### Dosyalar

- Masaüstündeki klasörün adı **labguard 3.0** oldu. Bugünkü her şey içinde; şifre yok.
- Belgeler güncellendi: `frontend/README.md`, `backend/gereklilikler.txt`, `backend/README.md`.

## Yapılacaklar ve dikkat

- GitHub'a yüklerken **labguard 3.0 klasörünün içindekileri** deponun köküne yükle;
  klasörün kendisini yükleme. Depodaki eski `labguard 2.0` klasörü kaldırılmalı.
- Ödünç listesine eklenen `user_id` ve `lost` arkadaşımıza iletilmeli (bizde yerelde duruyor).
- `frontend/vite.config.js` dosyasına arkadaşımızın önerdiği `xfwd: true` satırı henüz eklenmedi.
  Eklenmezse 5 yanlış şifre denemesi o hesabı 15 dakika herkese kilitleyebilir.
- Arayüzde artık hiç görünmeyecek "backend henüz desteklemiyor" mesajları kodda duruyor;
  istenirse temizlenebilir.
- Ağırlık toleransı yeni backend'de "ekipman ağırlığının %10'u, en fazla 20 g". Ekipman
  formundaki "50 g ve daha hafif ekipman doğrulanamaz" notu eski kurala göre yazılmış.
- Hiçbir şey commit edilmedi. Commit için git'te e-posta ayarı gerekiyor.

## Nasıl çalıştırılır

1. `backend` klasöründe: `.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000`
2. `frontend` klasöründe: `npm.cmd run dev`
3. Tarayıcıda: http://localhost:3131
4. Cihaz olmadan denemek için: `backend/scripts/simulate_esp32.py`
