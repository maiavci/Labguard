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
- Tek kullanimlik islem oturumlari (prototip)
- Ekipman yetkilendirme
- Agirlik dogrulama
- Odunc alma ve iade
- Guvenlik ihlali ve hesap dondurma prototipleri
- Cift RFID okuyucu destegi
- ESP32 Wi-Fi ve backend entegrasyonu

## Islem Akisi

1. Dolap kapaliyken kullanici karti RFID 1 okuyucusuna okutulur.
2. ESP32 yalnizca kart numarasini gonderir (POST /api/rfid, card_uid).
3. Kullanici dolabi acar, ekipmani alir ya da yerine koyar.
4. Ekipman etiketi RFID 2 okuyucusuna okutulur.
5. ESP32 yalnizca etiket numarasini gonderir (POST /api/rfid, rfid_tag).
6. Kapak kapatilir.
7. Backend agirlik degisimini ekipmanin agirligiyla karsilastirir.
8. Dogrulama basariliysa stok guncellenir, basarisizsa uyari acilir.

Uygulamadan onay adimi yoktur.

## Test Sonuclari

Asagidaki sonuclar kart ve etiketin birlikte gonderildigi, uygulamadan
onayli onceki akisa aittir. Yeni akis gercek cihazda henuz denenmedi.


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

Bu kod yalnizca RFID okuyuculari dener. Sunucu karti kabul etmek icin
guncel agirlik ve kapak bilgisi ister; denerken backend klasorunde ayni
cihaz anahtariyla sahte sensor calistirin:

    python -m scripts.simulate_esp32 <cihaz-anahtari>

Butun sensorleri iceren kod: ../firmware/labguard_esp32/

Kart: DOIT ESP32 DEVKIT V1
Kutuphane: MFRC522
Serial Monitor: 115200 baud, Newline

Wi-Fi adi, parola, backend adresi ve cihaz anahtari
calisma aninda Serial Monitor uzerinden girilir.

## Entegrasyon Notlari

security/auth altindaki Python modulleri bagimsiz
guvenlik prototipleridir. Nihai sistemin kalici
kayit ve yetkilendirme islemleri backend'e aittir. Bu prototipler
uygulamadan onayli onceki akisi anlatir ve calisan sistem tarafindan
kullanilmaz.

Agirlik ve kapak sensorlerini iceren birlesik firmware yazildi;
donanim uzerinde henuz derlenip denenmedi.

HTTP baglantisi yalnizca guvenilir yerel test aginda
kullanilmalidir. Uretim kullanimi icin sifreli
haberlesme ve kopyalanabilir RFID UID'lerine karsi
daha guclu kimlik dogrulama gereklidir.

Parolalar ve cihaz anahtarlari GitHub'a yuklenmemelidir.
