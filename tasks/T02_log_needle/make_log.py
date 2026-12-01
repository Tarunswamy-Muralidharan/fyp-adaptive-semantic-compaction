"""Generate a bulky but deterministic service log."""

from __future__ import annotations

from pathlib import Path

GOLD_ID = "req-7f3a91c2e18b"
GOLD_EP = "/api/v2/checkout"
DECOY_EPS = [
    "/api/v1/login",
    "/api/v1/profile",
    "/api/v2/cart",
    "/api/v2/search",
    "/healthz",
    "/api/v2/refunds",
]

OUT = Path(__file__).parent / "workspace" / "logs" / "service.log"


def rid(i: int) -> str:
    return f"req-{i:08x}aa"


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    n = 0
    gold_at = 420
    for i in range(3500):
        n += 1
        decoy = rid(i)
        ep = DECOY_EPS[i % len(DECOY_EPS)]
        if i == gold_at:
            lines.append(
                f"2026-08-14T10:22:01.884Z ERROR worker=w3 request_id={GOLD_ID} "
                f"method=POST endpoint={GOLD_EP} status=500 "
                f"msg=card_processor_timeout upstream=stripe-sim"
            )
            continue
        if i % 17 == 0:
            lines.append(
                f"2026-08-14T10:21:{i%60:02d}.{i%1000:03d}Z WARNING worker=w{(i%4)+1} "
                f"request_id={decoy} method=GET endpoint={ep} status=429 "
                f"msg=rate_limited retry_after=0.2"
            )
        else:
            pad = "payload=" + ("x" * (40 + (i % 80)))
            lines.append(
                f"2026-08-14T10:21:{i%60:02d}.{i%1000:03d}Z INFO worker=w{(i%8)+1} "
                f"request_id={decoy} method=GET endpoint={ep} status=200 {pad}"
            )
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT, "lines", len(lines), "bytes", OUT.stat().st_size)


if __name__ == "__main__":
    main()
