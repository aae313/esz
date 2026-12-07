#!/usr/bin/env python3
"""Logic analyzer for the control signals, built from the debugger. The motor turns during the measurement.

Setup and OpenOCD as for hil_test.py.
Run:   python3 tests/logic_analyzer.py

A free timer (TIM8) and DMA of the board sample the GPIO input registers, see record_ports() in hil_test.py.
The script operates the firmware like a user, prints the measured times and writes the pictures
to docs/messungen/. All times are measured against the clock of the board itself.
"""
import math
import os
import statistics

import hil_test as hil
from hil_test import GPIOA, GPIOB, GPIOC, MODER, TIM8, CR1, TIMER_HZ, POLE_PAIRS, RPM, STEP_S, DUTY

PINS = {"UH": (GPIOA, 8), "UL": (GPIOB, 13), "VH": (GPIOA, 9), "VL": (GPIOB, 14), "WH": (GPIOA, 10), "WL": (GPIOB, 1),
        "ISR": (GPIOA, 5), "B1": (GPIOC, 13)}
SIX = ["UH", "UL", "VH", "VL", "WH", "WL"]
PWM_TICKS = 4200
FAST = 21                                      # timer ticks per sample for the details: 4 MHz, 200 samples per PWM period
TIM8_SMCR = TIM8 + 0x08
AT_ONCE = f"write_memory {TIM8 + CR1:#x} 32 {{1}}"
AT_STEP = f"write_memory {TIM8_SMCR:#x} 32 {{0x16}}"   # trigger mode: the TRGO of TIM2 (a step) starts TIM8
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "messungen")
COLORS = {"U": "#2a78d6", "V": "#eb6834", "W": "#1baf7a"}


def capture(names, ticks, count, start=AT_STEP):
    """Returns {name: [0 or 1 per sample]}. Sample 0 lies `ticks` after the start."""
    ports = sorted({PINS[n][0] for n in names})
    raw = dict(zip(ports, hil.record_ports(ports, ticks, count, start)))
    hil.t.write(TIM8_SMCR, 0)
    return {n: [value >> PINS[n][1] & 1 for value in raw[PINS[n][0]]] for n in names}


def edges(samples, to):
    return [i for i in range(1, len(samples)) if samples[i] == to != samples[i - 1]]


def decode_steps(sig):
    """Returns [(first sample, step 1 to 6)] like the table in docs/Motoransteuerung.md."""
    steps, pwm = [], None
    for i in range(len(sig["UH"])):
        high = [p for p in range(3) if sig[SIX[2 * p]][i]]
        low = [p for p in range(3) if sig[SIX[2 * p + 1]][i]]
        if high:
            pwm = high[0]
        if pwm is not None and low:
            step = hil.STEPS.index((pwm, low[0])) + 1
            if not steps or steps[-1][1] != step:
                steps.append((i, step))
    return steps


def step_times(sig, sample_time):
    """A low side switches on every second step. Without PWM its edges show the step time exactly."""
    on = sorted(i for n in ("UL", "VL", "WL") for i in edges(sig[n], 1))
    return [(b - a) / 2 * sample_time for a, b in zip(on, on[1:])]


def pwm_periods(sig):
    """Returns [(samples per period, duty cycle)] of all complete PWM periods."""
    periods = []
    for n in ("UH", "VH", "WH"):
        on = edges(sig[n], 1)
        periods += [(b - a, sum(sig[n][a:b]) / (b - a)) for a, b in zip(on, on[1:])]
    return periods


# ---- pictures ---------------------------------------------------------------------------------

def de(value, digits):
    return f"{value:.{digits}f}".replace(".", ",")


def draw(name, title, subtitle, sig, sample_time, first=0, last=None, zero=None, steps=()):
    """Writes one lane per signal as SVG. Shows the samples first to last, the time axis has its 0 at sample `zero`."""
    last = last or len(sig[next(iter(sig))])
    zero = first if zero is None else zero
    width, left, lane, top = 960, 56, 30, 76 if steps else 58
    bottom = top + lane * len(sig)
    dx = (width - left - 20) / (last - first)

    def x(i):
        return left + (i - first) * dx

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {bottom + 44}" font-family="system-ui, -apple-system, \'Segoe UI\', sans-serif" font-size="12">',
           f'<rect width="{width}" height="{bottom + 44}" fill="#fcfcfb"/>',
           f'<text x="16" y="24" font-size="15" font-weight="600" fill="#0b0b0b">{title}</text>',
           f'<text x="16" y="42" fill="#52514e">{subtitle}</text>']

    span = (last - first) * sample_time
    unit, per_unit = ("ms", 1e-3) if span >= 2e-3 else ("µs", 1e-6)
    tick = 10 ** math.floor(math.log10(span / per_unit / 8))
    tick *= next(m for m in (1, 2, 5, 10) if m * tick >= span / per_unit / 8)
    for k in range(math.ceil((first - zero) * sample_time / per_unit / tick), int((last - zero) * sample_time / per_unit / tick) + 1):
        tx = x(zero + k * tick * per_unit / sample_time)
        label = f"{k * tick:g}".replace(".", ",")
        # with step borders in the picture the time axis gets only tick marks
        out.append(f'<path d="M{tx:.1f} {bottom if steps else top}V{bottom + 5}" stroke="{"#b5b4ad" if steps or k == 0 and zero != first else "#eceae5"}"/>')
        out.append(f'<text x="{tx:.1f}" y="{bottom + 20}" text-anchor="middle" fill="#52514e">{label}</text>')
    out.append(f'<text x="{width - 20}" y="{bottom + 37}" text-anchor="end" fill="#52514e">Zeit in {unit}</text>')

    for (a, step), (b, _) in zip(steps, list(steps[1:]) + [(last, 0)]):
        a, b = max(a, first), min(b, last)
        if a > first:
            out.append(f'<path d="M{x(a):.1f} {top - 16}V{bottom}" stroke="#b5b4ad"/>')
        if (b - a) * dx > 24:
            out.append(f'<text x="{x((a + b) / 2):.1f}" y="{top - 6}" text-anchor="middle" fill="#52514e">S{step}</text>')

    for row, (n, samples) in enumerate(sig.items()):
        y = [top + row * lane + 24, top + row * lane + 7]          # low and high
        path = f"M{left} {y[samples[first]]}"
        for i in range(first + 1, last):
            if samples[i] != samples[i - 1]:
                path += f"H{x(i):.1f}V{y[samples[i]]}"
        path, color = path + f"H{x(last):.1f}", COLORS.get(n[0], "#52514e")
        out.append(f'<path d="{path}V{y[0]}H{left}Z" fill="{color}" fill-opacity="0.15"/>')       # a wash marks the high level
        out.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="1.5" stroke-linejoin="round"/>')
        out.append(f'<text x="{left - 10}" y="{y[0] - 4}" text-anchor="end" font-weight="600" fill="#0b0b0b">{n}</text>')

    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name + ".svg"), "w") as f:
        f.write("\n".join(out) + "\n</svg>\n")


# ---- measurements -----------------------------------------------------------------------------

def measure_pattern():
    """1.25 electrical turns from a step on."""
    ticks = round(TIMER_HZ * 1.25 * 6 * STEP_S / 8000)
    sig = capture(SIX, ticks, 8000)
    steps = decode_steps(sig)
    order = " → ".join(f"S{step}" for _, step in steps)
    print(f"Schaltmuster bei {RPM:.0f} U/min: {order}")
    draw("schaltmuster", f"Schaltmuster, {RPM:.0f} U/min",
         f"Schrittfolge {order}. Abtastzeit {de(ticks / TIMER_HZ * 1e6, 1)} µs. Die PWM (Periode 50 µs) erscheint in diesem Maßstab als Fläche.",
         sig, ticks / TIMER_HZ, steps=steps)


def measure_times():
    """Step time from 3.5 electrical turns, PWM from the first millisecond after a step."""
    ticks = round(TIMER_HZ * 3.5 * 6 * STEP_S / 8000)
    times = step_times(capture(SIX, ticks, 8000, AT_ONCE), ticks / TIMER_HZ)
    sig = capture(SIX, FAST, 4000)
    periods = pwm_periods(sig)
    period = [p * FAST / TIMER_HZ * 1e6 for p, _ in periods]
    duty = statistics.mean(d for _, d in periods) * 100
    print(f"T_step {de(statistics.mean(times) * 1e3, 3)} ms ({de(min(times) * 1e3, 3)} bis {de(max(times) * 1e3, 3)}, "
          f"Soll {de(STEP_S * 1e3, 3)}, Auflösung {de(ticks / TIMER_HZ * 1e6 / 2, 1)} µs), "
          f"PWM-Periode {de(min(period), 2)} bis {de(max(period), 2)} µs, "
          f"Tastgrad {de(duty, 1)} % (Soll {de(DUTY * 100, 1)} %), {len(periods)} Perioden")
    draw("pwm", f"PWM am High-Side-Signal, {RPM:.0f} U/min",
         f"Periode {de(statistics.mean(period), 2)} µs, Tastgrad {de(duty, 1)} %. Abtastzeit 0,25 µs.", sig, FAST / TIMER_HZ, last=1200)


def measure_isr():
    """20 records of 5.5 ms from a step on. Each contains the next step with its ISR."""
    ticks = 2 * FAST
    widths, delays, picture = [], [], None
    for _ in range(20):
        sig = capture(SIX + ["ISR"], ticks, 11000)
        switch = sorted(i for n in ("UL", "VL", "WL") for i in edges(sig[n], 1))
        for start in edges(sig["ISR"], 1):
            end = next((i for i in edges(sig["ISR"], 0) if i > start), None)
            if end:
                widths.append((end - start) * ticks / TIMER_HZ * 1e6)
            for i in switch:                       # the step is only exactly visible if a low side switches
                if 0 <= start - i < 200:
                    delays.append((start - i) * ticks / TIMER_HZ * 1e6)
                    if end:
                        picture = picture or (sig, i, delays[-1], widths[-1])
    print(f"Schritt-ISR: Laufzeit {de(min(widths), 1)} bis {de(max(widths), 1)} µs ({len(widths)} Aufrufe), "
          f"Start {de(min(delays), 1)} bis {de(max(delays), 1)} µs nach dem Schrittwechsel ({len(delays)} Aufrufe)")
    sig, i, delay, width = picture
    draw("schritt-isr", f"Schrittwechsel und Schritt-ISR, {RPM:.0f} U/min",
         f"Die Signale wechseln bei 0. Die ISR (Mess-Pin PA5) startet {de(delay, 1)} µs später und läuft {de(width, 1)} µs. Abtastzeit 0,5 µs.",
         sig, ticks / TIMER_HZ, i - 40, i + 80, zero=i)


def measure_emergency_stop():
    """The debugger pulls the line of button B1 low like a press, in the same command that starts the record."""
    ticks = 84
    moder = hil.t.read(GPIOC + MODER)
    sig = capture(SIX + ["B1"], ticks, 6000, f"{AT_ONCE}; write_memory {GPIOC + MODER:#x} 32 {{{moder | 1 << 26:#x}}}")
    hil.t.write(GPIOC + MODER, moder)
    press = edges(sig["B1"], 0)[0]
    off = max(i for n in SIX for i in range(len(sig[n])) if sig[n][i]) + 1
    low_side = max(i for n in ("UL", "VL", "WL") for i in range(len(sig[n])) if sig[n][i]) + 1
    delay = (low_side - press) * ticks / TIMER_HZ * 1e6
    print(f"Notaus: Low-Side aus {de(delay, 0)} µs nach der Flanke von B1 (Auflösung 1 µs), "
          f"letztes Signal aus nach {de((off - press) * ticks / TIMER_HZ * 1e6, 0)} µs, "
          f"danach {de((len(sig['B1']) - off) * ticks / TIMER_HZ * 1e3, 1)} ms lang alle Signale aus")
    draw("notaus", f"Notaus, {RPM:.0f} U/min",
         f"B1 fällt bei 0. Alle sechs Signale sind {de(delay, 0)} µs später aus. Abtastzeit 1 µs.",
         {"B1": sig["B1"], **{n: sig[n] for n in SIX}}, ticks / TIMER_HZ, press - 250, press + 250, zero=press)


if __name__ == "__main__":
    hil.t = hil.Target()
    try:
        hil.reset()
        hil.start()
        measure_pattern()
        measure_times()
        measure_isr()
        measure_emergency_stop()
    finally:
        hil.t.close()
