#!/usr/bin/env python3
"""Download the CEEW Mathura/Bareilly smart meter dataset (Harvard Dataverse,
doi:10.7910/DVN/GOCHJH, CC0 1.0) with plain public HTTP requests only.

Run with:  python3 -I fetch_ceew.py /tmp/realdata/raw

Safety rules built in:
  * Stops if the dataset's licence is not CC0 / CC BY, or if it carries
    extra terms of use / terms of access.
  * Skips restricted files; stops if a download needs a guestbook or login
    (HTTP 401/403/400 from the access API). It never fills a guestbook.
  * Stops if the total size is over 1.5 GB.
  * Writes MANIFEST.tsv (file id, name, bytes, sha256) next to the files.
Nothing downloaded is executed; files are only written to disk.
"""
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request

BASE = "https://dataverse.harvard.edu"
DOI = "doi:10.7910/DVN/GOCHJH"
MAX_BYTES = int(1.5 * 1024 ** 3)
UA = {"User-Agent": "research-data-fetch/1.0"}


def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def main(outdir):
    os.makedirs(outdir, exist_ok=True)
    if os.listdir(outdir):
        print(f"WARNING: {outdir} is not empty; existing files are kept and skipped by name.")
    meta = get_json(f"{BASE}/api/datasets/:persistentId/?persistentId={DOI}")
    with open(os.path.join(outdir, "_dataverse_metadata.json"), "w") as f:
        json.dump(meta, f, indent=1)
    v = meta["data"]["latestVersion"]

    # --- licence / terms checks -------------------------------------------
    lic = v.get("license")
    lic_name = lic.get("name") if isinstance(lic, dict) else str(lic)
    lic_uri = lic.get("uri") if isinstance(lic, dict) else ""
    print("Licence:", lic_name, lic_uri)
    if not lic_name or not any(k in lic_name.upper() for k in ("CC0", "CC BY", "CC-BY")):
        sys.exit(f"STOP: licence is '{lic_name}', not CC0/CC BY. Not downloading.")
    for k in ("termsOfUse", "termsOfAccess", "confidentialityDeclaration",
              "specialPermissions", "restrictions", "conditions", "disclaimer"):
        if v.get(k):
            sys.exit(f"STOP: dataset has '{k}': {str(v[k])[:300]!r}. Read and decide manually.")
    if v.get("fileAccessRequest") and any(fm.get("restricted") for fm in v.get("files", [])):
        print("Note: some files are restricted and need an access request; they will be skipped.")

    files = []
    for fm in v.get("files", []):
        df = fm["dataFile"]
        if fm.get("restricted") or df.get("restricted"):
            print("SKIP restricted:", df.get("filename"))
            continue
        name = df.get("originalFileName") or df["filename"]
        size = df.get("originalFileSize") or df.get("filesize") or 0
        files.append((df["id"], name, int(size), bool(df.get("originalFileName"))))
    total = sum(s for _, _, s, _ in files)
    print(f"{len(files)} public files, about {total/1e6:.0f} MB")
    for fid, name, size, _ in files:
        print(f"  {fid}\t{size/1e6:9.1f} MB\t{name}")
    if total > MAX_BYTES:
        sys.exit("STOP: total size over 1.5 GB. Not downloading.")

    man = open(os.path.join(outdir, "MANIFEST.tsv"), "a")
    for fid, name, size, has_orig in files:
        safe = os.path.basename(name).replace("/", "_")
        dest = os.path.join(outdir, safe)
        if os.path.exists(dest):
            print("exists, skipping:", safe)
            continue
        url = f"{BASE}/api/access/datafile/{fid}" + ("?format=original" if has_orig else "")
        req = urllib.request.Request(url, headers=UA)
        try:
            with urllib.request.urlopen(req, timeout=600) as r, open(dest + ".part", "wb") as out:
                h = hashlib.sha256()
                n = 0
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    out.write(b); h.update(b); n += len(b)
                    if n > MAX_BYTES:
                        sys.exit("STOP: a single file passed 1.5 GB.")
        except urllib.error.HTTPError as e:
            if os.path.exists(dest + ".part"):
                os.remove(dest + ".part")
            sys.exit(f"STOP: HTTP {e.code} on {safe}. A guestbook, login or terms "
                     f"step may be required. Not working around it.")
        os.replace(dest + ".part", dest)
        man.write(f"{fid}\t{safe}\t{n}\t{h.hexdigest()}\n"); man.flush()
        print(f"ok {safe} {n/1e6:.1f} MB sha256={h.hexdigest()[:16]}...")
    man.close()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/realdata/raw")
