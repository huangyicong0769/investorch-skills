"""Create and check reproducible, versioned InvestOrch Skills ZIP files."""

import argparse
import hashlib
import io
import json
import posixpath
import re
import stat
import tomllib
import zipfile
from pathlib import Path, PurePosixPath

import yaml

if __package__:
    from . import codex_package, core_contract
else:
    import codex_package
    import core_contract

ROOT = Path(__file__).resolve().parents[1]
SKILL_NAMES = {"investorch", "investorch-portfolio", "rqalpha-strategy", "qmt-strategy"}
RESOURCES = (
    "LICENSE",
    "NOTICE",
    "ORIGIN.md",
    "INSTALL.md",
    "README.md",
    "README.zh-CN.md",
    "RELEASE.md",
    "THIRD_PARTY_NOTICES.md",
    "examples/offline_study.py",
    "examples/synthetic_bundle.py",
    "scripts/core_contract.py",
)
MAX_ENTRIES = 256
MAX_FILE = 2 * 1024 * 1024
MAX_SKILL = 8 * 1024 * 1024
VERSION = re.compile(r"(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}", re.ASCII)
PRIVATE_REFERENCE = re.compile(
    r"/Users/|/home/|/workspace/scratch/|(?:blob|tree|raw)/main/|raw\.githubusercontent\.com/[^/]+/[^/]+/main/|"
    r"\b(?:load_skill|write_todos|get_config|update_config|inspect_rqalpha_data|run_backtest|exec_command)\b"
)


def check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


class FrontmatterLoader(yaml.SafeLoader):
    """Reject ambiguous metadata before hosts get a chance to interpret it differently."""

    def construct_mapping(self, node, deep=False):
        fields = super().construct_mapping(node, deep=deep)
        check(len(fields) == len(node.value), "Duplicate frontmatter key")
        return fields


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(path: Path) -> bytes:
    check(not path.is_symlink() and path.is_file(), f"Expected a regular file at {path.name}")
    check(path.stat().st_size <= MAX_FILE, f"Oversized file {path.name}")
    data = path.read_bytes()
    text = data.decode("utf-8")
    check(not PRIVATE_REFERENCE.search(text), f"Private, host-specific or floating reference in {path.name}")
    return data


def skill_version(name: str, content: bytes) -> str:
    text = content.decode("utf-8")
    check(len(text) <= 100_000 and text.startswith("---\n"), f"Invalid entry point in {name}")
    header, marker, body = text[4:].partition("\n---\n")
    check(bool(marker and body.strip()), f"Missing frontmatter or body in {name}")
    try:
        fields = yaml.load(header, Loader=FrontmatterLoader)
    except yaml.YAMLError as error:
        raise ValueError(f"Invalid frontmatter in {name}") from error
    check(isinstance(fields, dict) and set(fields) == {"name", "description", "metadata"}, f"Invalid fields in {name}")
    check(fields["name"] == name, f"Directory and name differ in {name}")
    description = fields["description"]
    check(
        isinstance(description, str) and bool(description.strip()) and len(description) <= 1024,
        f"Invalid description in {name}",
    )
    metadata = fields["metadata"]
    check(isinstance(metadata, dict), f"Missing metadata in {name}")
    version = metadata.get("version")
    check(isinstance(version, str) and VERSION.fullmatch(version) is not None, f"Invalid version in {name}")
    return version


def local_links(path: str, data: bytes) -> set[str]:
    links = set()
    if not path.endswith(".md"):
        return links
    for url in re.findall(r"\[[^\]\n]*\]\(([^)\n]+)\)", data.decode("utf-8")):
        if url.startswith(("https://", "#")):
            continue
        name = url.split("#")[0]
        linked = posixpath.normpath(posixpath.join(posixpath.dirname(path), name))
        check(not linked.startswith(("/", "../")) and "\\" not in name and ":" not in name, f"Unsafe link in {path}")
        links.add(linked)
    return links


def inventory_skill(directory: Path) -> tuple[dict, dict[str, bytes]]:
    check(directory.is_dir() and not directory.is_symlink(), "Expected a regular Skill directory")
    files = {}
    size = 0
    for number, path in enumerate(directory.rglob("*"), start=1):
        check(number <= MAX_ENTRIES, f"Too many entries in {directory.name}")
        check(not path.is_symlink() and not path.name.startswith("."), f"Unsafe resource {path.name}")
        relative = path.relative_to(directory).as_posix()
        check(re.fullmatch(r"[a-zA-Z0-9._/-]+", relative) is not None, f"Unsupported resource name {path.name}")
        if path.is_dir():
            continue
        data = read(path)
        size += len(data)
        check(size <= MAX_SKILL, f"Skill is too large in {directory.name}")
        files[relative] = data

    visited = set()
    pending = {"SKILL.md"}
    while pending:
        current = pending.pop()
        check(current in files, f"Missing resource {directory.name}/{current}")
        visited.add(current)
        pending.update(local_links(current, files[current]) - visited)
    check(visited == files.keys(), f"Unreferenced resources in {directory.name}: {sorted(files.keys() - visited)}")
    prefix = f"skills/{directory.name}"
    metadata = {
        "version": skill_version(directory.name, files["SKILL.md"]),
        "path": prefix,
        "files": {key: digest(value) for key, value in files.items()},
    }
    return metadata, {f"{prefix}/{key}": value for key, value in files.items()}


def inventory(root: Path, *, refresh: bool = False, tag: str | None = None) -> tuple[str, dict[str, bytes]]:
    version = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    check(VERSION.fullmatch(version) is not None, "Invalid collection version")
    if tag is not None:
        check(tag == f"v{version}", "Tag does not match the collection version")
    for directory in ("examples", "scripts"):
        check(not (root / directory).is_symlink(), f"{directory} must stay in the repository")
    payload = {key: read(root / key) for key in RESOURCES}
    manifest = {
        "format_version": 1,
        "version": version,
        "core": core_contract.CORE,
        "cli_schema_version": 1,
        "capabilities": list(core_contract.CAPABILITIES),
        "skills": {},
        "resources": {key: digest(data) for key, data in payload.items()},
    }
    skills = root / "skills"
    check(not skills.is_symlink() and {path.name for path in skills.iterdir()} == SKILL_NAMES, "Unexpected Skill set")
    for name in sorted(SKILL_NAMES):
        spec, files = inventory_skill(skills / name)
        manifest["skills"][name] = spec
        payload.update(files)
    encoded = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    payload["manifest.json"] = encoded
    for path in RESOURCES:
        check(local_links(path, payload[path]) <= payload.keys(), f"Broken release reference in {path}")
    if refresh:
        destination = root / "manifest.json"
        check(not destination.is_symlink(), "Manifest cannot be a link")
        destination.write_bytes(encoded)
    else:
        check(read(root / "manifest.json") == encoded, "Stale manifest. Review the changes and refresh it.")
    return version, payload


def pack(payload: dict[str, bytes]) -> bytes:
    # Stored entries avoid zlib-version differences. ZipInfo supplies a fixed timestamp.
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in sorted(payload.items()):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(info, data)
    return buffer.getvalue()


def verify(content: bytes, expected: dict[str, bytes]) -> None:
    """Compare every member and its metadata with the trusted checkout before use."""
    seen = set()
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for info in archive.infolist():
            name = info.filename
            path = PurePosixPath(name)
            check(
                not path.is_absolute() and ".." not in path.parts and path.as_posix() == name and "\\" not in name,
                f"Unsafe archive path {name}",
            )
            check(name not in seen, f"Duplicate archive entry {name}")
            check(name in expected, f"Unexpected archive entry {name}")
            check(stat.S_ISREG(info.external_attr >> 16), f"Non-regular archive entry {name}")
            check(
                info.compress_type == zipfile.ZIP_STORED and info.file_size == len(expected[name]),
                f"Unexpected size or compression in {name}",
            )
            check(archive.read(info) == expected[name], f"Changed archive entry {name}")
            seen.add(name)
    check(seen == expected.keys(), "Missing release files")
    check(content == pack(expected), "Archive differs from the canonical build")


def verified_bytes(archive: Path, payload: dict[str, bytes]) -> bytes:
    check(archive.is_file() and not archive.is_symlink(), "Expected a regular ZIP file")
    check(archive.stat().st_size <= 5 * MAX_SKILL, "Archive exceeds size limit")
    data = archive.read_bytes()
    verify(data, payload)
    return data


def write_archive(path: Path, payload: dict[str, bytes]) -> None:
    check(not path.is_symlink(), "Build output must be regular files")
    data = pack(payload)
    verify(data, payload)
    path.write_bytes(data)


def checksums(directory: Path, targets: dict[str, dict[str, bytes]]) -> bytes:
    lines = []
    for name, files in sorted(targets.items()):
        data = verified_bytes(directory / name, files)
        lines.append(f"{digest(data)}  {name}\n")
    return "".join(lines).encode()


def build(destination: Path, version: str, payload: dict[str, bytes]) -> Path:
    """Keep the original single-archive entry point for portable consumers."""
    archive = destination / f"investorch-skills-{version}.zip"
    destination.mkdir(exist_ok=True, parents=True)
    sums = destination / "SHA256SUMS"
    check(not sums.is_symlink(), "Build output must be regular files")
    write_archive(archive, payload)
    sums.write_bytes(checksums(destination, {archive.name: payload}))
    return archive


def release(directory: Path, version: str, payload: dict[str, bytes], *, verify_only: bool = False) -> None:
    """Verify both archives against one inventory. Only then write their shared digest file."""
    targets = {
        f"investorch-skills-{version}.zip": payload,
        f"investorch-codex-{version}.zip": codex_package.files(version, payload),
    }
    sums = directory / "SHA256SUMS"
    if not verify_only:
        directory.mkdir(exist_ok=True, parents=True)
        check(not any(directory.iterdir()), "Release requires an empty directory")
        for name, files in targets.items():
            write_archive(directory / name, files)
    actual = {p.name for p in directory.iterdir() if p.name != sums.name}
    check(actual == targets.keys(), "Unexpected release files")
    expected = checksums(directory, targets)
    if not verify_only:
        with sums.open("xb") as stream:
            stream.write(expected)
    check(sums.is_file() and not sums.is_symlink() and sums.read_bytes() == expected, "Invalid SHA256SUMS")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("refresh", help="Regenerate manifest.json after reviewing source changes")
    commands.add_parser("check", help="Check source resources and manifest")
    for name, help_text in [
        ("build", "Build only the portable ZIP and its checksum"),
        ("release", "Build both ZIPs and SHA256SUMS in an empty directory"),
        ("verify-release", "Verify both ZIPs and the exact checksum file"),
    ]:
        builder = commands.add_parser(name, help=help_text)
        builder.add_argument("directory", type=Path)
        builder.add_argument("--tag")
    for name, kind in [("verify", "portable"), ("verify-codex", "Codex")]:
        verifier = commands.add_parser(name, help=f"Compare a {kind} ZIP with this checkout")
        verifier.add_argument("archive", type=Path)
    args = parser.parse_args()
    version, payload = inventory(ROOT, refresh=args.command == "refresh", tag=getattr(args, "tag", None))
    if args.command == "build":
        print(build(args.directory, version, payload))
    elif args.command in ("release", "verify-release"):
        release(args.directory, version, payload, verify_only=args.command == "verify-release")
        print(args.directory / "SHA256SUMS")
    elif args.command in ("verify", "verify-codex"):
        if args.command == "verify-codex":
            payload = codex_package.files(version, payload)
        print(digest(verified_bytes(args.archive, payload)), args.archive.name)
    else:
        print(f"InvestOrch Skills {version}, {len(payload)} release files")


if __name__ == "__main__":
    main()
