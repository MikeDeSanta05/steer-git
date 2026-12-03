import ctypes
import os
import socket
import threading

def fail(message):
    print(message)
    input("Press Enter to close...")
    raise SystemExit(1)

DEVICE_ID = 1
NUM_BUTTONS = 16

DLL_PATHS = [
    r"C:\Program Files\vJoy\x64\vJoyInterface.dll",
    r"C:\Program Files (x86)\vJoy\x64\vJoyInterface.dll",
    r"C:\Program Files\vJoy\vJoyInterface.dll",
]
dll_path = next((p for p in DLL_PATHS if os.path.exists(p)), None)
if dll_path is None:
        fail("vJoyInterface.dll not found. Add its path to DLL_PATHS.")

vjoy = ctypes.WinDLL(dll_path)
vjoy.vJoyEnabled.restype = ctypes.c_int
vjoy.AcquireVJD.argtypes = [ctypes.c_uint]
vjoy.AcquireVJD.restype = ctypes.c_int
vjoy.SetAxis.argtypes = [ctypes.c_long, ctypes.c_uint, ctypes.c_uint]
vjoy.SetAxis.restype = ctypes.c_int
vjoy.SetBtn.argtypes = [ctypes.c_int, ctypes.c_uint, ctypes.c_ubyte]
vjoy.SetBtn.restype = ctypes.c_int
vjoy.ResetVJD.argtypes = [ctypes.c_uint]
vjoy.RelinquishVJD.argtypes = [ctypes.c_uint]

if not vjoy.vJoyEnabled():
    
    fail("vJoy driver is not enabled.")
if not vjoy.AcquireVJD(DEVICE_ID):
    fail(f"Could not acquire vJoy device {DEVICE_ID}.")

# steering, gas, brake, clutch, handbrake
AXIS_X, AXIS_Y, AXIS_Z, AXIS_RX, AXIS_RY = 0x30, 0x31, 0x32, 0x33, 0x34
AXIS_MIN, AXIS_MAX = 1, 0x8000

def steer_axis(n):
    n = max(-1.0, min(1.0, n))
    return int(AXIS_MIN + (n + 1) / 2 * (AXIS_MAX - AXIS_MIN))

def pedal_axis(p):
    p = max(0.0, min(1.0, p))
    return int(AXIS_MIN + p * (AXIS_MAX - AXIS_MIN))

def discovery_loop():
    try:
        dsock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        dsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        dsock.bind(("0.0.0.0", 5006))
    except OSError as e:
        print(f"Discovery is off (port 5006 unavailable): {e}")
        return
    name = socket.gethostname()
    while True:
        data, addr = dsock.recvfrom(256)
        if data.strip() == b"STEERPAD?":
            dsock.sendto(f"STEERPAD!,{name}".encode(), addr)

threading.Thread(target=discovery_loop, daemon=True).start()
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 5005))
print("Listening on port 5005... vJoy wheel is active.")

try:
    while True:
        data, addr = sock.recvfrom(1024)
        try:
            parts = data.decode().split(",")
            if len(parts) < 4:
                continue
            steer = float(parts[0])
            gas = float(parts[1])
            brake = float(parts[2])
            buttons = int(parts[3])
            clutch = float(parts[4]) if len(parts) > 4 else 0.0
            handbrake = float(parts[5]) if len(parts) > 5 else 0.0
        except ValueError:
            continue

        vjoy.SetAxis(steer_axis(steer), DEVICE_ID, AXIS_X)
        vjoy.SetAxis(pedal_axis(gas), DEVICE_ID, AXIS_Y)
        vjoy.SetAxis(pedal_axis(brake), DEVICE_ID, AXIS_Z)
        vjoy.SetAxis(pedal_axis(clutch), DEVICE_ID, AXIS_RX)
        vjoy.SetAxis(pedal_axis(handbrake), DEVICE_ID, AXIS_RY)
        for i in range(NUM_BUTTONS):
            vjoy.SetBtn(1 if (buttons >> i) & 1 else 0, DEVICE_ID, i + 1)
        print(f"steer={steer:+.2f} gas={gas:.2f} brake={brake:.2f} "
              f"clutch={clutch:.2f} hb={handbrake:.2f} btn={buttons}", end="\r")
except KeyboardInterrupt:
    vjoy.ResetVJD(DEVICE_ID)
    vjoy.RelinquishVJD(DEVICE_ID)
    print("\nStopped.")