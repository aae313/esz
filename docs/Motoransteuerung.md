# BLDC Motor Control

## 1. Motor Theory

A brushless DC (BLDC) motor consists of a **stator** and a **rotor**. The stator is stationary and contains three electrical phases (A, B, and C), while the rotor rotates and contains permanent magnets.

Current flowing through the stator windings generates magnetic fields that interact with the rotor's permanent magnets. By switching the current between the three phases in a specific sequence, the magnetic field rotates, causing the rotor to follow it.

## 2. Six-Step Commutation

The motor is controlled using six-step commutation. The controller switches the three phases through six states in a repeating sequence.

| Step | Phase A | Phase B | Phase C |
| ---- | ------- | ------- | ------- |
| 1    | 1       | 0       | Z       |
| 2    | 1       | Z       | 0       |
| 3    | Z       | 1       | 0       |
| 4    | 0       | 1       | Z       |
| 5    | 0       | Z       | 1       |
| 6    | Z       | 0       | 1       |

The values represent the phase states:

* `1`: Connected to the positive supply (High).
* `0`: Connected to the negative supply (Low).
* `Z`: Floating (not actively driven).

The sequence is illustrated in the [six-step commutation timing diagram](blcd-zeitverhalten.png).

The order of the switching states determines the direction of rotation. Reversing the sequence reverses the direction of rotation.

The commutation frequency determines how quickly the switching sequence advances. Increasing the frequency increases the target rotational speed, provided the rotor can keep up with the switching sequence.

## 3. Open-Loop Startup

In open-loop control, the controller switches the motor phases according to a predefined sequence without measuring the rotor's actual position.

At startup, the controller begins with a suitable commutation frequency and advances through the six switching states. The frequency can then be increased gradually until the desired speed is reached.

The switching sequence and timing are important because the magnetic field must move at a rate the rotor can follow. If the sequence advances too quickly, the rotor may fail to follow the magnetic field, causing the motor to stall or fail to start. With suitable timing, the rotor can synchronize with the rotating magnetic field and accelerate reliably.

The timing constraints and their justification are documented separately in [Real-Time Requirements](Echtzeitanforderungen.md).
