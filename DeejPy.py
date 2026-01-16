import serial
import time
import threading
import subprocess
import os
import json
import math

# --- Load configuration ---
with open("config.json", "r") as f:
    config = json.load(f)

SERIAL_PORT = config.get("serial_port", "/dev/ttyUSB0")
BAUD_RATE = config.get("baud_rate", 115200)
UPDATE_INTERVAL = config.get("update_interval", 0.05)
NUM_FADERS = config.get("num_faders", 5)
SPLIT_CHAR = config.get("split_char", ",")
FADER_MAPPING = {int(k): v for k, v in config.get("fader_mapping", {}).items()}
DRY_RUN = config.get("dry_run", True)
FADER_SETUP = config.get("fader_setup", {})
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deej.log")

fader_values = [0] * NUM_FADERS
calculated_volumes = [0.0] * NUM_FADERS

def log_event(msg):
    """Append a timestamped message to the Deej log file."""
    try:
        with open(LOG_FILE, "a") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except Exception as e:
        print(f"[WARN] Could not write to log file: {e}")

def plasma_notify_running():
    """Show a simple notification that the Deej controller is running."""
    try:
        subprocess.run([
            "notify-send",
            "-a", "Deej",
            "Deej controller is running",
            "--expire-time=5000"
        ])
    except Exception as e:
        print(f"[ERROR] Running notification failed: {e}")

def plasma_notify_replug(message):
    """Show a passive notification prompting the user to replug the device."""
    try:
        subprocess.run([
            "notify-send",
            "-a", "Deej",
            "Deej",
            message,
            "--expire-time=5000"
        ])
    except Exception as e:
        print(f"[WARN] Could not show replug notification: {e}")

# --- Serial reader ---
def read_serial():
    
    global fader_values

    connected = False
    ser = None
    last_data_time = time.time()
    GRACE_PERIOD = 5
    reconnect_start_time = None
    notified = False

    while True:
        # Attempt to connect if disconnected
        if not connected:
            if not os.path.exists(SERIAL_PORT):
                if reconnect_start_time is None:
                    reconnect_start_time = time.time()
                    notified = False
                elapsed = time.time() - reconnect_start_time
                if elapsed > GRACE_PERIOD and not notified:
                    plasma_notify_replug(f"Deej device {SERIAL_PORT} not detected.\nTry replugging it.")
                    log_event(f"Passive notification: Deej device {SERIAL_PORT} not detected")
                    notified = True
                time.sleep(0.2)
                continue

            try:
                ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
                connected = True
                last_data_time = time.time()
                reconnect_start_time = None
                notified = False
                log_event(f"Serial connected successfully to {SERIAL_PORT}")
                print("[INFO] Serial connected successfully.")
            except Exception as e:
                log_event(f"Failed to open serial port {SERIAL_PORT}: {e}")
                time.sleep(0.5)
                continue

        # Serial connected, read loop
        try:
            line = ser.readline().decode(errors='ignore').strip()
            if line:
                last_data_time = time.time()
                parts = line.split('|')
                try:
                    values = [int(x) for x in parts]
                    if len(values) == NUM_FADERS:
                        fader_values[:] = values
                except ValueError:
                    pass

            try:
                ser.flush()
            except (serial.serialutil.SerialException, OSError):
                log_event("Serial flush failed, reconnecting...")
                print("[WARN] Serial flush failed, reconnecting...")
                connected = False
                try: ser.close()
                except: pass
                reconnect_start_time = time.time()
                notified = False
                continue

            # No data timeout
            if connected and (time.time() - last_data_time > 3):
                log_event("No data received from serial for >3s, reconnecting...")
                print("[WARN] No data received for >3s, reconnecting...")
                connected = False
                try: ser.close()
                except: pass
                reconnect_start_time = time.time()
                notified = False
                continue

        except (serial.serialutil.SerialException, OSError) as e:
            log_event(f"Serial I/O error: {e}, reconnecting...")
            print(f"[WARN] Serial I/O error, reconnecting: {e}")
            connected = False
            try: ser.close()
            except: pass
            reconnect_start_time = time.time()
            notified = False
            continue

        except Exception as e:
            log_event(f"Unexpected serial read error: {e}")
            print(f"[WARN] Unexpected serial read error (non-fatal): {e}")
            time.sleep(0.1)

# --- Fader value to volume ---
def fader_to_volume(fader_index, val):
    calib = FADER_SETUP.get(str(fader_index), {"min_val": 0, "max_val": 1023, "exp": 2.0})
    min_val = calib.get("min_val", 0)
    max_val = calib.get("max_val", 1023)
    exp = calib.get("exp", 2.0)
    x = max(0.0, min((val - min_val) / (max_val - min_val), 1.0))
    return math.pow(x, exp)

# --- PulseAudio sink inputs ---
def get_sink_inputs():
    result = subprocess.run(['pactl', 'list', 'sink-inputs'], capture_output=True, text=True)
    lines = result.stdout.splitlines()
    sink_inputs = {}
    current_id = None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("Sink Input #"):
            current_id = stripped.split("#")[1]
            current_app = None
        elif stripped.startswith("application.name ="):
            current_app = stripped.split('=')[1].strip().strip('"').lower()
            if current_id:
                sink_inputs.setdefault(current_app, []).append(current_id)
    return sink_inputs

# --- Update volumes ---
def update_volume():
    global calculated_volumes
    while True:
        sink_inputs = get_sink_inputs()
        mapped_apps = set()
        for target in FADER_MAPPING.values():
            if isinstance(target, str):
                t_lower = target.lower()
                if t_lower not in ['master','unbound']:
                    mapped_apps.add(t_lower)
            elif isinstance(target, list):
                for t in target:
                    t_lower = t.lower()
                    if t_lower not in ['master','unbound']:
                        mapped_apps.add(t_lower)

        unbound_value = None

        for i, val in enumerate(fader_values):
            targets = FADER_MAPPING.get(i)
            if not targets:
                continue
            if isinstance(targets, str):
                targets = [targets]

            volume = fader_to_volume(i, val)
            calculated_volumes[i] = volume

            for target in targets:
                t_lower = target.lower()
                if t_lower == 'master':
                    if DRY_RUN: print(f"[DRY RUN] MASTER volume: {volume:.2f}")
                    else: subprocess.run(['pactl','set-sink-volume','@DEFAULT_SINK@',f'{int(volume*100)}%'])
                elif t_lower == 'unbound':
                    unbound_value = volume
                else:
                    ids = sink_inputs.get(t_lower)
                    if ids:
                        for sid in ids:
                            if DRY_RUN: print(f"[DRY RUN] {t_lower.upper()} (ID {sid}) -> {volume:.2f}")
                            else: subprocess.run(['pactl','set-sink-input-volume',sid,f'{int(volume*100)}%'])

        if unbound_value is not None:
            for app_name, ids in sink_inputs.items():
                app_lower = app_name.lower()
                is_mapped = False
                for target in FADER_MAPPING.values():
                    targets = [target] if isinstance(target, str) else target
                    for t in targets:
                        t_lower = t.lower()
                        if t_lower in ['master', 'unbound']:
                            continue
                        if t_lower in app_lower:
                            is_mapped = True
                            break
                    if is_mapped:
                        break
                if not is_mapped:
                    for sid in ids:
                        if DRY_RUN:
                            print(f"[DRY RUN] UNBOUND {app_name.upper()} (ID {sid}) -> {unbound_value:.2f}")
                        else:
                            subprocess.run(['pactl','set-sink-input-volume',sid,f'{int(unbound_value*100)}%'])

        time.sleep(UPDATE_INTERVAL)

# --- Main ---
if __name__ == "__main__":
    mode = "DRY RUN" if DRY_RUN else "LIVE"
    print(f"Starting Deej Linux PulseAudio ({mode})")

    threading.Thread(target=read_serial, daemon=True).start()
    plasma_notify_running()
    update_volume()
