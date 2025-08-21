# hub_two_motors_receiver.py  (Pybricks firmware >= 3.x)
from pybricks.pupdevices import Motor
from pybricks.parameters import Port
from pybricks.tools import wait
from usys import stdin, stdout
from uselect import poll

mA = Motor(Port.A)
mB = Motor(Port.B)

speed_a = 50  # default speed % for A
speed_b = 50  # default speed % for B

p = poll()
p.register(stdin)

def ready():
    try:
        stdout.buffer.write(b"rdy")
    except Exception:
        pass

while True:
    ready()
    while not p.poll(0):
        wait(10)  # idle

    cmd = stdin.buffer.read(3)
    if not cmd:
        continue

    cmd_type, cmd_value = cmd[0:1], cmd[1:3]

    if cmd_type == b'A':
        if cmd_value == b'+ ':
            mA.dc(speed_a)
            print("A:RUN")
        elif cmd_value == b'- ':
            mA.dc(-speed_a)
            print("A:REV")
        else:
            mA.stop()
            print("A:STOP")

    elif cmd_type == b'B':
        if cmd_value == b'+ ':
            mB.dc(speed_b)
            print("B:RUN")
        elif cmd_value == b'- ':
            mB.dc(-speed_b)
            print("B:REV")
        else:
            mB.stop()
            print("B:STOP")

    elif cmd_type == b'X':  # set speed A
        try:
            speed_a = max(0, min(100, int(cmd_value)))
            print(f"A:SPD {speed_a}")
        except Exception as e:
            print(f"ERR A: {e}")

    elif cmd_type == b'Z':  # set speed B
        try:
            speed_b = max(0, min(100, int(cmd_value)))
            print(f"B:SPD {speed_b}")
        except Exception as e:
            print(f"ERR B: {e}")

    elif cmd == b'BYE':
        mA.stop()
        mB.stop()
        print("BYE")
        break

    else:
        print("UNK")
