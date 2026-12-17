**English** | [简体中文](README.zh-CN.md)

# Built-in Look Packs

`catalog.json` pins the order, source files, and full binary SHA-256 of the three packs. `original18` and `fuji12` are losslessly decoded from `dino2048/ZV-E10-Custom-LUT` pinned MIT commit `660c5dcb35c15c13299cb2c5d87329a7c3354427`; see [custom-lut-MIT.txt](../../licenses/custom-lut-MIT.txt). `sigma4` references the existing recipe files without copying or altering parameters.

These are community recipes; "Original" does not denote Sony factory styles or official brand color science. Deterministic reconstruction proves format and provenance only, not color accuracy on the ZV-1. The same ID may have a different version in the historical catalog; always use the pinned manifest here when building built-in packs.

Run `uv run python tools/build/pack_builtin.py` to verify and build the binary packs into the ignored output directory. See [Menu Development](../../docs/menu-development.md) for hot-swap implementation and acceptance boundaries.
