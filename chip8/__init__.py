"""CHIP-8 emulator (COMP 3021)."""

from .cpu import CPU, Chip8Error, UnknownOpcodeError, decode  # noqa: F401
