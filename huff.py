"""Compress and restore files using the HUF1 archive format."""
import argparse
from pathlib import Path
from tempfile import NamedTemporaryFile


class Node:
    def __init__(self, value, weight, left=None, right=None):
        self.value = value
        self.weight = weight
        self.left = left
        self.right = right
        self.min_byte = value if value is not None else min(left.min_byte, right.min_byte)


def order(node):
    return node.weight, node.min_byte


def build_tree(counts):
    nodes = [Node(b, count) for b, count in counts.items()]
    nodes.sort(key=order)
    while len(nodes) > 1:
        left = nodes.pop(0)
        right = nodes.pop(0)
        parent = Node(None, left.weight + right.weight, left, right)

        # The other nodes are still sorted. Only the parent needs a position.
        i = 0
        while i < len(nodes) and order(nodes[i]) < order(parent):
            i += 1
        nodes.insert(i, parent)
    return nodes[0] if nodes else None


def make_codes(root):
    codes = {}

    def visit(node, path):
        if node.value is not None:
            codes[node.value] = path
        else:
            visit(node.left, path + "0")
            visit(node.right, path + "1")

    visit(root, "")
    return codes


def pack(data, codes):
    result = bytearray()
    bits = ""
    for symbol in data:
        bits += codes[symbol]
        while len(bits) >= 8:
            result.append(int(bits[:8], 2))
            bits = bits[8:]
    if bits:
        result.append(int(bits.ljust(8, "0"), 2))
    return result


def decode(stream, root, counts):
    remaining = counts.copy()
    result = bytearray()
    node = root
    while len(result) < root.weight:
        chunk = stream.read(1)
        if not chunk:
            raise ValueError("payload ended before all bytes were restored")
        for shift in range(7, -1, -1):
            bit = (chunk[0] >> shift) & 1
            node = node.right if bit else node.left
            if node.value is not None:
                symbol = node.value
                remaining[symbol] -= 1
                if remaining[symbol] < 0:
                    raise ValueError("payload disagrees with frequency table")
                result.append(symbol)
                node = root
                if len(result) == root.weight:
                    # Lower bits are padding, even if zero is a valid code.
                    if chunk[0] & ((1 << shift) - 1) or stream.read(1):
                        raise ValueError("invalid padding or extra data")
                    break
    return result


def header(counts):
    rows = [f"{b} {count}\n" for b, count in sorted(counts.items())]
    return (f"HUF1\n{len(rows)}\n" + "".join(rows)).encode("ascii")


def number(field):
    if not field.isdigit() or (len(field) > 1 and field.startswith(b"0")):
        raise ValueError("invalid decimal field")
    return int(field)


def read_header(stream):
    def line():
        raw = stream.readline(128)
        if not raw.endswith(b"\n"):
            raise ValueError("missing or incomplete header line")
        return raw[:-1]

    if line() != b"HUF1":
        raise ValueError("invalid signature")
    k = number(line())
    if k > 256:
        raise ValueError("too many distinct bytes")
    counts = {}
    previous = -1
    for _ in range(k):
        fields = line().split(b" ")
        if len(fields) != 2:
            raise ValueError("expected a byte and a frequency")
        b, count = map(number, fields)
        if not previous < b < 256 or count == 0:
            raise ValueError("invalid frequency table")
        counts[b] = count
        previous = b
    return counts


def compress(data):
    counts = {}
    for b in data:
        counts[b] = counts.get(b, 0) + 1
    prefix = header(counts)
    if len(counts) < 2:
        return prefix
    return prefix + pack(data, make_codes(build_tree(counts)))


def decompress(stream):
    counts = read_header(stream)
    if len(counts) < 2:
        if stream.read(1):
            raise ValueError("unexpected payload")
        return bytes(counts.keys()) * sum(counts.values())
    return decode(stream, build_tree(counts), counts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["compress", "decompress"])
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    source, target = args.source, args.target
    try:
        if target.exists() and source.samefile(target):
            raise ValueError("use a separate output file")
        with source.open("rb") as stream:
            if args.action == "compress":
                data = stream.read()
                result = compress(data)
            else:
                result = decompress(stream)
        with NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
            path = Path(tmp.name)
            try:
                tmp.write(result)
                tmp.close()
                path.replace(target)
            finally:
                if path.exists():
                    path.unlink()
        if args.action == "compress":
            saved = f"{100 * (1 - len(result) / len(data)):.2f}%" if data else "N/A"
            print(f"Original: {len(data)} bytes\nArchive: {len(result)} bytes\nSaved: {saved}")
    except (ValueError, OSError, OverflowError, MemoryError) as error:
        parser.exit(1, f"Error: {error or 'insufficient memory'}\n")


if __name__ == "__main__":
    main()
