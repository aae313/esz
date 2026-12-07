set shell := ["bash", "-eu", "-o", "pipefail", "-c"]

default:
    @just --list

configure:
    cmake --preset Debug

build: configure
    cmake --build --preset Debug

flash: build
    openocd -f board/st_nucleo_f4.cfg -c 'program build/Debug/EZS-2026-F.elf verify reset exit'

clean:
    cmake --build --preset Debug --target clean

monitor:
    picocom -b 115200 /dev/ttyACM0
