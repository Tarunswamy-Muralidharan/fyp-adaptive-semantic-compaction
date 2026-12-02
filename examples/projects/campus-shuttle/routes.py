import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Route:
    code: str
    name: str
    distance_km: int
    capacity: int
    base_fare: int


def load_routes():
    table = Path(__file__).with_name("routes.csv")
    with table.open(encoding="utf-8", newline="") as stream:
        return {
            row["id"]: Route(
                code=row["id"],
                name=row["name"],
                distance_km=int(row["distance_km"]),
                capacity=int(row["capacity"]),
                base_fare=int(row["base_fare"]),
            )
            for row in csv.DictReader(stream)
        }
