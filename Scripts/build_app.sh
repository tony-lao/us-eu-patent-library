#!/bin/bash
set -euo pipefail

project="$(cd "$(dirname "$0")/.." && pwd)"
cd "$project"
build_dir="$project/.build"
mkdir -p "$build_dir"

python3 -B Scripts/build_references.py
python3 -B Scripts/build_case_dataset.py

developer_dir_choice="$(xcode-select -p)"
sdk_path="$(xcrun --sdk macosx --show-sdk-path)"
native_arch="$(uname -m)"
compiler_flags=(-swift-version 5 -target "$native_arch-apple-macosx14.0")
module_cache="$build_dir/modules"

# An older CLT install can retain a duplicate SwiftBridging map.
# Mask only that file for the compiler invocation.
bridge_dir="$developer_dir_choice/usr/include/swift"
if [[ -f "$bridge_dir/module.modulemap" && -f "$bridge_dir/bridging.modulemap" ]] \
   && /usr/bin/grep -q 'module SwiftBridging' "$bridge_dir/module.modulemap" \
   && /usr/bin/grep -q 'module SwiftBridging' "$bridge_dir/bridging.modulemap"; then
    toolchain_dir="$build_dir/toolchain"
    mkdir -p "$toolchain_dir"
    python3 -B - "$toolchain_dir" "$bridge_dir/module.modulemap" <<'PY'
import json
from pathlib import Path
import sys

directory, legacy_map = Path(sys.argv[1]), sys.argv[2]
replacement = directory / "empty.modulemap"
replacement.write_text("// The active module map is bridging.modulemap.\n")
overlay = {
    "version": 0, "case-sensitive": True, "use-external-names": False,
    "roots": [{"type": "file", "name": legacy_map, "external-contents": str(replacement)}],
}
(directory / "overlay.json").write_text(json.dumps(overlay))
PY
    compiler_flags+=(-Xfrontend -vfsoverlay -Xfrontend "$toolchain_dir/overlay.json"
                     -Xcc -ivfsoverlay -Xcc "$toolchain_dir/overlay.json")
    if [[ -d "$developer_dir_choice/SDKs/MacOSX14.5.sdk" ]]; then
        sdk_path="$developer_dir_choice/SDKs/MacOSX14.5.sdk"
        module_cache="$build_dir/modules145"
    fi
fi
compiler_flags+=(-sdk "$sdk_path" -module-cache-path "$module_cache")

staging="$(mktemp -d "$build_dir/release.XXXXXXXX")"
trap 'rm -rf -- "$staging"' EXIT
bundle_name="美欧专利法规与判例库.app"
bundle="$staging/$bundle_name"
resources="$bundle/Contents/Resources"
mkdir -p "$bundle/Contents/MacOS" "$resources"

swift_sources=()
for source in Sources/PatentPractice/*.swift; do
    case "${source##*/}" in
        Models.swift|Progress.swift|Quiz.swift|Screens.swift) continue ;;
    esac
    swift_sources+=("$source")
done
xcrun --sdk macosx swiftc "${compiler_flags[@]}" -O -whole-module-optimization -parse-as-library \
    -o "$bundle/Contents/MacOS/PatentPractice" "${swift_sources[@]}"
xcrun --sdk macosx swiftc "${compiler_flags[@]}" -o "$staging/draw-icon" Scripts/DrawIcon.swift
"$staging/draw-icon" "$staging/icon.png"
for icon_size in 16 32 64 128 256 512 1024; do
    sips -s format png -z "$icon_size" "$icon_size" "$staging/icon.png" \
        --out "$staging/icon-$icon_size.png" >/dev/null
done
python3 -B - "$staging" "$resources/AppIcon.icns" <<'PY'
from pathlib import Path
import struct
import sys

source, output = map(Path, sys.argv[1:])
sizes = [(b"icp4", 16), (b"icp5", 32), (b"icp6", 64), (b"ic07", 128),
         (b"ic08", 256), (b"ic09", 512), (b"ic10", 1024), (b"ic11", 32),
         (b"ic12", 64), (b"ic13", 256), (b"ic14", 512)]
chunks = []
for tag, size in sizes:
    image = (source / f"icon-{size}.png").read_bytes()
    if not image.startswith(b"\x89PNG\r\n\x1a\n") or struct.unpack_from(">II", image, 16) != (size, size):
        raise ValueError(f"Invalid {size}-pixel icon representation.")
    chunks += [tag + struct.pack(">I", 8 + len(image)) + image]
body = b"".join(chunks)
output.write_bytes(b"icns" + struct.pack(">I", 8 + len(body)) + body)
PY

cp "Scripts/Info.plist" "$bundle/Contents/Info.plist"
cp "Sources/PatentPractice/Resources/References.json" "$resources/References.json"
cp "Sources/PatentPractice/Resources/Precedents.json" "$resources/Precedents.json"
cp "Data/catalogs/us_ptab_catalog.json" "$resources/PTABDecisions.json"
mkdir -p "$resources/InvalidationData"
cp "Data/schema/topics.json" "$resources/InvalidationData/topics.json"
cp "Data/cases/cn.json" "$resources/InvalidationData/cn.json"
cp "Data/cases/us.json" "$resources/InvalidationData/us.json"
cp "Data/cases/eu.json" "$resources/InvalidationData/eu.json"
cp "Data/exports/all_cases_merged.jsonl" "$resources/InvalidationData/all_cases_merged.jsonl"
cp "Data/schema/taxonomy.json" "$resources/InvalidationData/taxonomy.json"
mkdir -p "$resources/Fulltext"
if [[ -f Data/fulltext/manifest.json ]]; then
    cp Data/fulltext/manifest.json "$resources/Fulltext/manifest.json"
    cp Data/fulltext/*.js "$resources/Fulltext/"
fi
python3 -B - "$resources" <<'PY'
import hashlib
import json
from pathlib import Path
import shutil
import sys

originals = Path("Content/Originals")
index = originals / "Index.json"
destination = Path(sys.argv[1]) / "Originals"
destination.mkdir()
catalogue = json.loads(index.read_text(encoding="utf-8"))
for doc in catalogue["documents"]:
    name = doc["fileName"]
    if Path(name).name != name or not name.endswith(".pdf"):
        raise ValueError(f"Invalid PDF file name: {name}")
    source = originals / name
    if hashlib.sha256(source.read_bytes()).hexdigest() != doc["sha256"]:
        raise ValueError(f"{name} has changed since the citation anchors were indexed.")
    shutil.copy2(source, destination / name)
shutil.copy2(index, destination / index.name)
PY
xcrun --sdk macosx swiftc "${compiler_flags[@]}" -O -o "$staging/index-pdf-search" Scripts/IndexPDFSearch.swift
"$staging/index-pdf-search" "$resources/Originals" "$build_dir/pdf-search-v1"
codesign --force --sign - "$bundle"
codesign --verify --strict "$bundle"

output="$project/$bundle_name"
backup=""
if [[ -e "$output" ]]; then
    backup="$(mktemp -d "$build_dir/previous.XXXXXXXX")"
    mv "$output" "$backup/"
fi
if ! mv "$bundle" "$output"; then
    if [[ -n "$backup" ]]; then
        mv "$backup/$bundle_name" "$output"
    fi
    exit 1
fi
printf '%s\n' "$output"
