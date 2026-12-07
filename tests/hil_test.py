#!/usr/bin/env python3
"""Hardware-in-the-loop-Test der Motor-Firmware. Der Motor dreht sich während des Tests.

Aufbau: Nucleo per USB mit geflashter Firmware, Motor angeschlossen, 5 V an Vin.
Start:  python3 tests/hil_test.py          (OpenOCD aus PATH oder OPENOCD="<Programm> -s <Skripte>")

Der Test nutzt nur die äußeren Schnittstellen der Firmware und liest keine Variablen:
  Eingänge: Taste des Dreh-Drückstellers (PC8), Drehung (Zähler von TIM4), Taste B1 (EXTI13),
            Fault-Leitung des Treibers (PB4)
  Ausgänge: die sechs Ansteuersignale UH/VH/WH (PA8-PA10) und UL/VL/WL (PB13, PB14, PB1)
            und die Spannung, die der drehende Rotor in U/V/W induziert (BEMF-Teiler an PC3, PB0, PA7)
Freie Timer, ADC2 und DMA zeichnen die Ausgänge auf. Der Test richtet sie über den Debugger ein,
die Firmware enthält also keinen Testcode.
"""
import os
import shlex
import socket
import subprocess
import time
import unittest

# Vorgaben der Firmware
POLE_PAIRS = 7
TIMER_HZ = 84e6
STEP_S = 5e-3                                  # 200 Schritte pro Sekunde
RPM = 60 / (6 * POLE_PAIRS * STEP_S)           # 286 U/min
ALIGN_S = 0.2
RAMP_S = 2.5                                   # Schrittzeit von 50 ms bis 5 ms, je Schritt 0,5 ms kürzer
DUTY = 0.45
SPEED_STEP_RPM = 20                            # eine Raste des Encoders
COUNTS_PER_DETENT = 4                          # Zählschritte von TIM4 je Raste
COAST_S = 1.0                                  # Wartezeit vor dem Anlauf in die andere Richtung
STEPS = [(0, 1), (0, 2), (1, 2), (1, 0), (2, 0), (2, 1)]   # (PWM-Phase, Low-Phase), 0 = U, 1 = V, 2 = W


# Gemessen an diesem Motor: Der auslaufende Rotor induziert 1 ADC-Wert je U/min zwischen zwei Phasen
BEMF_PER_RPM = 1.0

RCC_AHB1ENR, RCC_APB1ENR, RCC_APB2ENR = 0x40023830, 0x40023840, 0x40023844
GPIOA, GPIOB, GPIOC = 0x40020000, 0x40020400, 0x40020800
MODER, IDR = 0x00, 0x10
TIM3, TIM8 = 0x40000400, 0x40010400
CR1, CR2, DIER, EGR, ARR = 0x00, 0x04, 0x0C, 0x14, 0x2C
ADC2, ADC_CCR, DMA2 = 0x40012100, 0x40012304, 0x40026400
EXTI_SWIER = 0x40013C10
TIM4_CNT = 0x40000824                          # Zähler des Encoders
BUFFER = 0x20010000                            # RAM zwischen Heap und Stack, von der Firmware nicht genutzt
ADC_RATE = 10000                               # Abtastungen pro Sekunde der Phasenspannungen
ONE_HOT = {1: 0, 2: 1, 4: 2}


class Target:
    """Speicherzugriff über den Tcl-Port von OpenOCD, auch während die CPU läuft."""

    def __init__(self):
        self.openocd = subprocess.Popen(shlex.split(os.environ.get("OPENOCD", "openocd")) + ["-f", "board/st_nucleo_f4.cfg"],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                self.sock = socket.create_connection(("127.0.0.1", 6666))
                return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("OpenOCD did not start")

    def close(self):
        self.cmd("reset run")                           # Firmware im Startzustand, Motor aus
        self.openocd.terminate()

    def cmd(self, text):
        self.sock.sendall(text.encode() + b"\x1a")
        reply = b""
        while not reply.endswith(b"\x1a"):
            reply += self.sock.recv(65536)
        return reply[:-1].decode()

    def read(self, addr, width=32, count=1):
        values = [int(v, 16) for v in self.cmd(f"read_memory {addr:#x} {width} {count}").split()]
        return values if count > 1 else values[0]

    def write(self, addr, value):
        self.cmd(f"write_memory {addr:#x} 32 {{{value:#x}}}")

    def set_bits(self, addr, bits):
        self.write(addr, self.read(addr) | bits)

    def dma_start(self, dma, stream, channel, source, dest, count):
        """Einmaliger DMA-Stream, der 16-Bit-Werte aus einem Peripherieregister ins RAM kopiert."""
        base = dma + 0x10 + 0x18 * stream
        self.write(base, 0)
        self.write(dma + (0x08 if stream < 4 else 0x0C), 0x3D << (0, 6, 16, 22)[stream % 4])   # Flags löschen
        self.write(base + 0x08, source)
        self.write(base + 0x0C, dest)
        self.write(base + 0x04, count)
        self.write(base, channel << 25 | 1 << 13 | 1 << 11 | 1 << 10 | 1)

    def dma_wait(self, dma, stream):
        for _ in range(200):
            if not self.read(dma + 0x14 + 0x18 * stream):
                return
            time.sleep(0.01)
        raise RuntimeError("the DMA record did not finish")


t = None


# ---- Eingänge -----------------------------------------------------------------------------------

def reset():
    """Startet die Firmware neu und schaltet ein, was die Aufzeichnungen brauchen."""
    t.cmd("reset run")
    time.sleep(1.5)
    t.set_bits(RCC_AHB1ENR, 1 << 22)                    # DMA2
    t.set_bits(RCC_APB1ENR, 1 << 1)                     # TIM3
    t.set_bits(RCC_APB2ENR, 1 << 1 | 1 << 9)            # TIM8, ADC2
    t.write(ADC_CCR, 1 << 16)                           # ADC-Takt 84 MHz / 4
    t.set_bits(GPIOA + MODER, 3 << 14)                  # PA7, PB0, PC3 analog
    t.set_bits(GPIOB + MODER, 3 << 0)
    t.set_bits(GPIOC + MODER, 3 << 6 | 1 << 18)         # PC9 als Ausgang Low schaltet die BEMF-Teiler ein


def press():
    """PC8 als Ausgang zieht die Tastenleitung auf Low."""
    t.set_bits(GPIOC + MODER, 1 << 16)


def release():
    t.write(GPIOC + MODER, t.read(GPIOC + MODER) & ~(3 << 16))


def click():
    """Kurzer Druck, wirkt beim Loslassen: Motor starten oder stoppen."""
    press()
    time.sleep(0.1)
    release()
    time.sleep(0.15)


def long_press():
    """Druck über 0,7 s wählt die nächste Einstellung: Drehzahl, Richtung, Leistung."""
    press()
    time.sleep(1.0)
    release()
    time.sleep(0.15)


def rotate(detents):
    """Verstellt den Encoder-Zähler wie ein Drehen am Knopf. Die Firmware fragt ihn alle 5 ms ab."""
    t.write(TIM4_CNT, (t.read(TIM4_CNT) + detents * COUNTS_PER_DETENT) & 0xFFFF)
    time.sleep(0.05)


def start():
    """Ein Klick startet den Motor. Wartet bis zum Ende der Rampe."""
    click()
    time.sleep(ALIGN_S + RAMP_S + 1)
    assert set(record_signals(0.02)[0]) != {(0, 0)}, "the motor did not start"


def emergency_stop():
    t.write(EXTI_SWIER, 1 << 13)


def driver_fault():
    """PB4 als Ausgang zieht die EN/FAULT-Leitung 50 ms auf Low, wie der Treiber bei Überstrom."""
    moder = t.read(GPIOB + MODER)
    t.write(GPIOB + MODER, moder & ~(3 << 8) | 1 << 8)
    time.sleep(0.05)
    t.write(GPIOB + MODER, moder)


def crash():
    """Die CPU springt an eine Adresse ohne Speicher. Die Firmware landet im HardFault-Handler."""
    t.cmd("halt; reg pc 0x30000000; resume")


# ---- Ausgänge ----------------------------------------------------------------------------------

def record_ports(ports, ticks, count, start=None):
    """Tastet die Eingangsregister von bis zu drei GPIO-Ports alle `ticks` Timertakte mit TIM8 und DMA2 ab
    (nur DMA2 erreicht die GPIO-Register). Gibt je Port eine Liste der Registerwerte zurück.
    start: Tcl-Befehl, der TIM8 startet, sonst sofort."""
    t.write(TIM8 + CR1, 0)
    t.write(TIM8 + DIER, 0)
    t.write(TIM8 + ARR, ticks - 1)
    t.write(TIM8 + EGR, 1)
    for i, port in enumerate(ports):                    # Streams 1 bis 3: TIM8 Update, Compare 1, Compare 2
        t.dma_start(DMA2, 1 + i, 7, port + IDR, BUFFER + 2 * count * i, count)
    t.write(TIM8 + DIER, 7 << 8)
    t.cmd(start or f"write_memory {TIM8 + CR1:#x} 32 {{1}}")
    time.sleep(ticks * count / TIMER_HZ)
    for i in range(len(ports)):
        t.dma_wait(DMA2, 1 + i)
    t.write(TIM8 + CR1, 0)
    raw = []
    for i in range(0, len(ports) * count, 4000):
        raw += t.read(BUFFER + 2 * i, 16, min(4000, len(ports) * count - i))
    return [raw[i * count:(i + 1) * count] for i in range(len(ports))]


def record_signals(seconds, count=8000):
    """Tastet die sechs Ansteuersignale ab.
    Gibt [(High-Sides, Low-Sides)] als Bits U, V, W und die Zeit zwischen zwei Abtastungen zurück."""
    ticks = round(TIMER_HZ * seconds / count)
    while any(ticks % prime == 0 for prime in (2, 3, 5, 7)):   # kein gemeinsamer Teiler mit der PWM-Periode (4200 Takte),
        ticks += 1                                             # damit die Abtastung nicht an der PWM einrastet
    porta, portb = record_ports((GPIOA, GPIOB), ticks, count)
    samples = [(a >> 8 & 7, b >> 13 & 1 | (b >> 14 & 1) << 1 | (b >> 1 & 1) << 2) for a, b in zip(porta, portb)]
    return samples, ticks / TIMER_HZ


def read_field(expected_rpm):
    """Gibt (Richtung, Drehzahl, Tastgrad) des Drehfelds aus 2,5 elektrischen Umdrehungen der Ansteuersignale zurück."""
    samples, sample_time = record_signals(2.5 * 60 / (expected_rpm * POLE_PAIRS))
    steps, edges, pwm, low = [], {}, None, None
    for i, (high, lows) in enumerate(samples):
        assert high in (0, 1, 2, 4) and lows in ONE_HOT, f"no valid step: high sides {high:03b}, low sides {lows:03b}"
        assert high & lows == 0, "high side and low side of one phase are on together"
        if high:
            pwm = ONE_HOT[high]
        if ONE_HOT[lows] != low:
            low = ONE_HOT[lows]
            edges.setdefault(low, []).append(i)
        if pwm is not None and (not steps or steps[-1] != (pwm, low)):
            steps.append((pwm, low))
    moves = {(STEPS.index(b) - STEPS.index(a)) % 6 for a, b in zip(steps, steps[1:])}
    assert len(steps) > 6 and moves in ({1}, {5}), f"steps are not in the order of the commutation table: {steps}"
    # eine elektrische Umdrehung liegt zwischen zwei Einschaltflanken derselben Low-Side (Abtastung 0 ist keine Flanke)
    turns = [(e[-1] - e[0]) / (len(e) - 1) for e in (e[1:] if e[0] == 0 else e for e in edges.values()) if len(e) > 1]
    period = sum(turns) / len(turns) * sample_time
    duty = sum(1 for high, _ in samples if high) / len(samples)
    return (1 if moves == {1} else -1), 60 / (period * POLE_PAIRS), duty


def record_phases(trigger_emergency_stop, count=1000):
    """Tastet die Phasenspannungen U, V, W mit ADC2, TIM3 und DMA2 ab. Gibt [(u, v, w)] in ADC-Werten zurück."""
    t.write(TIM3 + CR1, 0)
    t.write(TIM3 + 0x28, 83)                            # Vorteiler: 1 MHz
    t.write(TIM3 + ARR, 1000000 // ADC_RATE - 1)
    t.write(TIM3 + EGR, 1)
    t.write(TIM3 + CR2, 2 << 4)                         # Update startet den ADC
    t.dma_start(DMA2, 2, 1, ADC2 + 0x4C, BUFFER, 3 * count)
    t.write(ADC2 + 0x08, 0)
    t.write(ADC2 + 0x00, 0)
    t.write(ADC2 + 0x04, 1 << 8)                        # Scan-Modus
    t.write(ADC2 + 0x0C, 2 << 9)                        # 28 Takte Abtastzeit für Kanal 13, 8 und 7
    t.write(ADC2 + 0x10, 2 << 21 | 2 << 24)
    t.write(ADC2 + 0x2C, 2 << 20)                       # Reihenfolge: U (IN13), V (IN8), W (IN7)
    t.write(ADC2 + 0x34, 13 | 8 << 5 | 7 << 10)
    t.write(ADC2 + 0x08, 1 | 1 << 8 | 8 << 24 | 1 << 28)
    if trigger_emergency_stop:                          # beide Schreibzugriffe in einem Befehl: Aufzeichnung startet 1 ms nach dem Stopp
        t.cmd(f"write_memory {EXTI_SWIER:#x} 32 {{0x2000}}; write_memory {TIM3 + CR1:#x} 32 {{1}}")
    else:
        t.write(TIM3 + CR1, 1)
    time.sleep(count / ADC_RATE)
    t.dma_wait(DMA2, 2)
    t.write(TIM3 + CR1, 0)
    raw = t.read(BUFFER, 16, 3 * count)
    return [tuple(raw[i:i + 3]) for i in range(0, 3 * count, 3)]


def read_rotor(field_rpm):
    """Schaltet die Ausgänge per Notaus ab und misst den auslaufenden Rotor.
    Gibt (Richtung, Drehzahl) zurück. Die Drehzahl ist erst ab etwa 300 U/min genau."""
    samples = record_phases(trigger_emergency_stop=True)
    half_turn = int(ADC_RATE * 60 / (field_rpm * POLE_PAIRS) / 2)
    peak = max(max(s) - min(s) for s in samples[:half_turn])
    # die Phase mit der höchsten Spannung wechselt in der Reihenfolge U, V, W, wenn der Rotor wie die Tabelle dreht
    order = []
    for s in samples:
        top = s.index(max(s))
        if max(s) > peak / 3 and (not order or s[top] > s[order[-1]] + peak / 10):
            order.append(top)
    order = order[:3]                                   # danach kann der Rotor beim Auslaufen zurückpendeln
    moves = {(b - a) % 3 for a, b in zip(order, order[1:])}
    return (1 if moves == {1} else -1 if moves == {2} else 0), peak / BEMF_PER_RPM


# ---- Tests ------------------------------------------------------------------------------------

class MotorTest(unittest.TestCase):
    def setUp(self):
        reset()

    def tearDown(self):
        emergency_stop()

    def assert_field(self, rpm=RPM, direction=1):
        measured_direction, measured_rpm, duty = read_field(rpm)
        self.assertEqual(measured_direction, direction, "direction of the field")
        self.assertAlmostEqual(measured_rpm, rpm, delta=rpm * 0.01, msg="speed of the field")
        self.assertAlmostEqual(duty, DUTY, delta=0.03, msg="duty cycle")

    def assert_rotor_follows(self):
        supply = max(max(s) for s in record_phases(trigger_emergency_stop=False))
        self.assertGreater(supply, 500, "no voltage at the driven phases: is Vin connected?")
        direction, rpm = read_rotor(RPM)
        self.assertEqual(direction, 1, "direction of the rotor")
        # Unter etwa 300 U/min ist die Drehzahl aus der Auslaufspannung nur grob (siehe read_rotor).
        # Die Prüfung unterscheidet nur folgenden von stehendem Rotor (etwa 0), die genaue Drehzahl prüft assert_field.
        self.assertAlmostEqual(rpm, RPM, delta=RPM * 0.5, msg="speed of the rotor")

    def assert_outputs_off(self):
        self.assertEqual(set(record_signals(0.05)[0]), {(0, 0)}, "control signals")

    def assert_rotor_stands(self):
        samples = record_phases(trigger_emergency_stop=False)
        self.assertLess(max(max(s) - min(s) for s in samples), 100, "voltage induced by the rotor")

    def test_outputs_are_off_after_reset(self):
        self.assert_outputs_off()

    def test_button_aligns_then_runs_the_field(self):
        press()
        time.sleep(0.1)
        release()                                # der Start passiert beim Loslassen
        time.sleep(0.05)                         # die Aufzeichnung liegt im Ausrichten
        self.assertEqual(set(record_signals(0.05)[0]), {(0b000, 0b010), (0b001, 0b010)}, "U gets the PWM, V is low")
        time.sleep(ALIGN_S + RAMP_S + 1)
        self.assert_field()
        self.assert_rotor_follows()

    def test_button_stops_the_running_motor(self):
        start()
        click()
        time.sleep(0.5)
        self.assert_outputs_off()
        self.assert_rotor_stands()

    def test_emergency_stop_holds_until_the_button_starts_again(self):
        start()
        emergency_stop()
        self.assert_outputs_off()
        time.sleep(1)
        self.assert_outputs_off()
        start()
        self.assert_field()

    def test_driver_fault_switches_off_and_holds(self):
        start()
        driver_fault()
        self.assert_outputs_off()
        time.sleep(1)
        self.assert_outputs_off()                # bleibt aus, obwohl die Leitung wieder High ist

    def test_firmware_crash_switches_off(self):
        start()
        crash()
        self.assert_outputs_off()

    def test_turning_changes_the_speed(self):
        start()
        rotate(1)                                # nach dem Reset ist die Drehzahl gewählt
        time.sleep(0.5)                          # die Rampe braucht ein paar Schritte
        step_s = int(60e6 / (6 * POLE_PAIRS * (RPM + SPEED_STEP_RPM))) / 1e6   # Schrittzeit in ganzen µs, wie in der Firmware
        self.assert_field(rpm=60 / (6 * POLE_PAIRS * step_s))

    def test_reversal_restarts_the_other_way(self):
        start()
        long_press()                             # Drehrichtung wählen
        rotate(1)
        time.sleep(COAST_S + ALIGN_S + RAMP_S + 1)
        self.assert_field(direction=-1)


if __name__ == "__main__":
    t = Target()
    try:
        unittest.main(verbosity=2)
    finally:
        t.close()
