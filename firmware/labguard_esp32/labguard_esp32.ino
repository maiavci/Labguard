// LabGuard ESP32 yazılımı
// Akış: kart okut -> kapağı aç -> ekipmanı al/koy -> etiketi okut -> kapağı kapat
//
// Kütüphaneler (Arduino IDE > Library Manager):
//   MFRC522 (GithubCommunity), HX711 (Bogdan Necula), Adafruit_VL53L0X
//
// Seri porttan (115200) terazi ayarı:
//   d        dara: kefe BOŞKEN gönderin
//   k 500    kalibrasyon: daradan sonra bilinen ağırlığı (gram) koyup gönderin

#include <cmath>
#include <Adafruit_VL53L0X.h>
#include <HTTPClient.h>
#include <HX711.h>
#include <MFRC522.h>
#include <Preferences.h>
#include <SPI.h>
#include <WiFi.h>
#include <Wire.h>

#include "config.h"  // Wi-Fi, sunucu adresi, cihaz anahtarı

// --- Pinler ---
constexpr byte SCK_PIN = 18, MISO_PIN = 19, MOSI_PIN = 23;  // iki RC522 ortak
constexpr byte RFID_RST_PIN = 16;
constexpr byte USER_SS_PIN = 5;       // kart okuyucu
constexpr byte EQUIPMENT_SS_PIN = 4;  // etiket okuyucu
constexpr byte HX_DT_PIN = 32, HX_SCK_PIN = 33;
constexpr byte REED_PIN = 27;          // diğer ucu GND; mıknatıs yanındayken (kapalı) LOW
constexpr byte BUZZER_PIN = 26;         // aktif buzzer
constexpr byte SDA_PIN = 21, SCL_PIN = 22;  // VL53L0X ve MPU6050

// --- Ayarlar ---
constexpr unsigned long HEARTBEAT_MS = 20000;  // sunucu 60 sn'den eski ölçümü kabul etmiyor
constexpr unsigned long SETTLE_MS = 1500;      // kapak kapanınca terazinin oturma süresi
constexpr unsigned long DOOR_DEBOUNCE_MS = 100;
constexpr unsigned long IMPACT_COOLDOWN_MS = 3000;
constexpr float IMPACT_LIMIT_G = 1.0;          // yerçekiminden sapma
constexpr byte MPU_ADDR = 0x68;
constexpr float WEIGHT_ALARM_G = 2000;        // sunucudaki sınırla aynı olmalı (device.py)
constexpr unsigned long WEIGHT_CHECK_MS = 500;

MFRC522 userReader(USER_SS_PIN, RFID_RST_PIN);
MFRC522 equipmentReader(EQUIPMENT_SS_PIN, RFID_RST_PIN);
HX711 scale;
Adafruit_VL53L0X tof;
Preferences prefs;

long scaleOffset = 0;
float scaleFactor = 0;  // gram başına ham değer; 0 ise kalibre edilmemiş
bool tofReady = false, mpuReady = false;
bool doorOpen = false;
bool openUnreported = false;  // sunucu kapağın açıldığını henüz görmedi
bool sendPending = true;   // gönderilemeyen ölçüm yeniden denenir
bool alarmOn = false;           // sunucunun cevabı
bool overWeight = false;        // ESP32'nin kendi ölçümü: sunucu beklenmez
unsigned long lastSend = 0, lastAttempt = 0, lastImpact = 0;

void beep(int count, int ms = 100) {
  for (int i = 0; i < count; i++) {
    digitalWrite(BUZZER_PIN, LOW);
    delay(ms);
    digitalWrite(BUZZER_PIN, HIGH);
    delay(ms);
  }
}

bool readDoorOpen() { return digitalRead(REED_PIN) == HIGH; }

// HTTP durum kodunu döndürür; bağlantı yoksa 0 ya da negatif.
int post(const char *path, const String &body, String &reply) {
  if (WiFi.status() != WL_CONNECTED) return 0;
  HTTPClient http;
  if (!http.begin(String(SERVER_URL) + path)) return 0;
  http.setTimeout(5000);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-Key", DEVICE_KEY);
  int code = http.POST(body);
  if (code > 0) reply = http.getString();
  http.end();
  Serial.printf("%s %s -> %d %s\n", path, body.c_str(), code, reply.c_str());
  return code;
}

bool sendReading(bool impact = false) {
  lastAttempt = millis();
  if (scaleFactor == 0 || !scale.wait_ready_timeout(250)) {
    Serial.println("Terazi hazır değil ya da kalibre edilmemiş (d, sonra k <gram>).");
    return false;
  }
  float total = 0, lowG = INFINITY, highG = -INFINITY;
  for (byte i = 0; i < 8; ++i) {
    if (!scale.wait_ready_timeout(500)) return false;
    float sample = (scale.read() - scaleOffset) / scaleFactor;
    lowG = min(lowG, sample);
    highG = max(highG, sample);
    total += sample;
  }
  float grams = total / 8;
  // Boş kefede küçük sıfır kaymasını tolere et. Kararsız kapanışı yeniden ölç.
  if (!std::isfinite(grams) || grams < -2 || (!doorOpen && highG - lowG > 5)) {
    Serial.println("Terazi kararsız veya dara hatalı. Ölçüm gönderilmedi.");
    return false;
  }
  if (readDoorOpen() != doorOpen) return false;
  if (grams < 0) grams = 0;
  Serial.printf("Terazi: %.1f g\n", grams);

  String distance = "null";
  if (tofReady) {
    VL53L0X_RangingMeasurementData_t m;
    tof.rangingTest(&m, false);
    if (m.RangeStatus == 0) distance = String(m.RangeMilliMeter);
  }

  auto body = [&](bool open) {
    return "{\"weight_g\":" + String(grams, 1) + ",\"distance_mm\":" + distance +
           ",\"door_open\":" + (open ? "true" : "false") +
           ",\"impact\":" + (impact ? "true" : "false") + "}";
  };
  String reply;
  // Sunucu kapanışı ancak önce açık bir ölçüm gördüyse denetler.
  if (openUnreported && !doorOpen) {
    if (post("/api/sensor", body(true), reply) != 201) return false;
    openUnreported = false;
  }
  if (post("/api/sensor", body(doorOpen), reply) != 201) return false;
  if (doorOpen) openUnreported = false;
  alarmOn = reply.indexOf("true") >= 0;  // {"buzzer":true}
  lastSend = millis();
  return true;
}

// Ağırlığı sunucudan bağımsız denetler. Tek hatalı okuma alarmı değiştirmesin diye
// sınırın öbür yanında art arda iki ölçüm istenir.
void checkWeight() {
  static unsigned long lastCheck = 0;
  static byte streak = 0;
  if (scaleFactor == 0 || millis() - lastCheck < WEIGHT_CHECK_MS || !scale.is_ready()) return;
  lastCheck = millis();
  bool over = (scale.read() - scaleOffset) / scaleFactor >= WEIGHT_ALARM_G;
  streak = over == overWeight ? 0 : streak + 1;
  if (streak < 2) return;
  streak = 0;
  overWeight = over;
  alarmOn = over;             // sunucuya ulaşılamasa da buzzer güncel kalır
  digitalWrite(BUZZER_PIN, over ? LOW : HIGH);  // gönderim saniyeler sürebilir: önce ses
  sendPending = !sendReading();  // uyarı kaydı 20 sn beklemeden oluşsun
}

String readUid(MFRC522 &reader) {
  if (!reader.PICC_IsNewCardPresent() || !reader.PICC_ReadCardSerial()) return "";
  String uid;
  for (byte i = 0; i < reader.uid.size; i++) {
    char part[4];
    snprintf(part, sizeof(part), i ? ":%02X" : "%02X", reader.uid.uidByte[i]);
    uid += part;
  }
  reader.PICC_HaltA();  // kart çekilip yeniden okutulmadan tekrar okunmaz
  reader.PCD_StopCrypto1();
  return uid;
}

void sendScan(const char *field, const String &uid) {
  String reply;
  int code = post("/api/rfid", "{\"" + String(field) + "\":\"" + uid + "\"}", reply);
  if (code == 201) beep(1, 200);
  else beep(3);  // reddedildi ya da sunucuya ulaşılamadı
}

// Burak'ın iki anteni sırayla çalıştıran testinden uyarlandı.
void pollReaders() {
  static byte active = 0;
  static unsigned long since = 0;
  static String present[2];
  static byte misses[2] = {};
  if (millis() - since < 40) return;
  MFRC522 *readers[] = {&userReader, &equipmentReader};
  const byte slot = active;
  String uid = readUid(*readers[slot]);
  readers[slot]->PCD_AntennaOff();
  active = 1 - active;
  readers[active]->PCD_AntennaOn();
  since = millis();
  if (!uid.length()) {
    // Ağ beklemesi tek başına kartın çekildiği anlamına gelmez.
    if (present[slot].length() && ++misses[slot] >= 6) present[slot] = "";
    return;
  }
  misses[slot] = 0;
  if (uid == present[slot]) return;
  present[slot] = uid;
  Serial.printf("RFID %d UID %s\n", slot + 1, uid.c_str());
  if (slot == 0 ? doorOpen : !doorOpen) {
    Serial.println(slot ? "Etiket için kapağı açın." : "Kart için kapağı kapatın.");
    return;
  }
  // Oturum için güncel kapalı ölçüm, etiket için doğrulanmış açık kapak gerekir.
  if (!slot || openUnreported) {
    sendPending = !sendReading();
    if (sendPending) {
      Serial.println("Ölçüm iletilemedi. Kartı çekip yeniden okutun.");
      return;
    }
  }
  sendScan(slot ? "rfid_tag" : "card_uid", uid);
}

void checkDoor() {
  if (readDoorOpen() == doorOpen) return;
  delay(DOOR_DEBOUNCE_MS);
  if (readDoorOpen() == doorOpen) return;
  if (doorOpen) {  // kapanıyor: ağırlık otursun
    delay(SETTLE_MS);
    if (readDoorOpen()) return;  // yeniden açıldı
  }
  doorOpen = !doorOpen;
  Serial.println(doorOpen ? "Kapak ACIK" : "Kapak KAPALI");
  if (doorOpen) openUnreported = true;
  sendPending = !sendReading();
}

float accelMagnitude() {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(MPU_ADDR, (byte)6) != 6) return 1.0;
  float sum = 0;
  for (int i = 0; i < 3; i++) {
    int16_t high = Wire.read();
    int16_t low = Wire.read();
    float g = (int16_t)((high << 8) | low) / 4096.0;  // ±8 g aralığı
    sum += g * g;
  }
  return sqrt(sum);
}

bool writeMpu(byte reg, byte value) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

void handleSerial() {
  if (!Serial.available()) return;
  String line = Serial.readStringUntil('\n');
  line.trim();
  if (line == "T" || line == "t") { digitalWrite(BUZZER_PIN, LOW); delay(1000); digitalWrite(BUZZER_PIN, HIGH); return; }
  if (line == "0") { digitalWrite(BUZZER_PIN, HIGH); return; }
  if (!scale.wait_ready_timeout(1000)) {
    Serial.println("HX711 cevap vermiyor, bağlantıyı kontrol edin.");
  } else if (line == "w") {
    if (scaleFactor == 0) Serial.println("Önce d ve k <gram> ile kalibre edin.");
    else Serial.printf("Terazi: %.1f g\n", (scale.read_average(8) - scaleOffset) / scaleFactor);
  } else if (line == "d") {
    scaleOffset = scale.read_average(20);
    prefs.putLong("offset", scaleOffset);
    Serial.println("Dara kaydedildi.");
  } else if (line.startsWith("k ") && line.substring(2).toFloat() > 0) {
    float factor = (scale.read_average(20) - scaleOffset) / line.substring(2).toFloat();
    if (factor == 0) {
      Serial.println("Ağırlık değişmedi, kalibrasyon yapılmadı.");
      return;
    }
    scaleFactor = factor;
    prefs.putFloat("factor", scaleFactor);
    Serial.println("Kalibrasyon kaydedildi.");
    sendPending = true;
  }
}

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(150);
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, HIGH);
  pinMode(REED_PIN, INPUT_PULLUP);

  // Dara her açılışta alınmaz: kefede ekipman varken sıfırlanmamalı.
  prefs.begin("labguard");
  scaleOffset = prefs.getLong("offset", 0);
  scaleFactor = prefs.getFloat("factor", 0);
  scale.begin(HX_DT_PIN, HX_SCK_PIN);

  Wire.begin(SDA_PIN, SCL_PIN);
  tofReady = tof.begin();
  mpuReady = writeMpu(0x6B, 0x00) && writeMpu(0x1C, 0x10);
  if (!tofReady) Serial.println("VL53L0X bulunamadı.");
  if (!mpuReady) Serial.println("MPU6050 bulunamadı.");

  pinMode(USER_SS_PIN, OUTPUT);
  pinMode(EQUIPMENT_SS_PIN, OUTPUT);
  digitalWrite(USER_SS_PIN, HIGH);
  digitalWrite(EQUIPMENT_SS_PIN, HIGH);
  SPI.begin(SCK_PIN, MISO_PIN, MOSI_PIN);
  userReader.PCD_Init();
  userReader.PCD_DumpVersionToSerial();
  userReader.PCD_AntennaOff();
  equipmentReader.PCD_Init();
  equipmentReader.PCD_DumpVersionToSerial();
  equipmentReader.PCD_AntennaOff();
  userReader.PCD_AntennaOn();

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Wi-Fi bağlanıyor");
  for (int i = 0; i < 40 && WiFi.status() != WL_CONNECTED; i++) {
    delay(500);
    Serial.print(".");
  }
  Serial.println(WiFi.status() == WL_CONNECTED ? " bağlandı." : " bağlanamadı, denemeye devam edilecek.");

  doorOpen = readDoorOpen();
  Serial.println(doorOpen ? "Kapak ACIK" : "Kapak KAPALI");
  beep(1);
}

void loop() {
  handleSerial();
  checkDoor();
  checkWeight();

  pollReaders();

  if (mpuReady && millis() - lastImpact > IMPACT_COOLDOWN_MS &&
      fabs(accelMagnitude() - 1.0) > IMPACT_LIMIT_G) {
    lastImpact = millis();
    sendReading(true);
  }

  bool due = sendPending ? millis() - lastAttempt > 3000 : millis() - lastSend > HEARTBEAT_MS;
  if (due) sendPending = !sendReading();

  if (alarmOn || overWeight) beep(1, 80);  // toplam ağırlık 2000 g veya üzerindeyse
  delay(20);
}
