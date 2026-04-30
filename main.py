# main.py — state machine + main loop

import utime
import config as C
from events import (EventQueue, IRReceiver, Ultrasonic, LightSensor,
                    LineSensors, Motors, RGBLed, Buzzer, OLED,
                    EV_IR)

# ── States ───────────────────────────────────
ST_IDLE       = "IDLE"
ST_MOVING     = "MOVING"
ST_WARNING    = "WARNING"
ST_DANGER     = "DANGER"
ST_ALERT_STOP = "ALERT_STOP"

# ── IR code → action map ─────────────────────
IR_MAP = {
    C.IR_FORWARD:  "forward",
    C.IR_BACKWARD: "backward",
    C.IR_LEFT:     "left",
    C.IR_RIGHT:    "right",
    C.IR_STOP:     "stop",
    C.IR_SPEED_UP: "speed_up",
    C.IR_SPEED_DN: "speed_dn",
}

# ── Mini-map (32×32 cells → 2 px each on right half of OLED) ──────
MAP_W, MAP_H = 32, 32
_map = [[0]*MAP_W for _ in range(MAP_H)]
_mx, _my = MAP_W//2, MAP_H//2  # robot position on map

def map_mark(dist_cm):
    """Plot obstacle directly ahead of robot on the mini-map."""
    if dist_cm >= C.DIST_MAX: return
    cells = int(dist_cm / 5)
    x = max(0, min(MAP_W-1, _mx))
    y = max(0, min(MAP_H-1, _my - cells))
    _map[y][x] = 1

# ── OLED draw ────────────────────────────────
def draw_oled(oled, state, dist, light, ll, lr, cmd, speed):
    oled.fill(0)

    # Left panel — stats
    d_str = f"{int(dist)}cm" if dist < C.DIST_MAX else "--cm"
    oled.text(f"D:{d_str}", 0, 0)
    oled.text(f"L:{light}%", 0, 10)
    oled.text(f"Spd:{speed}", 0, 20)
    oled.text(cmd[:8], 0, 30)

    # State banner
    if state == ST_ALERT_STOP:
        oled.fill_rect(0, 42, 60, 10, 1)
        oled.text("STOP!", 8, 43, 0)
    elif state == ST_DANGER:
        oled.fill_rect(0, 42, 60, 10, 1)
        oled.text("DANGER", 2, 43, 0)
    elif state == ST_WARNING:
        oled.rect(0, 42, 60, 10, 1)
        oled.text("WARN", 10, 43)

    # Line sensor values
    oled.text(f"Ln{ll},{lr}", 0, 55)

    # Separator
    oled.vline(63, 0, 64, 1)

    # Right panel — mini-map
    oled.rect(64, 0, 64, 64, 1)
    for gy in range(MAP_H):
        for gx in range(MAP_W):
            if _map[gy][gx]:
                oled.fill_rect(64 + gx*2, gy*2, 2, 2, 1)
    # Robot: hollow 3×3 dot
    rx = 64 + _mx*2
    ry = _my*2
    oled.fill_rect(rx-1, ry-1, 3, 3, 1)
    oled.pixel(rx, ry, 0)

    oled.show()

# ── Helpers ──────────────────────────────────
def apply_move(motors, direction, speed):
    ts = C.TURN_SPEED
    if   direction == "forward":  motors.set( speed,  speed)
    elif direction == "backward": motors.set(-speed, -speed)
    elif direction == "left":     motors.set(-ts,  ts)
    elif direction == "right":    motors.set( ts, -ts)
    elif direction == "stop":     motors.stop()

# ── Main ─────────────────────────────────────
def main():
    q      = EventQueue()
    ir     = IRReceiver(q)
    sonic  = Ultrasonic()
    light  = LightSensor()
    line   = LineSensors()
    mtr    = Motors()
    led    = RGBLed()
    buzz   = Buzzer()
    oled   = OLED()

    state     = ST_IDLE
    speed     = C.BASE_SPEED
    direction = "stop"
    last_cmd  = "Idle"
    danger_t  = 0

    dist_v = C.DIST_MAX
    light_v = 0
    ll_v = lr_v = 0

    oled_tick = utime.ticks_ms()
    buzz.beep(100, 2)  # startup chime
    led.green()

    while True:
        # 1 — collect IR events
        ir.poll()

        # 2 — read sensors
        dist_v        = sonic.read_cm()
        light_v       = light.read()
        ll_v, lr_v    = line.read()
        map_mark(dist_v)

        # 3 — process one event per tick (keeps loop fast)
        ev = q.pop()
        if ev and ev.type == EV_IR:
            action = IR_MAP.get(ev.data)
            if action == "speed_up":
                speed = min(100, speed + 10)
                last_cmd = f"Spd{speed}"
            elif action == "speed_dn":
                speed = max(20, speed - 10)
                last_cmd = f"Spd{speed}"
            elif action in ("forward","backward","left","right","stop"):
                direction = action
                last_cmd  = action.capitalize()
                # Any command can break out of ALERT_STOP / DANGER
                if action == "stop":
                    state = ST_IDLE
                elif state in (ST_ALERT_STOP, ST_DANGER, ST_WARNING):
                    state = ST_MOVING
                else:
                    state = ST_MOVING if action != "stop" else ST_IDLE

        # 4 — state machine
        if state == ST_IDLE:
            mtr.stop()
            led.off()

        elif state == ST_MOVING:
            if direction == "forward" and dist_v < C.DIST_WARN:
                state    = ST_WARNING
                danger_t = utime.ticks_ms()
            else:
                apply_move(mtr, direction, speed)
                led.green()

        elif state == ST_WARNING:
            led.amber()
            if dist_v >= C.DIST_WARN:
                state = ST_MOVING              # cleared
            elif dist_v < C.DIST_DANGER:
                state    = ST_DANGER
                danger_t = utime.ticks_ms()
            else:
                mtr.set(speed//2, speed//2)   # half speed

        elif state == ST_DANGER:
            led.red()
            el = utime.ticks_diff(utime.ticks_ms(), danger_t)
            if dist_v >= C.DIST_WARN:
                state = ST_MOVING              # obstacle gone
            elif el > C.STOP_MS:
                state = ST_ALERT_STOP
            elif el > C.SLOW_MS:
                mtr.set(speed//4, speed//4)
                buzz.beep(40)
            else:
                mtr.set(speed//2, speed//2)

        elif state == ST_ALERT_STOP:
            mtr.stop()
            led.red()
            buzz.beep(40, 3)
            utime.sleep_ms(300)               # rate-limit buzzer

        # 5 — refresh OLED
        if utime.ticks_diff(utime.ticks_ms(), oled_tick) >= C.OLED_MS:
            draw_oled(oled, state, dist_v, light_v,
                      ll_v, lr_v, last_cmd, speed)
            oled_tick = utime.ticks_ms()

        utime.sleep_ms(C.LOOP_MS)

main()
