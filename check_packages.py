import re
import sys
from importlib import metadata
from pathlib import Path

requirements = Path(__file__).with_name("requirements.txt")


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def requirement_names() -> list[str]:
    names = []
    seen = set()
    for raw_line in requirements.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        line = line.split(";", 1)[0].strip()
        match = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)", line)
        if not match:
            continue
        name = normalize(match.group(1))
        if name not in seen:
            seen.add(name)
            names.append(name)
    return names


def installed_versions() -> dict[str, str]:
    result = {}
    for dist in metadata.distributions():
        raw_name = dist.metadata.get("Name")
        if not raw_name:
            continue
        result[normalize(raw_name)] = dist.version
    return result


def main() -> int:
    versions = installed_versions()
    installed = []
    missing = []

    for name in requirement_names():
        if name in versions:
            installed.append((name, versions[name]))
        else:
            missing.append(name)

    print("=" * 50)
    print(f"Total packages in requirements.txt: {len(installed) + len(missing)}")
    print(f"Installed: {len(installed)}")
    print(f"Missing:   {len(missing)}")
    print("=" * 50)

    print("\n[Installed]")
    if installed:
        for name, version in installed:
            print(f"  OK   {name}=={version}")
    else:
        print("  (none)")

    print("\n[Missing]")
    if missing:
        for name in missing:
            print(f"  MISS {name}")
    else:
        print("  (none)")

    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
