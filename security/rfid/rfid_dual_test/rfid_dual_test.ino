
#include <SPI.h>
#include <MFRC522.h>

// Ortak SPI pinleri
#define SCK_PIN  18
#define MISO_PIN 19
#define MOSI_PIN 23

// RFID kontrol pinleri
#define USER_SS_PIN  27
#define EQUIP_SS_PIN 25
#define RST_PIN      26

// RFID okuyuculari
MFRC522 userReader(USER_SS_PIN, RST_PIN);
MFRC522 equipmentReader(EQUIP_SS_PIN, RST_PIN);

// UID yazdirma fonksiyonu
void printUID(MFRC522 &reader) {

  for (byte i = 0; i < reader.uid.size; i++) {

    if (reader.uid.uidByte[i] < 0x10) {
      Serial.print("0");
    }

    Serial.print(reader.uid.uidByte[i], HEX);

    if (i < reader.uid.size - 1) {
      Serial.print(":");
    }
  }
}

// RFID okuyucu kontrol fonksiyonu
void checkReader(MFRC522 &reader,
                 const char* readerName) {

  if (!reader.PICC_IsNewCardPresent()) {
    return;
  }

  if (!reader.PICC_ReadCardSerial()) {
    return;
  }

  Serial.println("-------------------------");

  Serial.print("Okuyucu: ");
  Serial.println(readerName);

  Serial.print("UID: ");
  printUID(reader);
  Serial.println();

  MFRC522::PICC_Type cardType =
      reader.PICC_GetType(reader.uid.sak);

  Serial.print("Kart tipi: ");
  Serial.println(reader.PICC_GetTypeName(cardType));

  Serial.println("-------------------------");

  reader.PICC_HaltA();
  reader.PCD_StopCrypto1();
}

void setup() {

  Serial.begin(115200);
  delay(1000);

  // Baslangicta iki okuyucu da secili degil
  pinMode(USER_SS_PIN, OUTPUT);
  pinMode(EQUIP_SS_PIN, OUTPUT);

  digitalWrite(USER_SS_PIN, HIGH);
  digitalWrite(EQUIP_SS_PIN, HIGH);

  // SPI haberlesmesini baslat
  SPI.begin(SCK_PIN, MISO_PIN, MOSI_PIN);

  // RFID okuyucularini baslat
  userReader.PCD_Init();
  equipmentReader.PCD_Init();

  Serial.println("=========================");
  Serial.println("LabGuard Dual RFID v1.0");
  Serial.println("=========================");

  Serial.println("Kullanici okuyucusu:");
  userReader.PCD_DumpVersionToSerial();

  Serial.println("Ekipman okuyucusu:");
  equipmentReader.PCD_DumpVersionToSerial();

  Serial.println("Kart veya etiket okutunuz...");
}

void loop() {

  // Kullanici kartini kontrol et
  checkReader(userReader, "KULLANICI");

  // Ekipman etiketini kontrol et
  checkReader(equipmentReader, "EKIPMAN");

  delay(50);
}
