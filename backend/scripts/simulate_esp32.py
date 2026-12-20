"""ESP32 olmadan sistemi denemek için sahte cihaz.

Kullanım: python -m scripts.simulate_esp32 <cihaz-anahtarı> [sunucu-adresi]
Komutlar:
  kart KART          kullanıcı kartı okutur
  etiket ETIKET      ekipman etiketi okutur
  ac                 kapağı açar
  agirlik GRAM       dolaptaki toplam ağırlığı değiştirir
  kapat              kapağı kapatır
  darbe              darbe bildirir
  cik                betiği kapatır
"""

import json
import sys
import threading
import urllib.error
import urllib.request

HEARTBEAT_SECONDS = 20


class Device:
    def __init__(self, key: str, base: str):
        self.key, self.base = key, base.rstrip("/")
        self.weight, self.door_open = 1000.0, False

    def post(self, path: str, body: dict) -> str:
        request = urllib.request.Request(
            self.base + path, data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "X-Device-Key": self.key})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.read().decode()
        except urllib.error.HTTPError as error:
            return f"HATA {error.code}: {error.read().decode()}"
        except OSError as error:
            return f"Sunucuya ulaşılamadı: {error}"

    def send(self, impact: bool = False) -> str:
        return self.post("/api/sensor", {"weight_g": self.weight, "door_open": self.door_open,
                                         "impact": impact})

    def run(self, line: str) -> str:
        parts = line.split()
        match parts:
            case ["kart", card]:
                return self.post("/api/rfid", {"card_uid": card})
            case ["etiket", tag]:
                return self.post("/api/rfid", {"rfid_tag": tag})
            case ["ac"]:
                self.door_open = True
            case ["kapat"]:
                self.door_open = False
            case ["agirlik", value]:
                try:
                    self.weight = float(value)
                except ValueError:
                    return "Ağırlık sayı olmalı"
            case ["darbe"]:
                return self.send(impact=True)
            case _:
                return "Komutlar: kart KART | etiket ETIKET | ac | agirlik GRAM | kapat | darbe | cik"
        return self.send()


def main() -> None:
    if len(sys.argv) not in (2, 3):
        sys.exit("Kullanım: python -m scripts.simulate_esp32 <cihaz-anahtarı> [sunucu-adresi]")
    device = Device(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else "http://127.0.0.1:8000")
    print(device.send())

    stop = threading.Event()

    def heartbeat() -> None:
        while not stop.wait(HEARTBEAT_SECONDS):
            device.send()

    threading.Thread(target=heartbeat, daemon=True).start()
    print(__doc__)
    try:
        while (line := input(f"[{device.weight:g} g, kapak {'açık' if device.door_open else 'kapalı'}]> ").strip()) != "cik":
            print(device.run(line))
    except (EOFError, KeyboardInterrupt):
        pass
    stop.set()


if __name__ == "__main__":
    main()
