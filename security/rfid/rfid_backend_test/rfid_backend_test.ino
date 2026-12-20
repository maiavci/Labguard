#include <SPI.h>
#include <MFRC522.h>
#include <WiFi.h>
#include <HTTPClient.h>

// ESP32 pinleri
constexpr byte SCK_PIN = 18;
constexpr byte MOSI_PIN = 23;
constexpr byte MISO_PIN = 19;
constexpr byte RST_PIN = 26;
constexpr byte USER_SS = 27;
constexpr byte EQUIPMENT_SS = 25;

constexpr unsigned long PAIR_TIMEOUT = 60000;
constexpr unsigned long REMOVE_TIMEOUT = 750;

MFRC522 userReader(USER_SS, RST_PIN);
MFRC522 equipmentReader(EQUIPMENT_SS, RST_PIN);

String backendUrl;
String deviceKey;

String pendingUser = "";
unsigned long userScannedAt = 0;

bool ready = false;

struct ReaderPresence {
    String uid = "";
    unsigned long lastSeen = 0;
};

ReaderPresence userPresence;
ReaderPresence equipmentPresence;

String readInput() {
    while (!Serial.available()) {
        delay(20);
    }

    String value = Serial.readStringUntil('\n');

    if (value.endsWith("\r")) {
        value.remove(value.length() - 1);
    }

    return value;
}

bool connectWiFi() {
    Serial.println("WiFi ag adini giriniz:");
    String ssid = readInput();

    Serial.println("WiFi parolasini giriniz:");
    String password = readInput();

    WiFi.mode(WIFI_STA);
    WiFi.begin(ssid.c_str(), password.c_str());

    Serial.println("WiFi baglantisi kuruluyor...");

    unsigned long started = millis();

    while (WiFi.status() != WL_CONNECTED) {
        if (millis() - started > 30000) {
            Serial.println("\nWiFi baglantisi basarisiz!");
            return false;
        }

        delay(500);
        Serial.print(".");
    }

    Serial.println("\nWiFi baglantisi basarili!");
    Serial.print("ESP32 IP: ");
    Serial.println(WiFi.localIP());

    return true;
}

bool checkReader(MFRC522 &reader, const char* name) {
    byte version = reader.PCD_ReadRegister(
        MFRC522::VersionReg
    );

    Serial.print(name);
    Serial.print(" - Firmware: 0x");
    Serial.println(version, HEX);

    return version != 0x00 && version != 0xFF;
}

String formatUID(MFRC522 &reader) {
    String uid = "";

    for (byte i = 0; i < reader.uid.size; i++) {
        if (i > 0) {
            uid += ":";
        }

        if (reader.uid.uidByte[i] < 0x10) {
            uid += "0";
        }

        uid += String(reader.uid.uidByte[i], HEX);
    }

    uid.toUpperCase();
    return uid;
}

String readNewCard(
    MFRC522 &reader,
    ReaderPresence &presence
) {
    byte atqa[2];
    byte atqaSize = sizeof(atqa);

    MFRC522::StatusCode status =
        reader.PICC_WakeupA(atqa, &atqaSize);

    if (status != MFRC522::STATUS_OK ||
        !reader.PICC_ReadCardSerial()) {

        if (millis() - presence.lastSeen >= REMOVE_TIMEOUT) {
            presence.uid = "";
        }

        return "";
    }

    String uid = formatUID(reader);

    reader.PICC_HaltA();
    reader.PCD_StopCrypto1();

    bool newPresentation = (uid != presence.uid);

    presence.uid = uid;
    presence.lastSeen = millis();

    if (newPresentation) {
        return uid;
    }

    return "";
}

void sendRFID(
    const String &cardUID,
    const String &equipmentUID
) {
    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("HATA: WiFi baglantisi yok.");
        return;
    }

    WiFiClient client;
    HTTPClient http;

    String url = backendUrl + "/api/rfid";

    if (!http.begin(client, url)) {
        Serial.println("HTTP baglantisi baslatilamadi.");
        return;
    }

    http.setTimeout(5000);

    http.addHeader(
        "Content-Type",
        "application/json"
    );

    http.addHeader(
        "X-Device-Key",
        deviceKey
    );

    String body = "{\"card_uid\":\"";
    body += cardUID;
    body += "\",\"rfid_tag\":\"";
    body += equipmentUID;
    body += "\"}";

    Serial.println("Backend'e RFID verisi gonderiliyor...");

    int httpCode = http.POST(body);

    Serial.print("HTTP kodu: ");
    Serial.println(httpCode);

    if (httpCode > 0) {
        Serial.print("Backend cevabi: ");
        Serial.println(http.getString());
    }

    if (httpCode == 201) {
        Serial.println("Islem basariyla olusturuldu.");
        Serial.println("Kullanici onayi bekleniyor.");
    } else {
        Serial.println("RFID islemi basarisiz.");
    }

    http.end();
}

void setup() {
    Serial.begin(115200);
    delay(1500);

    Serial.println("==========================");
    Serial.println("LabGuard RFID Backend Test");
    Serial.println("==========================");

    if (!connectWiFi()) {
        return;
    }

    Serial.println("Backend adresini giriniz:");
    backendUrl = readInput();

    while (backendUrl.endsWith("/")) {
        backendUrl.remove(backendUrl.length() - 1);
    }

    Serial.println("ESP32 cihaz anahtarini giriniz:");
    deviceKey = readInput();

    pinMode(USER_SS, OUTPUT);
    pinMode(EQUIPMENT_SS, OUTPUT);

    digitalWrite(USER_SS, HIGH);
    digitalWrite(EQUIPMENT_SS, HIGH);

    SPI.begin(SCK_PIN, MISO_PIN, MOSI_PIN);

    userReader.PCD_Init();
    equipmentReader.PCD_Init();

    bool userOK = checkReader(
        userReader, "Kullanici okuyucusu"
    );

    bool equipmentOK = checkReader(
        equipmentReader, "Ekipman okuyucusu"
    );

    if (!userOK || !equipmentOK) {
        Serial.println("RFID baglantilarini kontrol edin.");
        return;
    }

    ready = true;

    Serial.println("Sistem hazir!");
    Serial.println("Once kullanici kartini okutunuz.");
}

void loop() {
    if (!ready) {
        delay(1000);
        return;
    }

    if (pendingUser.length() > 0 &&
        millis() - userScannedAt >= PAIR_TIMEOUT) {

        pendingUser = "";

        Serial.println("Kart eslestirme suresi doldu.");
        Serial.println("Kullanici kartini tekrar okutunuz.");
    }

    String userUID = readNewCard(
        userReader, userPresence
    );

    if (userUID.length() > 0) {
        pendingUser = userUID;
        userScannedAt = millis();

        Serial.print("Kullanici UID: ");
        Serial.println(userUID);

        Serial.println("Ekipman etiketini okutunuz.");
    }

    String equipmentUID = readNewCard(
        equipmentReader, equipmentPresence
    );

    if (equipmentUID.length() > 0) {

        Serial.print("Ekipman UID: ");
        Serial.println(equipmentUID);

        if (pendingUser.length() == 0) {
            Serial.println("Once kullanici kartini okutunuz.");
        } else if (pendingUser == equipmentUID) {
            Serial.println("Kullanici ve ekipman UID ayni olamaz.");
            pendingUser = "";
        } else {
            String cardUID = pendingUser;

            // Ayni cift otomatik tekrar gonderilmez.
            pendingUser = "";

            sendRFID(cardUID, equipmentUID);
        }

        Serial.println("Yeni islem icin kullanici kartini okutunuz.");
    }

    delay(50);
}
