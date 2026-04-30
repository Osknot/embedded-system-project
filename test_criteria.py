# test_criteria.py — run on Pico 2 via Thonny REPL
# Tests all 3 success criteria. Read output in Shell pane.

import utime
from machine import Pin
import config as C
from events import Ultrasonic, OLED, Motors, IRReceiver, EventQueue, EV_IR

PASS = "[PASS]"
FAIL = "[FAIL]"

def sep(): print("-" * 36)

# ─────────────────────────────────────────────
# TC1: Obstacle safety stop within 2 s
# Place hand < 15 cm in front of sensor at start.
# ─────────────────────────────────────────────
def test_tc1():
    sep()
    print("TC1: Safety stop")
    print("Place obstacle <15cm NOW, press Enter")
    input()
    sonic  = Ultrasonic()
    mtr    = Motors()
    mtr.set(C.BASE_SPEED, C.BASE_SPEED)   # start moving
    start  = utime.ticks_ms()
    stopped = False
    while utime.ticks_diff(utime.ticks_ms(), start) < 3000:
        d = sonic.read_cm()
        if d < C.DIST_DANGER:
            mtr.stop()
            elapsed = utime.ticks_diff(utime.ticks_ms(), start)
            print(f"  Stopped at {elapsed} ms, dist={int(d)} cm")
            result = elapsed <= 2000
            print(PASS if result else FAIL,
                  "stopped within 2 s" if result else "took too long")
            stopped = True
            break
    if not stopped:
        print(FAIL, "obstacle not detected in 3 s")
    mtr.stop()

# ─────────────────────────────────────────────
# TC2: OLED updates within 200 ms of sensor read
# ─────────────────────────────────────────────
def test_tc2():
    sep()
    print("TC2: OLED refresh latency")
    sonic = Ultrasonic()
    oled  = OLED()
    delays = []
    for i in range(5):
        t0 = utime.ticks_ms()
        d  = sonic.read_cm()
        oled.fill(0)
        oled.text(f"D:{int(d)}cm", 0, 0)
        oled.show()
        dt = utime.ticks_diff(utime.ticks_ms(), t0)
        delays.append(dt)
        print(f"  sample {i+1}: {dt} ms")
        utime.sleep_ms(150)
    worst = max(delays)
    result = worst <= 200
    print(PASS if result else FAIL,
          f"worst={worst} ms (limit 200 ms)")

# ─────────────────────────────────────────────
# TC3: IR command latency < 150 ms
# Press any direction on the remote when prompted.
# ─────────────────────────────────────────────
def test_tc3():
    sep()
    print("TC3: IR command latency")
    print("Press a direction button on the remote (5 s window)...")
    q   = EventQueue()
    ir  = IRReceiver(q)
    mtr = Motors()
    t0  = utime.ticks_ms()
    got = False
    while utime.ticks_diff(utime.ticks_ms(), t0) < 5000:
        ir.poll()
        ev = q.pop()
        if ev and ev.type == EV_IR:
            elapsed = utime.ticks_diff(utime.ticks_ms(), t0)
            # Trigger motor so latency is observable
            mtr.set(C.BASE_SPEED, C.BASE_SPEED)
            utime.sleep_ms(200)
            mtr.stop()
            print(f"  IR code received, latency ~{elapsed} ms")
            result = elapsed <= 150
            print(PASS if result else FAIL,
                  f"{elapsed} ms (limit 150 ms)")
            got = True
            break
    if not got:
        print(FAIL, "no IR signal received in 5 s")

# ─────────────────────────────────────────────
sep()
print("EnvBot — success criteria test suite")
sep()
test_tc1()
test_tc2()
test_tc3()
sep()
print("Done. Check [PASS]/[FAIL] above.")
