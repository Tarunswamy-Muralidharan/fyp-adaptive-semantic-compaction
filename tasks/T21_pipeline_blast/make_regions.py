"""Bulky region lookup tables so reads grow history."""

from __future__ import annotations

from pathlib import Path

OUT = Path(__file__).parent / "workspace" / "pipeline" / "regions"
REGIONS = ["north", "south", "east", "west"]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "__init__.py").write_text("", encoding="utf-8")
    for ri, region in enumerate(REGIONS):
        lines = [
            f'"""Lookup table for {region}. Data only — not the bug surface."""',
            f"REGION = {region!r}",
            "ROWS = {",
        ]
        for i in range(180):
            sku = f"{region[:2].upper()}{i:06d}"
            lines.append(
                f"    {sku!r}: {{'net': {100 + i}, 'bin': {i % 40}, "
                f"'pad': '{'n' * (60 + (i % 20))}'}},"
            )
        lines.append("}")
        lines.append("")
        lines.append("def get(sku: str) -> dict | None:")
        lines.append("    return ROWS.get(sku)")
        lines.append("")
        (OUT / f"{region}.py").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
