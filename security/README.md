# LabGuard - RFID ve Guvenlik Modulu

Gelistirici: Ali Dag

## Amac

RFID kullanici kartlari ve ekipman etiketleri ile
laboratuvar ekipmanlarinin guvenli odunc alma,
iade ve stok takibi islemlerini gerceklestirmek.

## Donanim Baglantilari

| ESP32 | RFID 1 | RFID 2 |
| --- | --- | --- |
| GPIO 18 | SCK | SCK |
| GPIO 23 | MOSI | MOSI |
| GPIO 19 | MISO | MISO |
| GPIO 26 | RST | RST |
| GPIO 27 | SDA | - |
| GPIO 25 | - | SDA |
| GND | GND | GND |
| 3V3 | 3.3V | 3.3V |

## Yazilim

- Kullanici kimlik dogrulama
- RFID kart onayi
- Tek kullanimlik islem oturumlari
- Ekipman yetkilendirme
- Agirlik dogrulama
- Odunc alma ve iade
- Guvenlik ihlali ve hesap dondurma prototipleri
- Cift RFID okuyucu destegi
- ESP32 Wi-Fi ve backend entegrasyonu

## Islem Akisi

1. Kullanici karti RFID 1 okuyucusuna okutulur.
2. Ekipman etiketi RFID 2 okuyucusuna okutulur.
3. UID degerleri 60 saniye icinde eslestirilir.
4. ESP32, POST /api/rfid istegini gonderir.
5. Backend cihaz anahtarini ve kayitlari dogrular.
6. Kullanici kendi oturumundan islemi onaylar.
7. Kapak ve agirlik degisimi kontrol edilir.
8. Dogrulama basariliysa stok guncellenir.

## Test Sonuclari

- Guvenlik prototipi: 89 birim testi basarili.
- Backend: 44 birim testi basarili.
- Iki RFID okuyucusu fiziksel olarak test edildi.
- Wi-Fi ve HTTP baglantisi basarili.
- Taninmayan kullanici ve ekipman reddedildi.
- Cihaz anahtari olmayan istek reddedildi.
- Yetkisiz yonetici erisimi reddedildi.
- Islem zaman asimi dogrulandi.
- Agirlik uyusmazliginda stok korunarak uyari olusturuldu.
- Fiziksel RFID okutmasi ve simule sensor verileriyle
  odunc alma ve iade islemleri tamamlandi.

## Calistirma

Arduino sketch:

rfid/rfid_backend_test/rfid_backend_test.ino

Kart: DOIT ESP32 DEVKIT V1
Kutuphane: MFRC522
Serial Monitor: 115200 baud, Newline

Wi-Fi adi, parola, backend adresi ve cihaz anahtari
calisma aninda Serial Monitor uzerinden girilir.

## Entegrasyon Notlari

security/auth altindaki Python modulleri bagimsiz
guvenlik prototipleridir. Nihai sistemin kalici
kayit ve yetkilendirme islemleri backend'e aittir.

Gercek agirlik ve kapak sensorlerinin birlesik
firmware entegrasyonu donanim ekibiyle tamamlanacaktir.

HTTP baglantisi yalnizca guvenilir yerel test aginda
kullanilmalidir. Uretim kullanimi icin sifreli
haberlesme ve kopyalanabilir RFID UID'lerine karsi
daha guclu kimlik dogrulama gereklidir.

Parolalar ve cihaz anahtarlari GitHub'a yuklenmemelidir.
