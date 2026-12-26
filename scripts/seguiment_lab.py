"""Inventari de lectura. Executa'l des d'una parella de repositoris germans."""
import ast
from pathlib import Path
import subprocess

BASE = Path(__file__).resolve().parents[2]
CP = "disseny/experiments/esp3f/cp0"


def git(repo, *args):
    return subprocess.check_output(["git", "-C", BASE / repo, *args], text=True)


def inventory(repo):
    local = dict(line.split() for line in git(
        repo, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads"
    ).splitlines())
    remote = {ref.removeprefix("refs/heads/"): sha for sha, ref in
              map(str.split, git(repo, "ls-remote", "--heads", "origin").splitlines())}
    outside = set(git(repo, "branch", "--no-merged", "main", "--format=%(refname:short)").split())
    print(repo, "· local / origin · fora del main local i diferències remotes")
    for branch in sorted(set(local) | set(remote)):
        if branch == "main" or branch in outside or local.get(branch) != remote.get(branch):
            print(branch, local.get(branch, "—")[:10], remote.get(branch, "—")[:10],
                  "fora" if branch in outside else "")
    return local


def check_pages(ui_sha, data_sha):
    tree = ast.parse(git("simui", "show", ui_sha + ":src/simui/atles_cp.py"))
    valors = {getattr(n.targets[0], "id", None): n.value for n in tree.body if isinstance(n, ast.Assign)}
    if "GRUPS" in valors:                                      # el menú per grups; abans, PAGES era un diccionari literal
        pages = {k: f for _, ts in ast.literal_eval(valors["GRUPS"]) for _, docs in ts for k, _, f in docs}
    else:
        pages = ast.literal_eval(valors["PAGES"])
    files = set(git("neudet", "ls-tree", "--name-only", data_sha + ":" + CP).splitlines())
    print(len(pages), "documents · falten", sorted(set(pages.values()) - files))


if __name__ == "__main__":
    data, ui = inventory("neudet"), inventory("simui")
    for name in ("esp3-gas-lliure", "q-lab-ui", "cp0-camp", "p3-radial", "qsl-0-3", "seguiment-lab"):
        branch = "codex/" + name
        if branch in ui and branch in data:
            print(branch, end=" · ")
            check_pages(ui[branch], data[branch])
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            args = (proc / "cmdline").read_bytes().split(b"\0")
            if any(arg.split(b"/")[-1] == b"serve.py" for arg in args):
                env = (proc / "environ").read_bytes().split(b"\0")
                print(proc.name, b" ".join(args).decode(), (proc / "cwd").resolve(),
                      next((v.decode() for v in env if v.startswith(b"NEUDET_ROOT=")), "sense NEUDET_ROOT"))
        except (OSError, UnicodeError):
            continue
