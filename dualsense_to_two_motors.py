# dualsense_to_two_motors.py
import asyncio
from contextlib import suppress
from bleak import BleakScanner, BleakClient
import pygame
from queue import SimpleQueue
import threading

# The Pybricks Command/Event characteristic (stdin/stdout via events)
PYBRICKS_CMD_EVT_UUID = "c5f50002-8280-46da-89f4-6d8051e4aeef"  # corrected UUID format
HUB_NAME = "Roboboboboborob"  # change if you renamed it; many hubs advertise as "Pybricks Hub"

DEADZONE = 0.30  # for sticks (direction)

def axis_to_pct(val):  # map [-1..1] -> [0..100]
    return max(0, min(100, int(round((val + 1.0) * 50.0))))

def joystick_reader(cmd_q: SimpleQueue, stop_event: asyncio.Event):
    pygame.init()
    pygame.joystick.init()
    if pygame.joystick.get_count() == 0:
        print("No controllers detected.")
        return

    # Prefer a DualSense-like name if present
    js_index = 0
    for i in range(pygame.joystick.get_count()):
        name = pygame.joystick.Joystick(i).get_name()
        if "dualsense" in name.lower() or "wireless controller" in name.lower():
            js_index = i
            break

    js = pygame.joystick.Joystick(js_index)
    js.init()
    print(f"Using controller: {js.get_name()}")

    last_dir_a = "A0 "
    last_dir_b = "B0 "

    def put_cmd(c: bytes):
        while cmd_q.qsize() > 16:
            try:
                cmd_q.get_nowait()
            except:
                break
        cmd_q.put(c)

    while not stop_event.is_set():
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                stop_event.set()
                return

            # Handle button presses
            if event.type == pygame.JOYBUTTONDOWN:
                print(f"[local] Button {event.button} pressed.")
                if event.button == 0:
                    put_cmd("X40".encode())
                    put_cmd("Z40".encode())
                elif event.button == 1:
                    put_cmd("X99".encode())
                    put_cmd("Z99".encode())

            # Handle joystick axis movement
            if event.type == pygame.JOYAXISMOTION:
                if event.axis == 1:  # Left stick Y-axis for Motor A
                    yA = js.get_axis(1)
                    new_dir_a = "A0 "
                    if yA <= -DEADZONE:
                        new_dir_a = "A+ "
                    elif yA >= DEADZONE:
                        new_dir_a = "A- "
                    if new_dir_a != last_dir_a:
                        put_cmd(new_dir_a.encode())
                        last_dir_a = new_dir_a

                elif event.axis == 4:  # Right stick Y-axis for Motor B
                    yB = js.get_axis(4)
                    new_dir_b = "B0 "
                    if yB <= -DEADZONE:
                        new_dir_b = "B- "
                    elif yB >= DEADZONE:
                        new_dir_b = "B+ "
                    if new_dir_b != last_dir_b:
                        put_cmd(new_dir_b.encode())
                        last_dir_b = new_dir_b

    pygame.joystick.quit()
    pygame.quit()
    print("Joystick reader stopped.")

async def ble_task(cmd_q: SimpleQueue, stop_event: asyncio.Event):
    ready_event = asyncio.Event()

    def handle_rx(_, data: bytearray):
        # Event 0x01 = WRITE_STDOUT → payload is hub's stdout
        if data and data[0] == 0x01:
            payload = data[1:]
            if payload == b"rdy":
                ready_event.set()
            else:
                # forward hub prints to console
                try:
                    print("[hub]", payload.decode())
                except Exception:
                    pass

    print(f"Scanning for hub named '{HUB_NAME}' ...")
    dev = await BleakScanner.find_device_by_name(HUB_NAME)
    if dev is None:
        # fallback: pick the first device with "Pybricks" in its name
        print("Named hub not found; scanning for any 'Pybricks' device...")
        for d in await BleakScanner.discover(timeout=5.0):
            if d.name and "Pybricks" in d.name:
                dev = d
                break
    if dev is None:
        print("Could not find a Pybricks hub. Make sure it's powered and not connected elsewhere.")
        return

    print("Connecting...")
    async with BleakClient(dev) as client:
        print("Connected. Start the program on the hub now (press the button).")
        await client.start_notify(PYBRICKS_CMD_EVT_UUID, handle_rx)

        async def send(payload: bytes):
            await ready_event.wait()
            ready_event.clear()
            # 0x06 = WRITE_STDIN command for the Pybricks Command/Event characteristic
            await client.write_gatt_char(PYBRICKS_CMD_EVT_UUID, b"\x06" + payload, response=True)

        # Initialize default speeds
        await send(b"X50")
        await send(b"Z50")

        while not stop_event.is_set():
            try:
                cmd = cmd_q.get_nowait()
            except Exception:
                await asyncio.sleep(0.005)
                continue
            try:
                await send(cmd)
            except Exception as e:
                print("Send error:", e)
                break

        with(Exception):
            await send(b"A0 ")
            await send(b"B0 ")
            await send(b"BYE")

    print("Disconnected.")

def main():
    cmd_q = SimpleQueue()
    stop_event = asyncio.Event()
    t = threading.Thread(target=joystick_reader, args=(cmd_q, stop_event), daemon=True)
    t.start()
    try:
        asyncio.run(ble_task(cmd_q, stop_event))
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        t.join()

if __name__ == "__main__":
    main()
