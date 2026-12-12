"""Pornește un PostgreSQL privat și emite pe stdout dovezile în format JSON."""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
DATABASE = HERE.parent
PHASES = ("baza", "indexuri_proiect", "index_experimental")
QUERIES = ("istoric", "incasari")


def benchmark(work):
    data = work / "pgdata"
    log = work / "postgres.log"
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(LC_ALL="C", TZ="UTC", PGSYSCONFDIR=str(work))
    bindir = Path(subprocess.check_output(["pg_config", "--bindir"], env=env, text=True).strip())

    def pg(program, *args):
        return subprocess.check_output([bindir / program, *args], env=env, text=True)

    def sql(*args):
        return pg("psql", "-XAtq", "-v", "ON_ERROR_STOP=1", "-h", work, "-p", "57432",
                  "-U", "bench", "-d", "postgres", *args).strip()

    pg("initdb", "-D", data, "-U", "bench", "-A", "trust", "--no-locale", "-E", "UTF8")
    # Directorul temporar are permisiuni 0700. Serverul ascultă doar pe socket.
    options = (f"-k {work} -p 57432 -c listen_addresses='' -c fitness.benchmark=izolat "
               "-c shared_buffers=128MB -c max_parallel_workers_per_gather=0 "
               "-c jit=off -c autovacuum=off -c timezone=UTC")
    try:
        pg("pg_ctl", "-D", data, "-l", log, "-o", options, "-w", "start")
    except subprocess.CalledProcessError:
        if log.exists():
            print(log.read_text(), file=sys.stderr)
        raise
    try:
        if Path(sql("-c", "SHOW data_directory")).resolve() != data.resolve():
            raise RuntimeError("Directorul serverului diferă de cel temporar.")
        for script in (DATABASE / "01_schema.sql", DATABASE / "05_planuri_antrenament.sql",
                       HERE / "date_fictive.sql"):
            sql("-f", script)
        settings = json.loads(sql("-c", """SELECT json_object_agg(name, current_setting(name))
            FROM pg_settings WHERE name IN ('server_version','block_size','shared_buffers',
            'work_mem','random_page_cost','max_parallel_workers_per_gather','jit','autovacuum','TimeZone')"""))
        counts = json.loads(sql("-c", """SELECT json_build_object(
            'membri',(SELECT count(*) FROM public.membri),
            'tipuri',(SELECT count(*) FROM public.tipuri_abonamente),
            'abonamente',(SELECT count(*) FROM public.abonamente),
            'plati',(SELECT count(*) FROM public.plati),
            'plati_efectuate_iunie',(SELECT count(*) FROM public.plati WHERE status_plata='EFECTUATA'
              AND data_plata>=DATE '2025-06-01' AND data_plata<DATE '2025-07-01'))"""))
        if counts != {"membri": 12000, "tipuri": 4, "abonamente": 288000,
                      "plati": 288000, "plati_efectuate_iunie": 9600}:
            raise RuntimeError(f"Cardinalități neașteptate: {counts}")
        evidence = {"data_utc": datetime.now(timezone.utc).isoformat(),
                    "platforma": platform.platform(), "setari": settings, "volume": counts, "faze": {}}
        expected = {}
        for phase in PHASES:
            if phase == "indexuri_proiect":
                sql("-f", DATABASE / "02_indexuri.sql")
            if phase == "index_experimental":
                sql("-f", HERE / "index_experimental.sql")
            results = evidence["faze"][phase] = {}
            for name in QUERIES:
                query = (HERE / f"{name}.sql").read_text()
                rows = sql("-c", query)
                if name in expected and rows != expected[name]:
                    raise RuntimeError(f"Rezultatul diferă între faze: {name}")
                expected[name] = rows
                if len(rows.splitlines()) != (24 if name == "istoric" else 1):
                    raise RuntimeError(f"Număr neașteptat de rânduri: {name}")
                explain = "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + query
                sql("-c", explain)  # încălzire, exclusă din seria măsurată
                plans = [json.loads(sql("-c", explain))[0] for _ in range(5)]
                results[name] = {"randuri": len(rows.splitlines()),
                                 "sha256_rezultat": hashlib.sha256(rows.encode()).hexdigest(),
                                 "mediana_ms": statistics.median(p["Execution Time"] for p in plans),
                                 "planuri": plans}
                if name == "incasari":
                    results[name]["total_ron"] = rows
        evidence["dimensiuni_index_octeti"] = json.loads(sql("-c", """
            SELECT json_object_agg(relname, pg_relation_size(oid))
            FROM pg_class WHERE relnamespace = 'public'::regnamespace
              AND relname IN ('idx_abonamente_id_membru', 'bench_plati_efectuate_data')"""))
        return evidence
    finally:
        pg("pg_ctl", "-D", data, "-w", "-m", "fast", "stop")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="fm-bdii-", dir="/tmp") as directory:
        print(json.dumps(benchmark(Path(directory)), ensure_ascii=False, indent=2))
