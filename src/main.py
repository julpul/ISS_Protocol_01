import sys
from robot_client import RobotClient
try:
    from serial.tools import list_ports
except Exception as e:
    print("Błąd: brak pakietu 'pyserial' (serial.tools.list_ports). Zainstaluj: pip install pyserial")
    sys.exit(1)
def choose_port():
    ports = list(list_ports.comports())
    if not ports:
        print("Nie znaleziono portów szeregowych.")
        return None
    print("Dostępne porty:")
    for i, p in enumerate(ports, 1):
        desc = f"{p.device} [{p.description}]" if getattr(p, "description", "") else p.device
        print(f" {i}) {desc}")
    sel_str = input("Wybierz nr portu: ").strip()
    if not sel_str.isdigit():
        print("Nieprawidłowy wybór.")
        return None
    sel = int(sel_str)
    if not (1 <= sel <= len(ports)):
        print("Numer spoza zakresu.")
        return None
    return ports[sel - 1].device
def main_menu() -> None:
    client = RobotClient()
    baud = 115200
    while True:
        print("\n=== MENU ===")
        print("1) Połącz / Zmień port")
        print("2) Start WATCHDOG")
        print("3) Stop WATCHDOG")
        print("4) Wyślij komendę (M/R/V/S/B/I)")
        print("5) STATUS (PING)")
        print("6) Help")
        print("q) Quit")
        ch = input("> ").strip()
        if ch == "1":
            port = choose_port()
            if port:
                try:
                    if getattr(client, "ser", None):
                        client.disconnect()
                    client.connect(port, baud)
                    print(f"Połączono z {port} @ {baud}.")
                except Exception as e:
                    print(f"Błąd połączenia: {e}")
        elif ch == "2":
            try:
                client.watchdog_start(1.0)
            except Exception as e:
                print(f"Błąd WATCHDOG start: {e}")
        elif ch == "3":
            try:
                client.watchdog_stop()
            except Exception as e:
                print(f"Błąd WATCHDOG stop: {e}")
        elif ch == "4":
            if not getattr(client, "ser", None):
                print("Najpierw połącz.")
                continue
            cmd = input("CMD (M/R/V/S/B/I): ").strip().upper()
            if cmd not in {"M", "R", "V", "S", "B", "I"}:
                print("Nieznana komenda.")
                continue
            payload = ""
            if cmd in {"M", "R", "V"}:
                payload = input("Podaj wartość: ").strip()
                if not payload.isdigit():
                    ...
            try:
                ok, resp = client.send_with_retry(cmd, payload)
                if not ok:
                    print("Brak potwierdzenia.")
                else:
                    print(resp if resp else "OK.")
            except Exception as e:
                print(f"Błąd wysyłania: {e}")
        elif ch == "5":
            try:
                ok, resp = client.send_with_retry("PING", "")
                print(resp if ok and resp else ("Brak potwierdzenia."))
            except Exception as e:
                print(f"Błąd PING: {e}")
        elif ch == "6":
            print("Komendy:")
            print("  M ±cm   — uch o zadaną odległość w cm (dodatnia – przód, ujemna – tył)")
            print("  R ±deg  — obrót o zadaną liczbe kroków (dodatni – prawo, ujemny – lewo)")
            print("  V vel   — ustawienie prędkości liniowej")
            print("  S       — natychmiastowe zatrzymanie")
            print("  B       — odczyt sonaru w cm")
            print("  I       — odczyt czujnika IR")
            print("  PING    — sprawdzenie łączności")
            print("Ramka: CMD|PAYLOAD|CRC8\\n")
        elif ch == "q":
            try:
                client.disconnect()
            except Exception:
                pass
            print("Bye.")
            break
        else:
            print("Zły wybór.")
if __name__ == "__main__":
    try:
        main_menu()
    except KeyboardInterrupt:
        print("\nBye")