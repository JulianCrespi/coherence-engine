"""Build the official Neo4j Browser and a read-only Relate archive for Pages."""

from gzip import GzipFile
from hashlib import file_digest
import json
from pathlib import Path, PurePosixPath
import re
from shutil import copyfile, copyfileobj
from struct import pack
from subprocess import run
from tarfile import open as open_tar
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from zlib import crc32

from coherence_engine.browser_layout import (
    BROWSER_APP, LAYOUT_VERSION, apply_manual_placement, corresponding_source_patch,
)


UPSTREAM = {
    "neo4j-browser-ce-2025.8.0.jar":
        "9cab57e5a87ff078f036b6a389def8cb90a3d5f887119202c10810fc509a9187",
    "neo4j-browser-source.tar.gz":
        "0fa582c06a8b3d3e74f87826043d2aeed6ca22b91cc4b4a331c64abea6b04e86",
    "relate-relate-wasm-1.5.0.tgz":
        "e9a50713fa006a5d57601151a59697db828d24205d77616e84e39f7e981a6b98",
    "relate-license.txt":
        "64bba3e697b863171013eb3d942a67615d6c9383c4fcf0fc4abb994040e71dc4",
}
# Paths from a verified JSON clone, without the CLI's host lock files.
SNAPSHOT_FILES = ("graph.json", "manifest.json", "wal/00000001.log", ".relate/schema/schema.cypher")
SCRIPTS = re.compile(r'<script src="([^"]+)"></script>')


def add_browser_questions(html):
    """Install native saved questions before the official Browser reads local storage."""
    additions = """<style>
[data-testid="savedScriptsFolder-Aster Harbor questions"] [data-testid^="scriptTitle-"] {
  white-space: normal; overflow-wrap: anywhere; line-height: 1.35;
}
</style>
<script src="../archive-questions.js?v=graph-showcase-1"></script>
<script src="../install-browser-questions.js?v=graph-showcase-1"></script>
"""
    return html.replace("</head>", additions + "</head>", 1)


def add_startup_status(html, *, local=False):
    """Wait for the pinned workbench to connect before exposing its Run button."""
    if html.count('<div id="mount">') != 1:
        if local:
            return html
        raise ValueError("Neo4j Browser mount differs from the pinned distribution.")
    message = "Connecting to local Relate…" if local else "Loading the Aster Harbor archive…"
    controls = ('<button type="button" id="show-connection">Show connection controls</button>'
                if local else "")
    status = (f'<aside id="browser-startup"><p id="archive-progress" role="status">{message}</p>'
              f'{controls}</aside><div id="mount" inert>')
    html = html.replace('<div id="mount">', status)
    html = html.replace("</head>", '<link rel="stylesheet" href="../browser-startup.css"></head>', 1)
    if local:
        html = html.replace("</body>", '<script src="../local-browser-startup.js"></script></body>', 1)
    return html


def verify_upstream(downloads):
    for filename, expected in UPSTREAM.items():
        with (downloads / filename).open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != expected:
                raise ValueError(f"Unexpected upstream checksum for {filename}.")


def bundle_archive(output, store, relate_cli):
    version = run([relate_cli, "--version"], check=True, capture_output=True, text=True).stdout
    if version.splitlines()[0] != "Relate v1.5.0":
        raise ValueError("Use Relate 1.5.0 to export the browser archive.")
    with TemporaryDirectory(prefix="coherence-browser-") as temporary:
        clone = Path(temporary) / "archive"
        run([relate_cli, "clone", "--to-snapshot-format", "json", str(store), str(clone)], check=True)
        # Relate 1.5.0 OPFS catalog, ADR-0145. Paths map to zero-based slot IDs.
        catalog = bytearray(b"MDBOPF01" + pack("<II", 1, len(SNAPSHOT_FILES)))
        for slot, filename in enumerate(SNAPSHOT_FILES):
            path = filename.encode("utf-8")
            catalog.extend(pack("<II", slot, len(path)) + path)
            with (clone / filename).open("rb") as source:
                with GzipFile(output / f"slot-{slot:02d}.gz", "wb", mtime=0) as compressed:
                    copyfileobj(source, compressed)
        with GzipFile(output / "catalog.gz", "wb", mtime=0) as compressed:
            compressed.write(catalog + pack("<I", crc32(catalog)))


def bundle_upstream(output, downloads):
    with ZipFile(downloads / "neo4j-browser-ce-2025.8.0.jar") as jar:
        for name in jar.namelist():
            if not name.startswith("browser/") or name.endswith("/"):
                continue
            path = PurePosixPath(name.removeprefix("browser/"))
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("Invalid path in the Neo4j Browser distribution.")
            target = output / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with jar.open(name) as source, target.open("wb") as destination:
                if path.as_posix() == BROWSER_APP:
                    destination.write(apply_manual_placement(source.read()))
                else:
                    copyfileobj(source, destination)
    (output / "manual-node-placement.patch").write_text(corresponding_source_patch(), encoding="utf-8")
    copyfile(downloads / "neo4j-browser-source.tar.gz", output / "neo4j-browser-source.tar.gz")
    (output / "relate").mkdir()
    with open_tar(downloads / "relate-relate-wasm-1.5.0.tgz", "r:gz") as archive:
        module = archive.extractfile("package/relate.js").read().decode("utf-8")
        # The default adapter opens OPFS handles. This replacement serves only the packaged slots.
        imports = re.findall(r'from ["\'](\./snippets/[^"\']+/js/opfs\.js)["\']', module)
        if len(set(imports)) != 1:
            raise ValueError("Relate WASM storage import differs from the pinned runtime.")
        module = module.replace(imports[0], "../archive-slots.js")
        (output / "relate" / "relate.js").write_text(module, encoding="utf-8")
        with archive.extractfile("package/relate_bg.wasm") as source:
            with (output / "relate" / "relate_bg.wasm").open("wb") as target:
                copyfileobj(source, target)
    copyfile(downloads / "relate-license.txt", output / "relate" / "LICENSE")


def bundle_browser(output, store, downloads, relate_cli, viewer):
    verify_upstream(downloads)
    output.mkdir()
    bundle_upstream(output, downloads)
    bundle_archive(output, store, relate_cli)
    for asset in ("archive-worker.js", "bolt-worker-adapter.js", "connect-archive.js", "packstream.js"):
        copyfile(viewer / asset, output / asset)
    copyfile(viewer / "virtual-slots.js", output / "archive-slots.js")
    copyfile(viewer / "notices.txt", output / "COHERENCE-NOTICES.txt")
    (output / "discovery.json").write_text(json.dumps({
        "bolt_direct": "bolt://archive.coherence.invalid:7687",
        "neo4j_version": "5.26.0",
        "neo4j_edition": "community",
    }), encoding="utf-8")

    index = output / "index.html"
    html = index.read_text(encoding="utf-8")
    scripts = SCRIPTS.findall(html)
    if len(scripts) != 4 or not scripts[-1].startswith("app-"):
        raise ValueError("Neo4j Browser entry points differ from the pinned distribution.")
    scripts[-1] += "?layout=" + LAYOUT_VERSION
    # Keep the official asset execution order after installing the archive transport.
    loader = f'import "./connect-archive.js?v={LAYOUT_VERSION}";\nconst assets = ' + json.dumps(scripts) + ";\n"
    loader += """for (const source of assets) {
  const script = document.createElement("script");
  script.src = source;
  script.async = false;
  document.body.append(script);
}
"""
    (output / "load-browser.js").write_text(loader, encoding="utf-8")
    html = SCRIPTS.sub("", html)
    html = add_startup_status(html)
    html = html.replace("<head>", """<head>
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; connect-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; font-src 'self' data:; img-src 'self' data: blob:; worker-src 'self' blob:; object-src 'none'">
""")
    html = html.replace("</body>", f'<script type="module" src="load-browser.js?v={LAYOUT_VERSION}"></script></body>')
    index.write_text(add_browser_questions(html), encoding="utf-8")
