"""Tests for tools/xeno_mini_cpu.py (stdlib unittest; also collected by pytest)."""
from __future__ import annotations

import importlib.util
import struct
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if importlib.util.find_spec("numpy") is None:
    raise unittest.SkipTest("numpy is not installed (the harness CI is stdlib-only)")
_spec = importlib.util.spec_from_file_location("xeno_mini_cpu", ROOT / "tools" / "xeno_mini_cpu.py")
cpu = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cpu)


class Crc32cTests(unittest.TestCase):
    def test_known_vector(self):
        # RFC 3720 / Castagnoli check value
        self.assertEqual(cpu.crc32c(b"123456789"), 0xE3069283)

    def test_container_crc_pass_and_tamper(self):
        d_model, vocab, payload = 640, 1, bytes(6400)
        header = struct.pack("<8s8I3Q", b"XENOV1\x00\x00", vocab, d_model, 0, 0, 0, 0, 0,
                             cpu.crc32c(payload), 0, len(payload), 0)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "tiny.xeno"
            path.write_bytes(header + payload)
            info = cpu.verify_crc(path)
            self.assertTrue(info["ok"])
            self.assertEqual(info["stored"], info["computed"])
            path.write_bytes(header + b"\x01" + payload[1:])
            self.assertFalse(cpu.verify_crc(path)["ok"])


if __name__ == "__main__":
    unittest.main()
