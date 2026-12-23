#!/usr/bin/env python3
"""Rebuilds the repo indexes from the .debs in debs/.

    python3 update.py

Writes Packages (+ .gz, .bz2, .xz), Release, and each package's depiction.json / web depiction
from depictions/<package>/info.json. Commit and push afterwards; GitHub Pages serves the folder.
"""
import bz2, gzip, hashlib, io, json, lzma, os, tarfile, html

ROOT = os.path.dirname(os.path.abspath(__file__))
URL = "https://scenegore.github.io/repo/"
ORIGIN = "scenegore's repo"
DESCRIPTION = "MusicStuff and other tweaks for iOS 16 (rootless)"


def ar_members(data):
    assert data[:8] == b"!<arch>\n", "not a .deb"
    pos = 8
    while pos < len(data):
        name = data[pos:pos + 16].decode().strip().rstrip("/")
        size = int(data[pos + 48:pos + 58].decode().strip())
        pos += 60
        yield name, data[pos:pos + size]
        pos += size + (size % 2)


def control_of(deb):
    for name, body in ar_members(deb):
        if name.startswith("control.tar"):
            with tarfile.open(fileobj=io.BytesIO(body)) as t:
                for m in t.getmembers():
                    if m.name.lstrip("./") == "control":
                        return t.extractfile(m).read().decode().strip()
    raise SystemExit("no control file")


def parse(text):
    fields = {}
    for line in text.splitlines():
        if line[:1] in (" ", "\t") and fields:
            k = list(fields)[-1]
            fields[k] += "\n" + line
        elif ":" in line:
            k, v = line.split(":", 1)
            fields[k.strip()] = v.strip()
    return fields


def vkey(v):
    return [int(x) if x.isdigit() else x for x in v.replace("-", ".").split(".")]


def main():
    entries, newest = [], {}
    for f in sorted(os.listdir(os.path.join(ROOT, "debs"))):
        if not f.endswith(".deb"):
            continue
        data = open(os.path.join(ROOT, "debs", f), "rb").read()
        c = parse(control_of(data))
        pkg = c["Package"]
        dep = f"{URL}depictions/{pkg}/"
        if os.path.isdir(os.path.join(ROOT, "depictions", pkg)):
            c.setdefault("Depiction", dep)
            c.setdefault("SileoDepiction", dep + "depiction.json")
            c.setdefault("Icon", dep + "icon.png")
        c["Filename"] = f"debs/{f}"
        c["Size"] = str(len(data))
        c["MD5sum"] = hashlib.md5(data).hexdigest()
        c["SHA1"] = hashlib.sha1(data).hexdigest()
        c["SHA256"] = hashlib.sha256(data).hexdigest()
        entries.append("\n".join(f"{k}: {v}" for k, v in c.items()))
        if pkg not in newest or vkey(c["Version"]) > vkey(newest[pkg]["Version"]):
            newest[pkg] = c

    packages = ("\n\n".join(entries) + "\n").encode()
    files = {"Packages": packages, "Packages.gz": gzip.compress(packages, mtime=0),
             "Packages.bz2": bz2.compress(packages), "Packages.xz": lzma.compress(packages)}
    for name, body in files.items():
        open(os.path.join(ROOT, name), "wb").write(body)

    release = [f"Origin: {ORIGIN}", f"Label: {ORIGIN}", "Suite: stable", "Version: 1.0", "Codename: ios",
               "Architectures: iphoneos-arm64", "Components: main", f"Description: {DESCRIPTION}"]
    for title, fn in (("MD5Sum", hashlib.md5), ("SHA1", hashlib.sha1), ("SHA256", hashlib.sha256)):
        release.append(f"{title}:")
        for name, body in files.items():
            release.append(f" {fn(body).hexdigest()} {len(body)} {name}")
    open(os.path.join(ROOT, "Release"), "w").write("\n".join(release) + "\n")

    for pkg, c in newest.items():
        folder = os.path.join(ROOT, "depictions", pkg)
        info_path = os.path.join(folder, "info.json")
        if os.path.exists(info_path):
            write_depictions(folder, json.load(open(info_path)), c)
    print("packages:", ", ".join(f"{p} {c['Version']}" for p, c in newest.items()))


def write_depictions(folder, info, c):
    pkg = c["Package"]
    base = f"{URL}depictions/{pkg}/"
    shots = [{"url": base + "screenshots/" + s["file"], "accessibilityText": s["caption"]} for s in info.get("screenshots", [])]
    changes = []
    for ch in info["changelog"]:
        changes += [{"class": "DepictionSubheaderView", "title": ch["version"], "useBoldText": True, "useBottomMargin": False},
                    {"class": "DepictionMarkdownView", "markdown": "\n".join("- " + x for x in ch["changes"]), "useSpacing": False}]
    details = ([{"class": "DepictionScreenshotsView", "itemCornerRadius": 14, "itemSize": "{160, 346}", "screenshots": shots}] if shots else []) + [
        {"class": "DepictionMarkdownView", "markdown": info["intro"] + "\n\n" + "\n".join("- " + x for x in info["features"]), "useSpacing": True},
        {"class": "DepictionSeparatorView"},
        {"class": "DepictionHeaderView", "title": "Information"},
        {"class": "DepictionTableTextView", "title": "Version", "text": c["Version"]},
        {"class": "DepictionTableTextView", "title": "Compatibility", "text": info["compatibility"]},
        {"class": "DepictionTableTextView", "title": "Author", "text": c.get("Author", "")},
    ] + ([{"class": "DepictionTableButtonView", "title": "Source code", "action": info["source"], "openExternal": True}] if info.get("source") else []) + [
        {"class": "DepictionSeparatorView"},
        {"class": "DepictionHeaderView", "title": "Credits"},
        {"class": "DepictionMarkdownView", "markdown": info["credits"], "useSpacing": True},
    ]
    depiction = {
        "minVersion": "0.1", "class": "DepictionTabView",
        "tintColor": info.get("tint", "#FA2D48"),
        "tabs": [{"tabname": "Details", "class": "DepictionStackView", "views": details},
                 {"tabname": "Changelog", "class": "DepictionStackView", "views": changes}],
    }
    if shots: depiction["headerImage"] = shots[0]["url"]
    json.dump(depiction, open(os.path.join(folder, "depiction.json"), "w"), indent=2, ensure_ascii=False)

    e = html.escape
    md = lambda s: "".join(f"<p>{e(p)}</p>" for p in s.split("\n\n"))
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(c['Name'])}</title><link rel="stylesheet" href="../../style.css"></head>
<body><main>
<header class="pkg"><img src="icon.png" alt=""><div><h1>{e(c['Name'])}</h1><p class="muted">Version {e(c['Version'])} · {e(info['compatibility'])}</p></div></header>
<div class="shots">{''.join(f'<img src="screenshots/{e(s["file"])}" alt="{e(s["caption"])}">' for s in info.get('screenshots', []))}</div>
<section>{md(info['intro'])}<ul>{''.join(f'<li>{e(x)}</li>' for x in info['features'])}</ul></section>
<h2>What's new in {e(info['changelog'][0]['version'])}</h2><ul>{''.join(f'<li>{e(x)}</li>' for x in info['changelog'][0]['changes'])}</ul>
<h2>Credits</h2>{md(info['credits'])}
{f'<p><a href="{e(info["source"])}">Source code on GitHub</a></p>' if info.get('source') else ''}
</main></body></html>
"""
    open(os.path.join(folder, "index.html"), "w").write(page)


if __name__ == "__main__":
    main()
