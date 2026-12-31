"""Independent expected archives for the six examples in the assignment."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import sys

banana = b"HUF1\n3\n65 3\n66 1\n78 2\n" + bytes.fromhex("9B 00")
alphabet = bytes(range(256))
table = b"".join(b"%d 1\n" % i for i in alphabet)
# Eight 9-bit words form one 9-byte block with no padding.
block = int("100110110" * 8, 2).to_bytes(9, "big")
cases = {
    "empty": (b"", b"HUF1\n0\n"),
    "single": (b"A"*1000, b"HUF1\n1\n65 1000\n"),
    "banana": (b"BANANA", banana),
    "ties": (b"ABCD", b"HUF1\n4\n65 1\n66 1\n67 1\n68 1\n\x1b"),
    "binary": (alphabet, b"HUF1\n256\n" + table + alphabet),
    "repeated": (b"BANANA"*1000, b"HUF1\n3\n65 3000\n66 1000\n78 2000\n" + block*125),
}
broken = {"signature": b"X"+banana[1:], "missing": banana.replace(b"66 1\n", b""),
          "short": banana[:-1]}


def invoke(action, src, dst, invalid=False):
    command = [sys.executable, Path(__file__).with_name("huff.py").resolve(), action, src, dst]
    p = run(command, capture_output=True, timeout=10, cwd=dst.parent)
    if invalid:
        if not p.returncode or not p.stderr.strip() or dst.exists() or b"Traceback" in p.stderr:
            raise AssertionError("expected a clear error and no output file")
    elif p.returncode:
        raise AssertionError(p.stderr.decode().strip())
    return p.stdout


def check(name, folder):
    src, archive, restored = [folder / p for p in ("input", "out.huf", "restored")]
    if name in broken:
        archive.write_bytes(broken[name])
        invoke("decompress", archive, restored, True)
        return "rejected"
    raw, expected = cases[name]
    src.write_bytes(raw)
    stats = invoke("compress", src, archive)
    if src.read_bytes() != raw or archive.read_bytes() != expected:
        raise AssertionError("input changed or archive differs from expected bytes")
    saved = f"{100 * (1 - len(expected) / len(raw)):.2f}%" if raw else "N/A"
    lines = [f"Original: {len(raw)} bytes", f"Archive: {len(expected)} bytes", f"Saved: {saved}"]
    if stats.decode().splitlines() != lines:
        raise AssertionError("incorrect compression statistics")
    src.unlink()
    invoke("decompress", archive, restored)
    if restored.read_bytes() != raw:
        raise AssertionError("restored bytes differ")
    return stats.decode().strip().replace("\n", " | ")


if __name__ == "__main__":
    failed = 0
    for name in [*cases, *broken]:
        try:
            with TemporaryDirectory() as tmp:
                print("PASS", name, check(name, Path(tmp)))
        except Exception as error:
            print("FAIL", name, error)
            failed += 1
    sys.exit(bool(failed))
