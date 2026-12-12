"""Verifică dovezile JSON și afișează măsurătorile mediane. Nu se conectează la BD."""
import json
from pathlib import Path
import statistics
import sys


def scans(node):
    if "Scan" in node["Node Type"]:
        yield f"{node['Node Type']}({node.get('Index Name') or node.get('Relation Name')})"
    for child in node.get("Plans", []):
        yield from scans(child)


def summarize(path):
    evidence = json.loads(Path(path).read_text())
    reference = {}
    print("Fază | Interogare | Mediană [ms] | Hit | Read | Scanări în planul median")
    for phase in ("baza", "indexuri_proiect", "index_experimental"):
        for name in ("istoric", "incasari"):
            result = evidence["faze"][phase][name]
            signature = (result["randuri"], result["sha256_rezultat"])
            if reference.setdefault(name, signature) != signature:
                raise ValueError(f"Rezultate SQL diferite pentru {name}")
            plans = sorted(result["planuri"], key=lambda p: p["Execution Time"])
            median = statistics.median(p["Execution Time"] for p in plans)
            if len(plans) != 5 or median != result["mediana_ms"]:
                raise ValueError(f"Serie incompletă sau mediană incorectă pentru {phase}/{name}")
            node = plans[2]["Plan"]
            print(phase, name, median, node["Shared Hit Blocks"], node["Shared Read Blocks"],
                  ", ".join(scans(node)), sep=" | ")


if __name__ == "__main__":
    summarize(sys.argv[1])
