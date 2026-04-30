# events.py — hardware drivers + event queue

from machine import Pin, PWM, I2C, ADC
import utime
import config as C

# ── Event types ──────────────────────────────
EV_IR       = "ir"       # IR command received
EV_DIST     = "dist"     # ultrasonic reading
EV_LIGHT    = "light"    # ambient brightness
EV_LINE     = "line"     # ground sensor pair

class Event:
    __slots__ = ("type", "data")
    def __init__(self, t, d): self.type = t; self.data = d

class EventQueue:
    def __init__(self):  self._q = []
    def push(self, ev):  self._q.append(ev)
    def pop(self):       return self._q.pop(0) if self._q else None
    def clear(self):     self._q.clear()

# ── IR Receiver (NEC, interrupt-driven) ──────
class IRReceiver:
    def __init__(self, queue):
        self._q    = queue
        self._cmd  = None
        self._pin  = Pin(C.IR_PIN, Pin.IN, Pin.PULL_UP)
        self._pin.irq(trigger=Pin.IRQ_FALLING, handler=self._irq)

    def _irq(self, pin):
        # NEC: 9 ms leader low
        t = utime.ticks_us()
        while pin.value() == 1:
            if utime.ticks_diff(utime.ticks_us(), t) > 15000: return
        # 4.5 ms leader high
        t = utime.ticks_us()
        while pin.value() == 0:
            if utime.ticks_diff(utime.ticks_us(), t) > 12000: return
        t = utime.ticks_us()
        while pin.value() == 1:
            if utime.ticks_diff(utime.ticks_us(), t) > 6000: return
        # 32 data bits
        bits = []
        for _ in range(32):
            while pin.value() == 0: pass
            t = utime.ticks_us()
            while pin.value() == 1: pass
            bits.append(0 if utime.ticks_diff(utime.ticks_us(), t) < 1000 else 1)
        code = 0
        for b in bits: code = (code << 1) | b
        self._cmd = code

    def poll(self):
        """Call each loop tick; pushes EV_IR if a code arrived."""
        if self._cmd is not None:
            code, self._cmd = self._cmd, None
            self._q.push(Event(EV_IR, code))

# ── Ultrasonic HC-SR04 ───────────────────────
class Ultrasonic:
    def __init__(self):
        self._trig = Pin(C.TRIG_PIN, Pin.OUT)
        self._echo = Pin(C.ECHO_PIN, Pin.IN)

    def read_cm(self):
        self._trig.value(0); utime.sleep_us(2)
        self._trig.value(1); utime.sleep_us(10)
        self._trig.value(0)
        t = utime.ticks_us()
        while self._echo.value() == 0:
            if utime.ticks_diff(utime.ticks_us(), t) > 30000: return C.DIST_MAX
        start = utime.ticks_us()
        while self._echo.value() == 1:
            if utime.ticks_diff(utime.ticks_us(), start) > 30000: return C.DIST_MAX
        return utime.ticks_diff(utime.ticks_us(), start) * 0.0343 / 2

# ── Light + Line sensors (ADC) ───────────────
class LightSensor:
    def __init__(self): self._adc = ADC(Pin(C.LIGHT_PIN))
    def read(self): return int(self._adc.read_u16() / 65535 * 100)

class LineSensors:
    def __init__(self):
        self._l = ADC(Pin(C.LINE_L_PIN))
        self._r = ADC(Pin(C.LINE_R_PIN))
    def read(self):
        l = int(self._l.read_u16() / 65535 * 100)
        r = int(self._r.read_u16() / 65535 * 100)
        return l, r

# ── Motors ───────────────────────────────────
class Motors:
    def __init__(self):
        self._lf  = Pin(C.ML_FWD, Pin.OUT)
        self._lb  = Pin(C.ML_BWD, Pin.OUT)
        self._lpw = PWM(Pin(C.ML_PWM)); self._lpw.freq(C.MOTOR_FREQ)
        self._rf  = Pin(C.MR_FWD, Pin.OUT)
        self._rb  = Pin(C.MR_BWD, Pin.OUT)
        self._rpw = PWM(Pin(C.MR_PWM)); self._rpw.freq(C.MOTOR_FREQ)

    def _side(self, fwd, bwd, pwm, speed):
        d = int(abs(speed) / 100 * 65535)
        if speed > 0:   fwd.value(1); bwd.value(0)
        elif speed < 0: fwd.value(0); bwd.value(1)
        else:           fwd.value(0); bwd.value(0)
        pwm.duty_u16(d)

    def set(self, left, right):
        self._side(self._lf, self._lb, self._lpw, left)
        self._side(self._rf, self._rb, self._rpw, right)

    def stop(self): self.set(0, 0)

# ── RGB LED ──────────────────────────────────
class RGBLed:
    def __init__(self):
        self._r = PWM(Pin(C.LED_R)); self._r.freq(C.LED_FREQ)
        self._g = PWM(Pin(C.LED_G)); self._g.freq(C.LED_FREQ)
        self._b = PWM(Pin(C.LED_B)); self._b.freq(C.LED_FREQ)

    def set(self, r, g, b):
        self._r.duty_u16(int(r/255*65535))
        self._g.duty_u16(int(g/255*65535))
        self._b.duty_u16(int(b/255*65535))

    def off(self):          self.set(0, 0, 0)
    def green(self):        self.set(0, 180, 0)
    def amber(self):        self.set(255, 140, 0)
    def red(self):          self.set(255, 0, 0)
    def purple(self):       self.set(200, 0, 255)

# ── Buzzer ───────────────────────────────────
class Buzzer:
    def __init__(self): self._p = Pin(C.BUZZER_PIN, Pin.OUT)
    def beep(self, ms=80, n=1):
        for _ in range(n):
            self._p.value(1); utime.sleep_ms(ms)
            self._p.value(0)
            if n > 1: utime.sleep_ms(50)
    def off(self): self._p.value(0)

# ── OLED SSD1306 (I2C, built-in driver) ──────
# Minimal inline driver — no external lib needed.
class OLED:
    W, H = 128, 64
    _FONT = {
        ' ':[0,0,0,0,0],'!':[0,0,95,0,0],'"':[0,7,0,7,0],'#':[20,127,20,127,20],
        '$':[36,42,127,42,18],'%':[35,19,8,100,98],'&':[54,73,85,34,80],
        "'":[0,5,3,0,0],'(':[0,28,34,65,0],')':[0,65,34,28,0],
        '*':[20,8,62,8,20],'+':[8,8,62,8,8],',':[0,80,48,0,0],
        '-':[8,8,8,8,8],'.':[0,96,96,0,0],'/':[32,16,8,4,2],
        '0':[62,81,73,69,62],'1':[0,66,127,64,0],'2':[66,97,81,73,70],
        '3':[33,65,69,75,49],'4':[24,20,18,127,16],'5':[39,69,69,69,57],
        '6':[60,74,73,73,48],'7':[1,113,9,5,3],'8':[54,73,73,73,54],
        '9':[6,73,73,41,30],':':[0,54,54,0,0],';':[0,86,54,0,0],
        '<':[8,20,34,65,0],'=':[20,20,20,20,20],'>':[0,65,34,20,8],
        '?':[2,1,81,9,6],'@':[62,65,93,89,78],
        'A':[124,18,17,18,124],'B':[127,73,73,73,54],'C':[62,65,65,65,34],
        'D':[127,65,65,34,28],'E':[127,73,73,73,65],'F':[127,9,9,9,1],
        'G':[62,65,73,73,122],'H':[127,8,8,8,127],'I':[0,65,127,65,0],
        'J':[32,64,65,63,1],'K':[127,8,20,34,65],'L':[127,64,64,64,64],
        'M':[127,2,28,2,127],'N':[127,4,8,16,127],'O':[62,65,65,65,62],
        'P':[127,9,9,9,6],'Q':[62,65,81,33,94],'R':[127,9,25,41,70],
        'S':[38,73,73,73,50],'T':[1,1,127,1,1],'U':[63,64,64,64,63],
        'V':[31,32,64,32,31],'W':[63,64,56,64,63],'X':[99,20,8,20,99],
        'Y':[7,8,120,8,7],'Z':[97,81,73,69,67],
        '[':[0,127,65,65,0],'\\':[2,4,8,16,32],']':[0,65,65,127,0],
        '^':[4,2,1,2,4],'_':[64,64,64,64,64],'`':[0,1,2,4,0],
        'a':[32,84,84,84,120],'b':[127,72,68,68,56],'c':[56,68,68,68,32],
        'd':[56,68,68,72,127],'e':[56,84,84,84,24],'f':[8,126,9,1,2],
        'g':[12,82,82,82,62],'h':[127,8,4,4,120],'i':[0,68,125,64,0],
        'j':[32,64,68,61,0],'k':[127,16,40,68,0],'l':[0,65,127,64,0],
        'm':[124,4,24,4,120],'n':[124,8,4,4,120],'o':[56,68,68,68,56],
        'p':[124,20,20,20,8],'q':[8,20,20,20,124],'r':[124,8,4,4,8],
        's':[72,84,84,84,36],'t':[4,63,68,64,32],'u':[60,64,64,32,124],
        'v':[28,32,64,32,28],'w':[60,64,48,64,60],'x':[68,40,16,40,68],
        'y':[12,80,80,80,60],'z':[68,100,84,76,68],
        '{':[0,8,54,65,0],'|':[0,0,127,0,0],'}':[0,65,54,8,0],'~':[16,8,8,16,8],
    }

    def __init__(self):
        self._i2c = I2C(1, sda=Pin(C.OLED_SDA), scl=Pin(C.OLED_SCL), freq=C.OLED_FREQ)
        self.buf  = bytearray(self.W * self.H // 8)
        self.ok   = False
        try:
            self._cmd(0xAE,0x20,0x00,0x40,0xA1,0xA8,0x3F,0xC8,0xD3,0x00,
                      0xDA,0x12,0xD5,0x80,0xD9,0xF1,0xDB,0x30,0x81,0xFF,
                      0xA4,0xA6,0x8D,0x14,0xAF)
            self.ok = True
        except: pass

    def _cmd(self, *cs):
        for c in cs: self._i2c.writeto(C.OLED_ADDR, bytes([0x00, c]))

    def show(self):
        if not self.ok: return
        self._cmd(0x21,0,self.W-1,0x22,0,self.H//8-1)
        self._i2c.writeto(C.OLED_ADDR, b'\x40' + self.buf)

    def fill(self, c=0):
        v = 0xFF if c else 0x00
        self.buf = bytearray([v]*len(self.buf))

    def pixel(self, x, y, c=1):
        if 0<=x<self.W and 0<=y<self.H:
            i = x + (y//8)*self.W
            if c: self.buf[i] |=  (1<<(y&7))
            else: self.buf[i] &= ~(1<<(y&7))

    def hline(self,x,y,w,c=1):
        for i in range(w): self.pixel(x+i,y,c)

    def vline(self,x,y,h,c=1):
        for i in range(h): self.pixel(x,y+i,c)

    def rect(self,x,y,w,h,c=1):
        self.hline(x,y,w,c);self.hline(x,y+h-1,w,c)
        self.vline(x,y,h,c);self.vline(x+w-1,y,h,c)

    def fill_rect(self,x,y,w,h,c=1):
        for i in range(h): self.hline(x,y+i,w,c)

    def text(self, s, x, y, c=1):
        for ch in s:
            for ci, col in enumerate(self._FONT.get(ch, self._FONT[' '])):
                for ri in range(8):
                    if col & (1<<ri): self.pixel(x+ci, y+ri, c)
            x += 6
