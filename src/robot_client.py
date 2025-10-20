try:
    import serial
except Exception as e:
    raise SystemExit("Błąd: brak pakietu 'pyserial'. Zainstaluj: pip install pyserial") from e
import threading
import time
import os

def crc8(data: bytes) -> int:
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc << 1) ^ 0x07 if (crc & 0x80) else (crc << 1)
            crc &= 0xFF
    return crc
class RobotClient:
    def __init__(self):
        self.ser = None
        self.log: list[str] = []
        self._watchdog_thread = None
        self._watchdog_stop_event = threading.Event()
        self._print_to_console = True
        self._log_path = None
    def _log_message(self, message: str, show_on_console: bool = True) -> None:
        timestamp = time.strftime("[%Y-%m-%d %H:%M:%S]")
        full_message = f"{timestamp} {message}"
        self.log.append(full_message)
        if show_on_console and self._print_to_console:
            print(message)
        if self._log_path:
            try:
                with open(self._log_path, "a", encoding="utf-8") as f:
                    f.write(full_message + "\n")
            except Exception:
                pass
    def connect(self, port: str, baud: int) -> None:
        if self.ser and getattr(self.ser, "is_open", False):
            self.disconnect()
        try:
            self.ser = serial.Serial(port, baudrate=baud, timeout=1, write_timeout=1)
            time.sleep(2.0)
            self.ser.flushInput()
            self._log_message(f"Połączono z {port} @ {baud}")
        except serial.SerialException as e:
            self._log_message(f"BŁĄD: Nie udało się otworzyć portu {port}: {e}", True)
            raise RuntimeError(f"Nie udało się otworzyć portu {port}: {e}") from e
        except Exception as e:
            self._log_message(f"BŁĄD: Ogólny błąd połączenia: {e}", True)
            raise RuntimeError(f"Ogólny błąd połączenia: {e}") from e
    def disconnect(self) -> None:
        if self._watchdog_thread and self._watchdog_thread.is_alive():
            self.watchdog_stop()
        if self.ser:
            try:
                self.ser.close()
            except Exception:
                pass
        self.ser = None
        self._log_message("Rozłączono.")
    def _make_frame(self, cmd: str, payload: str) -> bytes:
        frame = f"{cmd}|{payload}".encode("utf-8")
        crc = crc8(frame)
        return frame + f"|{crc:02X}\n".encode("utf-8")
    def send_with_retry(self, cmd: str, payload: str, retries: int = 2):
        if not self.ser or not getattr(self.ser, "is_open", False):
            self._log_message("Brak połączenia.", False)
            return False, None
        frame = self._make_frame(cmd, payload)
        show_console = cmd != "PING"
        for attempt in range(1, retries + 1):
            try:
                self.ser.write(frame)
                self.ser.flush()
                self.log.append(f">>> {frame.decode(errors='ignore').strip()}")
                time.sleep(0.1)
                resp = self.ser.readline().decode(errors="ignore").strip()
                if not resp:
                    self._log_message(f"[{cmd}] Brak odpowiedzi (próba {attempt}).", show_console)
                    continue
                self.log.append(f"<<< {resp}")
                up = resp.upper()
                if  "ACK" in up:
                    return True, resp
                if "ERR" in up:
                    self._log_message(f"[{cmd}] Odpowiedź: ERR", show_console)
                    return False, resp
            except Exception as e:
                self._log_message(f"Błąd wysyłania ({cmd}): {e}", show_console)
                time.sleep(0.5)
        return False, None

    def _watchdog_loop(self, period_s: float) -> None:
        while not self._watchdog_stop_event.is_set():
            ok, resp = self.send_with_retry("PING", "")  # Przechwytujemy też 'resp'
            if not ok:
                self._log_message("[WATCHDOG] Brak odpowiedzi!", show_on_console=False)
            else:
                self._log_message(f"[WATCHDOG] OK ({resp})", show_on_console=False)

            self._watchdog_stop_event.wait(period_s)
    def watchdog_start(self, period_s: float = 1.0, log_path: str = '.logs/running_logs.txt') -> None:
        if self._watchdog_thread and self._watchdog_thread.is_alive():
            self._log_message("WATCHDOG już działa.")
            return
        self._log_path = log_path
        try:
            os.makedirs(os.path.dirname(self._log_path), exist_ok=True)
            with open(self._log_path, "w", encoding="utf-8") as f:
                f.write("")
        except Exception as e:
            self._log_message(f"BŁĄD: Nie udało się utworzyć katalogu/pliku logu: {e}")
            self._log_path = None
        self._watchdog_stop_event.clear()
        self._watchdog_thread = threading.Thread(
            target=self._watchdog_loop, args=(period_s,), daemon=True
        )
        self._watchdog_thread.start()
        self._log_message(f"Uruchomiono WATCHDOG co {period_s}s. Logowanie na bieżąco do: {self._log_path}")
    def watchdog_stop(self) -> None:
        self._watchdog_stop_event.set()
        if self._watchdog_thread:
            self._watchdog_thread.join(timeout=1)
        self._log_message("Zatrzymano WATCHDOG.")
    def save_log(self, path: str) -> None:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(self.log))
            self._log_message(f"Ręcznie zapisano pełen log ({len(self.log)} linii) do {path}")
        except Exception as e:
            self._log_message(f"Błąd zapisu logu: {e}")