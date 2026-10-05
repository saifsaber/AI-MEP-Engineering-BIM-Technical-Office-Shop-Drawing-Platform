# CALC-DEMO-001 — deterministic software fixture

**Status:** DEMO_NON_REGULATORY software fixture only. It is not a cable-sizing rule, voltage-drop limit, code clause,
manufacturer value or professional design result.

## Purpose

Prove that the calculation engine:
- keeps units/bases explicit;
- reproduces an independent golden current and voltage drop;
- blocks missing/invalid input instead of using zero/NaN;
- recalculates when route length changes while preserving the same circuit identity;
- does not silently evaluate a compliance limit when no verified rule baseline exists.

## Fixture inputs

The task acceptance fixes the golden outputs:
- current: `16.037507477 A`
- voltage drop: `1.048432210 V`

The compact input set below reproduces those software-fixture values exactly (within floating-point tolerance):

| Field | Value | Basis |
|---|---:|---|
| Active power | 10,000 W | connected software fixture |
| Line voltage | 400 V | line-to-line |
| Power factor | 0.9 | lagging magnitude for this fixture |
| Route length | 50 m | one-way route length |
| R | 0.8 ohm/km | fixture impedance |
| X | 0.08 ohm/km | fixture impedance |

These values are fixture data, not recommended cable properties.

## Formula A — balanced 3-phase current

```
I = P / (sqrt(3) * V_LL * PF)
```

Expected:
```
I = 10000 / (sqrt(3) * 400 * 0.9)
  = 16.037507477489605 A
```

## Formula B — balanced 3-phase voltage drop

```
sin(phi) = sqrt(1 - PF^2)
dV = sqrt(3) * I * (R*PF + X*sin(phi)) * L_km
```

Expected:
```
dV = 1.0484322104837853 V
```

The engine returns the numeric drop only. Compliance outcome remains NOT_EVALUATED until a verified project rule provides
the applicable limit and basis.

## Route-change behavior

A route-only change:
- preserves `circuit_id`;
- produces a new input hash and calculation result;
- marks schedule, BOQ and issue gate stale;
- never creates a second circuit as a side effect.
