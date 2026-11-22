"""Build the anonymized code-and-data archive that accompanies the paper.

    python3 scripts/make_anon_archive.py        # -> dist/ccsn-verifier-anon.tar.gz

Contents: METHOD.md, the verifier (checks/, the 810-run data fragment), the code it needs,
the experiment and paper scripts, results/hw2 and results/paper, the figure data and a
README. Left out: the paper source (author block), AGENTS.md, the dataset card, the
literature, the git history. Absolute paths in saved outputs are replaced by ".".
The build fails if an identifying string is left; the archive is then unpacked into a
temporary folder and the verifier is run there.
"""
import io
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist" / "ccsn-verifier-anon.tar.gz"
TOP = "ccsn-verifier"
INCLUDE = ["METHOD.md", "checks", "src/ccsn_contract.py", "src/hw2lib.py", "src/data.py",
           "scripts/amp_experiment.py", "scripts/paper_numbers.py", "scripts/make_fragment.py",
           "scripts/leak_effect.py", "results/hw2", "results/paper", "paper/figures"]
FORBIDDEN = re.compile(r"sultan|sultan11th|nu\.edu\.kz|nazarbayev|energetic cosmos|github\.com/", re.I)
TEXT = {".md", ".py", ".txt", ".json", ".csv", ".yaml", ""}
README = """# Verifier and experiment accompanying the paper (anonymized archive)

Python >= 3.10, standard library only.

    python3 -m unittest discover -s checks -v                                    # 55 checks
    for s in dry smoke sweep full; do python3 scripts/amp_experiment.py $s --group family; done
    for s in dry smoke sweep full; do python3 scripts/amp_experiment.py $s; done   # leave-EOS-out
    python3 scripts/paper_numbers.py                                             # table and figure data

Without the full dataset everything runs on the 810-simulation fragment in
checks/fixtures/data/ and must reproduce results/hw2/experiment_fragment*.md exactly.
Full-data numbers are in results/hw2/experiment_full*.md and results/paper/numbers_full.json;
the method and its dated revision are in METHOD.md.
"""


def files():
    for item in INCLUDE:
        p = ROOT / item
        for f in ([p] if p.is_file() else sorted(p.rglob("*"))):
            if f.is_file() and "__pycache__" not in f.parts:
                yield f


def main():
    abs_root = re.compile(re.escape(str(ROOT)) + r"/?")
    home = re.compile(r"/home/[^/\s]+/[^\s\"']*?ccsn-gw-env/?")
    entries, problems = [], []
    for f in files():
        rel = f.relative_to(ROOT).as_posix()
        data = f.read_bytes()
        if f.suffix in TEXT and not rel.endswith(".gz"):
            text = data.decode("utf-8")
            text = home.sub("./", abs_root.sub("./", text))
            for m in FORBIDDEN.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                problems.append(f"{rel}:{line}: '{m.group(0)}'")
            data = text.encode("utf-8")
        entries.append((rel, data))
    entries.append(("README.md", README.encode("utf-8")))
    if problems:
        sys.exit("identifying strings left, archive NOT written:\n  " + "\n  ".join(problems[:20]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(OUT, "w:gz") as tar:
        for rel, data in sorted(entries):
            info = tarfile.TarInfo(f"{TOP}/{rel}")
            info.size, info.mtime, info.mode = len(data), 0, 0o644
            info.uname = info.gname = ""
            tar.addfile(info, io.BytesIO(data))
    print(f"{OUT.relative_to(ROOT)}: {len(entries)} files, {OUT.stat().st_size / 1024:.0f} KB; no identifying strings")

    tmp = Path(tempfile.mkdtemp(prefix="anon_check_"))
    try:
        with tarfile.open(OUT) as tar:
            tar.extractall(tmp)
        r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "checks"], cwd=tmp / TOP,
                           capture_output=True, text=True)
        print("verifier inside the unpacked archive:", (r.stderr.strip().splitlines() or ["?"])[-1])
        sys.exit(r.returncode)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
