# Huffman file compressor

Addis Ababa University · Data Structures and Algorithms

## Team members

| Name | Student ID |
| --- | --- |
| Abdusalam Oumer | UGR/3906/17 |
| Aymen Abdurezak | UGR/1169/17 |

This Python program compresses one file into a HUF1 archive and restores it using only the archive. It uses the standard library and implements the tree, code generation, bit packing and decoding directly.

[Read the project report and test results](Report.pdf)

## Run on Linux

Extract the ZIP and open a terminal inside the extracted Huffman-file-compressor folder. Use Python 3.9 or later. No build or package installation is required.

```bash
printf 'BANANA' > notes.txt
python3 huff.py compress notes.txt notes.huf
python3 huff.py decompress notes.huf restored.txt
cmp notes.txt restored.txt && echo "Exact match"
od -An -tx1 notes.huf
```

The six input bytes produce a 24-byte archive ending in `9b 00`. Use distinct input and output paths. A successful run replaces the destination. A failed decode leaves the destination unchanged.

## Run all nine tests

```bash
python3 check.py
```

The script generates temporary files, compares entire archives with expected bytes, checks the printed statistics and runs the decoder in a fresh process after removing the input. A failure produces a nonzero exit code.

## Limits

The program holds file contents in memory. Use it for small, trusted inputs. The format has no checksum, so some changes that preserve frequencies may go undetected.
