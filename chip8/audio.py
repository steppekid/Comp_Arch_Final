"""Beeper: a looping tone that plays while sound_timer > 0.

If no audio device is available (CI, remote desktop, --mute) we use
SilentBeeper, which has the same methods but does nothing, so the rest
of the console never has to check.
"""

import math
from array import array

SAMPLE_RATE = 44100


class SilentBeeper:
    active = False

    def update(self, sound_timer):
        pass

    def close(self):
        pass


class Beeper:
    def __init__(self, pygame, frequency_hz=440, volume=0.25):
        self.pygame = pygame
        self.active = True
        self.playing = False
        self.sound = pygame.mixer.Sound(buffer=self._tone(frequency_hz, volume))

    @staticmethod
    def _tone(frequency_hz, volume):
        """One period-aligned chunk of a sine wave as signed 16-bit mono samples.

        A whole number of periods means the loop point is seamless (no click).
        """
        periods = max(1, round(frequency_hz / 10))          # ~0.1 s of sound
        n = round(SAMPLE_RATE * periods / frequency_hz)
        amplitude = int(32767 * max(0.0, min(volume, 1.0)))
        samples = array("h", (
            int(amplitude * math.sin(2 * math.pi * periods * i / n)) for i in range(n)))
        return samples.tobytes()

    def update(self, sound_timer):
        """Called once per frame: start/stop the tone to match the timer."""
        if sound_timer > 0 and not self.playing:
            self.sound.play(loops=-1)
            self.playing = True
        elif sound_timer == 0 and self.playing:
            self.sound.stop()
            self.playing = False

    def close(self):
        if self.playing:
            self.sound.stop()
            self.playing = False


def make_beeper(pygame, frequency_hz, volume, enabled=True):
    """Return a working Beeper, or a SilentBeeper if audio is unavailable."""
    if not enabled:
        return SilentBeeper()
    try:
        pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1)
        return Beeper(pygame, frequency_hz, volume)
    except pygame.error as err:
        print(f"[audio] no sound device ({err}); running silently")
        return SilentBeeper()
