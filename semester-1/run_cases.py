"""Сборка check_env.c и сверка 8 основных и 8 дополнительных примеров."""
import csv
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
EXTRA = [
    ("abc 8080 4 10", "ERROR"),
    ("1 8080 4", "ERROR"),
    ("1 8080 -1 10", "ERROR"),
    ("1 8080 4 -1", "ERROR"),
    ("1 8080 4 10 5", "ERROR"),
    ("0 80 3 -1", "ERROR"),
    ("1 80 3 9", "NOT READY: bad port"),
    ("1 8080 3 9", "NOT READY: low memory"),
]


def main():
    cc = shutil.which(os.environ.get("CC", "cc")) or shutil.which("gcc") or shutil.which("clang")
    if not cc:
        raise SystemExit("Для сборки нужен GCC или Clang в PATH.")
    with (ROOT / "cases.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream, strict=True))
    fields = ("docker", "port", "memory_gb", "disk_gb")
    cases = [(" ".join(row[k] for k in fields), row["expected"]) for row in rows]
    if len(cases) != 8 or len({data for data, _ in cases}) != 8:
        raise SystemExit("В cases.csv должно быть восемь разных примеров.")
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / ("check_env.exe" if os.name == "nt" else "check_env")
        subprocess.run([cc, "-std=c17", "-Wall", "-Wextra", "-Werror", "-pedantic",
                        str(ROOT / "check_env.c"), "-o", str(exe)], check=True)
        for i, (data, expected) in enumerate(cases + EXTRA):
            result = subprocess.run([str(exe)], input=data + "\n", text=True,
                                    capture_output=True, timeout=5)
            code = 1 if expected == "ERROR" else 0
            if result.stdout != expected + "\n" or result.returncode != code or result.stderr:
                raise SystemExit(f"{data} → {result.stdout!r}, код {result.returncode}. "
                                 f"Ожидалось {expected}, код {code}. {result.stderr}")
            if i < len(rows) and rows[i]["actual"] != expected:
                raise SystemExit(f"{data} → столбец actual в cases.csv расходится с запуском.")
            print(f"{i + 1:2}. {data} → {expected} (код {code})")
    print("Совпали все 16 ответов и кодов возврата.")


if __name__ == "__main__":
    main()
