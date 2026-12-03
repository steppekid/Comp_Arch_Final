"""64x32 monochrome framebuffer with a text renderer for the terminal."""

WIDTH = 64
HEIGHT = 32


class Display:
    """Holds one bit (0 or 1) per pixel, stored row by row in a flat bytearray.

    Pixel (x, y) lives at index y * WIDTH + x.
    """

    def __init__(self):
        self.pixels = bytearray(WIDTH * HEIGHT)

    def clear(self):
        """Turn every pixel off (used by 00E0)."""
        for i in range(len(self.pixels)):
            self.pixels[i] = 0

    def get(self, x, y):
        """Return 1 if pixel (x, y) is on, else 0."""
        return self.pixels[y * WIDTH + x]

    def flip(self, x, y):
        """XOR pixel (x, y) with 1.

        Returns True when the pixel was ON and is now OFF (a "collision").
        The caller (DXYN) must keep x, y inside the screen.
        """
        index = y * WIDTH + x
        was_on = self.pixels[index]
        self.pixels[index] ^= 1
        return was_on == 1

    def lit_count(self):
        """Number of pixels that are on (handy for tests)."""
        return sum(self.pixels)

    def render(self, on="█", off=" ", border=True):
        """Return the screen as a multi-line string."""
        lines = []
        for y in range(HEIGHT):
            row = self.pixels[y * WIDTH:(y + 1) * WIDTH]
            lines.append("".join(on if p else off for p in row))
        if border:
            edge = "+" + "-" * WIDTH + "+"
            lines = [edge] + ["|" + line + "|" for line in lines] + [edge]
        return "\n".join(lines)
