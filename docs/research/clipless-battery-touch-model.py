#!/usr/bin/env python3
"""Numeric model behind docs/research/clipless-battery-touch.md.

CVD (charge-sharing) reading on an ATmega328P key pin that sits at Vcc through a
fixed external pull-up. Two-node RC simulation of the sampling window:

    Vcc --[Rpu]--+-- Cext (pin + header + clip lead + nail + lemon [+ touch])
                 |
               [Radc]  (datasheet Fig. 24-8: 1..100 kOhm)
                 |
                Csh = 14 pF (datasheet Fig. 24-8), pre-discharged via MUX=1111 (0 V)

The S/H holds 1.5 ADC clocks after ADSC (datasheet Table 24-1) plus the code
overhead between the ADMUX write and ADSC. Reading = 1023 * Vs / Vcc (AVcc ref).

Run:  python3 -I clipless-battery-touch-model.py          (prints the tables)
      python3 -I clipless-battery-touch-model.py --selftest  (exit 0 = model sane)
"""
import math
import sys

VCC = 5.0
CSH = 14e-12
F_CPU = 16e6


def series(a, b):
    if a == math.inf:
        return b
    if b == math.inf:
        return a
    return a * b / (a + b)


def cvd_reading(cext, rpu=1e6, radc=10e3, presc=32, overhead_s=0.4e-6,
                v_start=VCC, steps=4000):
    """ADC code after charge sharing + recharge during the sampling window."""
    t_s = 1.5 * presc / F_CPU + overhead_s
    dt = t_s / steps
    vx, vs = v_start, 0.0
    for _ in range(steps):
        i_pu = (VCC - vx) / rpu
        i_sh = (vx - vs) / radc
        vx += (i_pu - i_sh) / cext * dt
        vs += i_sh / CSH * dt
    return 1023.0 * vs / VCC


def ideal(cext):
    return 1023.0 * cext / (cext + CSH)


def touch_delta_c(cg, ch=150e-12, c_direct=0.0):
    """Capacitance a galvanic touch adds: body-to-earth Ch in series with the
    device's ground-to-earth Cg (AN2934 Eq. 1-1 with Ct -> infinite, because the
    finger is ON the conductor), plus any direct body-to-device-GND coupling."""
    return series(ch, cg) + c_direct


def main():
    print("== Reading vs external capacitance, by prescaler (Rpu = 1 MOhm, Radc = 10 k) ==")
    print("Cext pF | ideal | /16 (1.5us) | /32 (3us) | /64 (6us) | /128 (12us)")
    for c in (10, 20, 30, 40, 60, 100, 200):
        ce = c * 1e-12
        row = [ideal(ce)] + [cvd_reading(ce, presc=p) for p in (16, 32, 64, 128)]
        print(f"{c:6d}  | " + " | ".join(f"{v:6.0f}" for v in row))

    print()
    print("== Worst-case Radc = 100 k (incomplete sharing at fast clocks) ==")
    for c in (20, 30, 40):
        ce = c * 1e-12
        row = [cvd_reading(ce, presc=p, radc=100e3) for p in (16, 32, 64, 128)]
        print(f"{c:6d}  | " + " | ".join(f"{v:6.0f}" for v in row))

    print()
    print("== Touch delta (counts, /32) for a FLOATING device: dC = Ch(150 pF) series Cg ==")
    print("base Cext |  Cg=1  |  Cg=3  |  Cg=5  |  Cg=10 |  Cg=20 |  Cg=50 | charger Cg~1nF | earthed")
    for base in (20, 30, 40):
        b = base * 1e-12
        r0 = cvd_reading(b)
        cells = []
        for cg in (1, 3, 5, 10, 20, 50, 1000, math.inf):
            cgv = cg * 1e-12 if cg != math.inf else math.inf
            dc = touch_delta_c(cgv)
            cells.append(cvd_reading(b + dc) - r0)
        print(f"{base:6d} pF | " + " | ".join(f"{v:6.0f}" for v in cells))

    print()
    print("== Recovery: node re-charge between CVD samples (tau = Rpu*(Cext+Csh)) ==")
    for c in (30, 40, 60, 190):
        tau = 1e6 * (c * 1e-12 + CSH)
        dip = VCC * CSH / (c * 1e-12 + CSH)
        t_1lsb = tau * math.log(dip / (VCC / 1023))
        print(f"Cext {c:3d} pF: tau {tau*1e6:5.0f} us, dip after a sample {dip:4.2f} V, "
              f"back within 1 LSB after {t_1lsb*1e6:5.0f} us")

    print()
    print("== Charge-time method (b), A0..A5 only: t = R C ln(Vcc/(Vcc-Vth)) ==")
    for vth_frac in (0.5, 0.6):
        for c in (30, 40, 50):
            t = 1e6 * (c + 0) * 1e-12 * math.log(1 / (1 - vth_frac))
            print(f"Vth={vth_frac:.1f}Vcc  C={c} pF  ->  {t*1e6:5.1f} us")


def selftest():
    ok = True
    # positive control: the ideal divider at Cext = Csh is half scale
    ok &= abs(ideal(14e-12) - 511.5) < 0.01
    # the simulated reading converges to the ideal divider when Rpu -> inf
    ok &= abs(cvd_reading(30e-12, rpu=1e15) - ideal(30e-12)) < 1.0
    # recharge through Rpu can only RAISE the reading
    ok &= cvd_reading(30e-12, rpu=1e6) > cvd_reading(30e-12, rpu=1e15)
    # monotonic: more capacitance, higher reading (the sign the report relies on)
    ok &= cvd_reading(40e-12) > cvd_reading(30e-12) > cvd_reading(20e-12)
    # negative control: a pre-charge that has NOT recovered lowers the reading
    ok &= cvd_reading(30e-12, v_start=4.0) < cvd_reading(30e-12)
    # series rule (AN2934): a 1 pF ground coupling caps the delta below 1 pF
    ok &= touch_delta_c(1e-12) < 1e-12
    print("selftest", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    main()
