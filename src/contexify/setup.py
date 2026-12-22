"""Install starter assets without changing existing owner files."""

from importlib.resources import files


def init_workspace(workspace):
    def copy(tree, target):
        target.mkdir(parents=True, exist_ok=True)
        for item in sorted(tree.iterdir(), key=lambda entry: entry.name):
            dest = target / item.name
            if item.is_dir():
                copy(item, dest)
            else:
                try:
                    with dest.open("xb") as output:
                        output.write(item.read_bytes())
                except FileExistsError:
                    if not dest.is_file():
                        raise

    copy(files("contexify").joinpath("agent_assets"), workspace)
    for name in ("artifacts", "exports", "inputs"):
        (workspace / name).mkdir(exist_ok=True)
    return workspace
