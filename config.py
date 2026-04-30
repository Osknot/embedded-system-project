# config.py — hardware pins, thresholds, IR codes

# ── Motors ──────────────────────────────────
ML_FWD, ML_BWD, ML_PWM = 6, 7, 8   # left  motor
MR_FWD, MR_BWD, MR_PWM = 9, 10, 11 # right motor
MOTOR_FREQ   = 1000
BASE_SPEED   = 70   # 0-100 %
TURN_SPEED   = 60

# ── Ultrasonic ───────────────────────────────
TRIG_PIN     = 3
ECHO_PIN     = 4
DIST_WARN    = 30   # cm  → WARNING state
DIST_DANGER  = 15   # cm  → DANGER  state
DIST_MAX     = 200  # cm  → treat as clear

# ── IR receiver ──────────────────────────────
IR_PIN       = 16

# NEC codes for the bundled YahBoom remote
IR_FORWARD   = 0xFF629D
IR_BACKWARD  = 0xFFA857
IR_LEFT      = 0xFF22DD
IR_RIGHT     = 0xFFC23D
IR_STOP      = 0xFF02FD
IR_SPEED_UP  = 0xFF6897
IR_SPEED_DN  = 0xFFB04F

# ── RGB LED ──────────────────────────────────
LED_R, LED_G, LED_B = 18, 19, 20
LED_FREQ     = 1000

# ── Buzzer ───────────────────────────────────
BUZZER_PIN   = 21

# ── Sensors ──────────────────────────────────
LIGHT_PIN    = 26   # ADC0
LINE_L_PIN   = 27   # ADC1
LINE_R_PIN   = 28   # ADC2

# ── OLED (I2C1) ──────────────────────────────
OLED_SDA     = 14
OLED_SCL     = 15
OLED_ADDR    = 0x3C
OLED_FREQ    = 400_000

# ── Timing ───────────────────────────────────
LOOP_MS      = 20   # main loop period
OLED_MS      = 150  # display refresh
SLOW_MS      = 800  # time in DANGER before slowing
STOP_MS      = 1500 # time in DANGER before full stop
