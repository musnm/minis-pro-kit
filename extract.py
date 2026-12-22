#!/usr/bin/env python3
"""Rebuild `ios-only.patch` from the public minis-ci-build feature.patch.

The source patch (github.com/3173270152/minis-ci-build `feature.patch`) is
OpenMinis 1.15 plus a large iOS delta (iOS 14 compat, JIT substrate, device
shell, permission V2, tool loading, prompt-cache optimizations). It also
renames the app to "Minis Pro" and adds an AboutView contributor block.

This script produces the same delta WITHOUT those two things:

  1. uses a clean OpenMinis 1.15 checkout (git clone --branch 1.15)
  2. `git apply --binary feature.patch`
  3. strips every "Minis Pro" rename (→ "Minis") and the contributor block
     (AboutView, minis-pro-contributor.jpg, pbxproj refs, tools/brand_rename.py)
  4. re-emits the result as one `git diff --cached --binary` patch

Usage:
    python3 extract.py APP_DIR [--feature-patch URL|PATH] [--out ios-only.patch]

APP_DIR must be a clean `git clone --branch 1.15` of OpenMinis.
Requires: git + Python 3.8 (standard library only).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request

FEATURE_PATCH_URL = (
    "https://raw.githubusercontent.com/3173270152/minis-ci-build/main/feature.patch"
)
EXPECTED_BASE = "6eda552"  # OpenMinis tag 1.15 (Merge pull request #491)

# The patch touches 398 files; only these top-level paths belong to the
# iOS-only result. Android was reverted to 1.14 in the upstream patch and is
# deliberately excluded; .gitignore / THIRD_PARTY_LICENSES.md / scripts stay
# exactly as the upstream patch left them (only the android-only script is
# dropped, see EXCLUDE_FILES).
KEEP_PREFIXES = (
    "src/ios/",
    "deps/spm/",
    "patches/",
    "tools/",
    "docs/",
    "scripts/",
    ".gitignore",
    "THIRD_PARTY_LICENSES.md",
    "Makefile",
    "THEOS.md",
    "control",
    "layout/",
    "deps/build_ish.sh",
)
# Android is out of scope ("安卓不用管") — the only android file in scripts/.
EXCLUDE_FILES = {"scripts/check_android_locale.py"}
TEXT_EXT = (".swift", ".plist", ".pbxproj", ".m", ".h", ".py", ".md",
            ".txt", ".strings", ".sh", ".yml", ".yaml", ".json", ".js")
BINARY_EXT = (".png", ".jpg", ".pdf", ".zip", ".apk", ".onnx", ".pcm",
              ".tiktoken", ".xcstrings")


def run(cmd, check=True):
    line = " ".join(cmd) if isinstance(cmd, list) else cmd
    print("+", line if len(line) < 300 else line[:300] + " …")
    return subprocess.run(
        cmd, check=check, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    ).stdout


def git_show(app, path):
    """File bytes at HEAD (the pristine 1.15)."""
    return subprocess.run(
        ["git", "-C", app, "show", f"HEAD:{path}"],
        check=True, stdout=subprocess.PIPE,
    ).stdout.decode("utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("app", help="clean OpenMinis 1.15 clone")
    ap.add_argument("--feature-patch", default=FEATURE_PATCH_URL,
                    help="path or URL of the upstream feature.patch")
    ap.add_argument("--out", default="ios-only.patch")
    args = ap.parse_args()

    app = os.path.abspath(args.app)
    if not os.path.isdir(os.path.join(app, ".git")):
        sys.exit(f"{app} is not a git clone")

    head = run(["git", "-C", app, "rev-parse", "--short", "HEAD"]).strip()
    if not head.startswith(EXPECTED_BASE[:6]):
        print(f"warning: HEAD {head} is not the 1.15 tag ({EXPECTED_BASE}) — continuing")
    if run(["git", "-C", app, "status", "--porcelain"]).strip():
        sys.exit(f"{app} is dirty; use a clean clone")

    # The upstream patch carries 80 "old mode 100755 / new mode 100644" hunks
    # (the author's checkout had lost the exec bits). On Linux (core.filemode
    # = true) those would end up in the output patch and make scripts
    # non-executable; ignore mode changes so the output is the same on every
    # filesystem.
    run(["git", "-C", app, "config", "core.filemode", "false"])

    # ------------------------------------------------------------------ apply
    if re.match(r"https?://", args.feature_patch):
        local = os.path.join(os.path.dirname(app), "feature.patch")
        print("downloading", args.feature_patch)
        urllib.request.urlretrieve(args.feature_patch, local)
    else:
        local = os.path.abspath(args.feature_patch)
    run(["git", "-C", app, "apply", "--binary", "--whitespace=nowarn", local])

    # ------------------------------------------ strip: "Minis Pro" -> "Minis"
    # The rename was string-level (Info.plist, pbxproj, ~30 Swift files,
    # xcstrings keys, control files, helper scripts). One substitution over
    # every text file in the kept paths undoes it.
    n = 0
    for pref in KEEP_PREFIXES:
        base = os.path.join(app, pref)
        if os.path.isfile(base):
            files = [base]
        else:
            files = [os.path.join(r, f) for r, _d, fs in os.walk(base) for f in fs]
        for p in files:
            base_fn = os.path.basename(p)
            if p.endswith(BINARY_EXT):
                continue
            if "." in base_fn and not p.endswith(TEXT_EXT):
                continue  # extension-less files (control) count as text
            try:
                s = open(p, "r", encoding="utf-8").read()
            except (UnicodeDecodeError, OSError):
                continue
            if "Minis Pro" in s:
                n += s.count("Minis Pro")
                open(p, "w", encoding="utf-8").write(s.replace("Minis Pro", "Minis"))
    print(f"strip: {n} 'Minis Pro' occurrences -> 'Minis'")

    # tools/brand_rename.py IS the rename tool (its table is the Minis→Minis Pro
    # pairs) — it only exists to apply the rename we are stripping.
    br = os.path.join(app, "tools", "brand_rename.py")
    if os.path.exists(br):
        os.remove(br)
        print("strip: removed tools/brand_rename.py (the rename tool)")

    # ------------------------------- strip: contributor artwork in pbxproj
    pbx = os.path.join(app, "src/ios/Minis.xcodeproj/project.pbxproj")
    s = open(pbx, "r", encoding="utf-8").read()
    open(pbx, "w", encoding="utf-8").write(
        "\n".join(ln for ln in s.split("\n") if "minis-pro-contributor" not in ln))
    jpg = os.path.join(app, "src/ios/Resources/minis-pro-contributor.jpg")
    if os.path.exists(jpg):
        os.remove(jpg)

    # ----------------------------------------- strip: Info.plist back to 1.15
    # The patch renamed CFBundleDisplayName/CFBundleName and added 3 URL
    # schemes for StikDebug. The schemes belong to the JIT feature — keep
    # them — but the plist as a whole is taken from the patched tree except
    # for the two name keys.
    plist_path = os.path.join(app, "src/ios/Info.plist")
    pl = open(plist_path, "r", encoding="utf-8").read()
    up_pl = git_show(app, "src/ios/Info.plist")
    # revert the name keys only (the LSApplicationQueriesSchemes addition is a
    # real JIT feature and must stay)
    for key in ("CFBundleDisplayName", "CFBundleName"):
        m = re.search(rf"<key>{key}</key>\s*<string>[^<]*</string>", pl)
        m2 = re.search(rf"<key>{key}</key>\s*<string>[^<]*</string>", up_pl)
        if m and m2:
            pl = pl[:m.start()] + m2.group(0) + pl[m.end():]
    open(plist_path, "w", encoding="utf-8").write(pl)

    # ------------------------------------------ strip: AboutView contributor
    # Rebuild from the 1.15 file plus only the iOS-14 API migrations the port
    # applied to this screen.
    up = git_show(app, "src/ios/Views/Settings/AboutView.swift")
    new = up
    for a, b in (
        (".foregroundStyle(.secondary)", ".foregroundColor(.secondary)"),
        (".foregroundStyle(.tertiary)", ".foregroundColor(Color(UIColor.tertiaryLabel))"),
        (".foregroundStyle(Color(UIColor.label))", ".foregroundColor(Color(UIColor.label))"),
        (".textSelection(.enabled)", ".compatTextSelection(.enabled)"),
        ('Section("Links") {', 'Section(header: Text(LKey("Links"))) {'),
        ('.navigationTitle("About")', '.navigationTitle(LKey("About"))'),
        ('Text("Minis")', 'Text(AppLocalized("Minis"))'),
        ('Text("GitHub Repository")', 'Text(AppLocalized("GitHub Repository"))'),
        ('Text("Report an Issue")', 'Text(AppLocalized("Report an Issue"))'),
        ('Text("Minis is Your Fully Local, Fully Private On-Device Agent.")',
         'Text(AppLocalized("Minis is Your Fully Local, Fully Private On-Device Agent."))'),
    ):
        new = new.replace(a, b)
    open(os.path.join(app, "src/ios/Views/Settings/AboutView.swift"), "w",
         encoding="utf-8").write(new)

    # ------------------------------------------ strip: Localizable.xcstrings
    # 88 keys exist only in renamed form ("... Minis Pro ..."); every one of
    # them de-renames onto an existing 1.15 key, i.e. they are duplicates of
    # entries the patch kept — drop only those. Everything else (including the
    # author's own zh-Hans wording amendments, e.g. "Ask Once" → 本会话询问一次)
    # stays; only the literal "Minis Pro" is replaced.
    up_js = json.loads(git_show(app, "src/ios/Localizable.xcstrings"))
    xc_path = os.path.join(app, "src/ios/Localizable.xcstrings")
    pa = json.load(open(xc_path, encoding="utf-8"))
    removed = [k for k in pa["strings"]
               if k not in up_js["strings"] and "Minis Pro" in k
               and k.replace("Minis Pro", "Minis") in up_js["strings"]]
    for k in removed:
        del pa["strings"][k]
    pa = json.loads(json.dumps(pa, ensure_ascii=False).replace("Minis Pro", "Minis"))
    json.dump(pa, open(xc_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"strip: xcstrings dropped {len(removed)} renamed duplicates, de-renamed the rest")

    # ------------------------------------------------------- regen the patch
    paths = set()
    for root, _dirs, files in os.walk(app):
        if "/.git/" in root + "/":
            continue
        for fn in files:
            paths.add(os.path.relpath(os.path.join(root, fn), app))
    # files DELETED by the patch no longer exist on disk — pull every tracked
    # path from the index too, otherwise `git add -A -- <paths>` never sees the
    # deletion and it would be missing from the output patch.
    ls = subprocess.run(["git", "-C", app, "ls-files", "-z"],
                        check=True, stdout=subprocess.PIPE).stdout
    paths.update(x.decode() for x in ls.split(b"\0") if x)

    paths = [p for p in sorted(paths)
             if p not in EXCLUDE_FILES
             and any(p == k or p.startswith(k) for k in KEEP_PREFIXES)]

    run(["git", "-C", app, "add", "-A", "--"] + paths)
    out = os.path.abspath(args.out)
    blob = subprocess.run(
        ["git", "-C", app, "diff", "--cached", "--binary"],
        check=True, stdout=subprocess.PIPE,
    ).stdout
    open(out, "wb").write(blob)
    print(f"wrote {out}  ({len(blob)} bytes, {blob.count(b'diff --git ')} files)")

    # ------------------------------------------------------------- self-check
    for bad in (b"Minis Pro", b"sakknn", b"minis-pro-contributor"):
        if bad in blob:
            sys.exit(f"FAIL: {bad!r} still present in the output patch")
    print("self-check ok: no Minis Pro / sakknn / contributor residue")


if __name__ == "__main__":
    main()
