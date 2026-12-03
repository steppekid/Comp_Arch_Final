"""Hex-word program parser."""

import unittest

from chip8.hexrun import parse_hex_program


class TestParseHex(unittest.TestCase):
    def test_parse_hex_program(self):
        text = "00E0 A082  # comment\n6008,6104"
        self.assertEqual(parse_hex_program(text),
                         bytes([0x00, 0xE0, 0xA0, 0x82, 0x60, 0x08, 0x61, 0x04]))

    def test_parse_rejects_bad_word(self):
        with self.assertRaises(ValueError):
            parse_hex_program("60A")


if __name__ == "__main__":
    unittest.main()
