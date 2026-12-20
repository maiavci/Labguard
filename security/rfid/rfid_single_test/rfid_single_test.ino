
#include <SPI.h>
#include <MFRC522.h>

// SPI pinleri
#define SCK_PIN  18
#define MISO_PIN 19
#define MOSI_PIN 23

// RFID kontrol pinleri
#define SS_PIN  27
#define RST_PIN 26

MFRC522 rfid(SS_PIN, RST_PIN);

void setup() {
  Serial.begin(115200);
  delay(1000);

  SPI.begin(SCK_PIN, MISO_PIN, MOSI_PIN, SS_PIN);

  rfid.PCD_Init();

  Serial.println("==========================");
  Serial.println("LabGuard RFID Test v1.0");
  Serial.println("==========================");

  rfid.PCD_DumpVersionToSerial();

  Serial.println("Kart veya etiket okutunuz...");
}

void loop() {

  // Yeni kart var mi?
  if (!rfid.PICC_IsNewCardPresent()) {
    return;
  }

  // Kart okunabiliyor mu?
  if (!rfid.PICC_ReadCardSerial()) {
    return;
  }

  Serial.println("--------------------------");
  Serial.println("RFID algilandi!");

  Serial.print("Kart UID: ");

  for (byte i = 0; i < rfid.uid.size; i++) {

    if (rfid.uid.uidByte[i] < 0x10) {
      Serial.print("0");
    }

    Serial.print(rfid.uid.uidByte[i], HEX);

    if (i < rfid.uid.size - 1) {
      Serial.print(":");
    }
  }

  Serial.println();

  MFRC522::PICC_Type cardType =
      rfid.PICC_GetType(rfid.uid.sak);

  Serial.print("Kart tipi: ");
  Serial.println(rfid.PICC_GetTypeName(cardType));

  Serial.println("--------------------------");

  rfid.PICC_HaltA();
  rfid.PCD_StopCrypto1();

  delay(500);
}
