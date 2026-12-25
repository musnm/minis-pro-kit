#!/usr/bin/env python3
"""Remove only iOS 27 SDK references unavailable to the archive toolchain.

These paths are feature-preserving no-ops on the pinned Xcode 26 SDK. The
official 1.16 source remains the product baseline; this does not alter the UI
hierarchy or localization data.
"""
from pathlib import Path
import re
import sys

app = Path(sys.argv[1])
ios = app / "src/ios"


def replace_block(text: str, marker: str, replacement: str) -> str:
    start = text.find(marker)
    if start < 0:
        raise SystemExit(f"archive SDK marker not found: {marker[:120]!r}")
    line_start = text.rfind("\n", 0, start) + 1
    open_brace = text.find("{", start)
    if open_brace < 0:
        raise SystemExit(f"archive SDK block has no opening brace: {marker[:120]!r}")
    depth = 0
    close_brace = None
    for index in range(open_brace, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                close_brace = index
                break
    if close_brace is None:
        raise SystemExit(f"archive SDK block has no closing brace: {marker[:120]!r}")
    return text[:line_start] + replacement.rstrip("\n") + "\n" + text[close_brace + 1:]


# Floating fold avoidance is an iOS 27.1 API and is not in Xcode 26.5's SDK.
p = ios / "Views/Chat/AIChatView/Floating/FloatingWindowChrome.swift"
s = p.read_text()
s = replace_block(
    s,
    "private func folds(_ proxy: GeometryProxy) -> [CGRect]",
    '''    private func folds(_ proxy: GeometryProxy) -> [CGRect] {
        // GeometryProxy.reservedRegions is unavailable in the archive SDK.
        return []
    }''',
)
p.write_text(s)

# ChatToolbarHost contains the corresponding iOS 27 visibility/vertical-bar
# APIs. Keep the toolbar and fallback menu structure; only the unavailable
# placement/probe calls become no-ops on this SDK.
p = ios / "Views/Chat/AIChatView/Toolbar/ChatToolbarHost.swift"
s = p.read_text()
s = s.replace(
    "if #available(iOS 27.0, *) { item.visibilityPriority = .high }",
    "// UIBarButtonItem.visibilityPriority is unavailable in this SDK.",
)
visibility_pattern = re.compile(
    r"(?m)^(?P<i>[ \\t]*)if #available\\(iOS 27\\.0, \\*\\) \\{\\n"
    r"(?P=i)[ \\t]+searchItem\\.visibilityPriority = \\.high\\n"
    r"(?P=i)[ \\t]+shareItem\\.visibilityPriority = \\.standard\\n"
    r"(?P=i)[ \\t]+item\\.visibilityPriority = UIBarButtonItemVisibilityPriority\\(higherThan: \\.high\\)\\n"
    r"(?P=i)\\}",
)
s, count = visibility_pattern.subn(
    lambda m: m.group("i") + "// iOS 27 bar-item visibility priorities are unavailable in this SDK.",
    s,
    count=1,
)
if count != 1:
    raise SystemExit(f"expected one grouped visibility-priority block, found {count}")
vertical_pattern = re.compile(
    r"(?m)^(?P<i>[ \\t]*)if #available\\(iOS 27\\.1, \\*\\) \\{\\n"
    r"(?P=i)[ \\t]+vertical = view\\.traitCollection\\.verticalBarEdge != \\.unspecified\\n"
    r"(?P=i)\\}",
)
s, count = vertical_pattern.subn(
    lambda m: m.group("i") + "vertical = false // verticalBarEdge is unavailable in this SDK.",
    s,
    count=1,
)
if count != 1:
    raise SystemExit(f"expected one vertical-bar probe block, found {count}")
# Remove the trait-change registration whose type itself is absent from the SDK.
s = replace_block(
    s,
    "view.registerForTraitChanges(UITraitCollection.systemTraitsAffectingVerticalBarEdge)",
    "            // iOS 27.1 vertical-bar trait notifications are unavailable in this SDK.",
)
p.write_text(s)

print("PASS: replaced Xcode-26-incompatible reserved-region, toolbar-priority and vertical-bar API references")
