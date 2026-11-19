#!/usr/bin/env python3
"""Fetch the publishers' PDF files without rewriting their contents."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
import re
import subprocess
import sys
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "Content" / "Originals"
ALLOWED = {
    "www.uspto.gov", "uscode.house.gov", "www.epo.org", "link.epo.org",
    "www.wipo.int", "patentscope2.wipo.int", "patentscope.wipo.int", "www.uscourts.gov", "cand.uscourts.gov",
    "www.gesetze-im-internet.de", "www.bundespatentgericht.de",
    "www.govinfo.gov", "www.supremecourt.gov", "www.cafc.uscourts.gov",
    "www.unified-patent-court.org", "www.unifiedpatentcourt.org",
}


def fetch(row):
    name, _, _, _, urls = row.split("|")
    if not re.fullmatch(r"[a-z0-9-]+", name):
        raise ValueError(f"Invalid document ID: {name}")
    output = FOLDER / f"{name}.pdf"
    if output.is_file():
        return True, f"{name}: already present"
    issues = []
    for url in urls.split("~"):
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.hostname not in ALLOWED or parsed.username:
            raise ValueError(f"Unexpected publisher URL: {url}")
        with NamedTemporaryFile(dir=FOLDER, prefix=f".{name}-", suffix=".download", delete=False) as file:
            temporary = Path(file.name)
        try:
            response = subprocess.run(
                ["/usr/bin/curl", "--proto", "=https", "--proto-redir", "=https", "--location",
                 "--fail", "--silent", "--show-error", "--connect-timeout", "12", "--max-time", "60",
                 "--retry", "1", "--retry-all-errors", "--retry-delay", "1", "--output", str(temporary),
                 "--write-out", "%{url_effective}", url],
                check=True, capture_output=True, text=True,
            )
            if urlsplit(response.stdout).hostname not in ALLOWED:
                raise ValueError(f"Unexpected publisher redirect: {response.stdout}")
            if parsed.path.endswith(".zip"):
                with ZipFile(temporary) as archive:
                    members = [item for item in archive.infolist() if item.filename.lower().endswith(".pdf")]
                    if len(members) != 1 or members[0].file_size > 100_000_000:
                        raise ValueError("Expected one official PDF in the release archive")
                    data = archive.read(members[0])
                temporary.write_bytes(data)
            with temporary.open("rb") as downloaded:
                if downloaded.read(5) != b"%PDF-":
                    raise ValueError("The response is not a PDF")
            temporary.replace(output)
            return True, f"{name}: {output.stat().st_size:,} bytes"
        except (BadZipFile, ValueError, OSError, subprocess.CalledProcessError) as error:
            issues.append(getattr(error, "stderr", None) or str(error))
        finally:
            temporary.unlink(missing_ok=True)
    return False, f"{name}: unavailable ({'; '.join(issues)})"


def main():
    names = set(sys.argv[1:])
    rows = [line for line in (ROOT / "Content" / "Documents.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")]
    known = {row.split("|", 1)[0] for row in rows}
    if unknown := names - known:
        print(f"Unknown document IDs: {', '.join(sorted(unknown))}", file=sys.stderr)
        return 1
    if names:
        rows = [row for row in rows if row.split("|", 1)[0] in names]

    FOLDER.mkdir(parents=True, exist_ok=True)
    all_downloaded = True
    with ThreadPoolExecutor(max_workers=8) as pool:
        for success, result in pool.map(fetch, rows):
            print(result, file=sys.stdout if success else sys.stderr, flush=True)
            all_downloaded &= success
    return 0 if all_downloaded else 1


if __name__ == "__main__":
    raise SystemExit(main())
