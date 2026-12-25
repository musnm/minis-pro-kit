#!/usr/bin/env python3
"""Remove only iOS 27 SDK references unavailable to the archive toolchain.

These paths are feature-preserving no-ops on the pinned Xcode 26 SDK. The
official 1.16 source remains the product baseline; this does not alter the UI
hierarchy or localization data.
"""
from pathlib import Path
import sys

app = Path(sys.argv[1])
ios = app / "src/ios"


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text()
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one match, found {count}")
    path.write_text(text.replace(old, new, 1))


# Floating fold avoidance is an iOS 27.1 API and is not in Xcode 26.5's SDK.
p = ios / "Views/Chat/AIChatView/Floating/FloatingWindowChrome.swift"
text = p.read_text()
start = text.find("    private func folds(_ proxy: GeometryProxy) -> [CGRect]")
end = text.find("    private func report(_ proxy: GeometryProxy)", start)
if start < 0 or end < 0:
    raise SystemExit("FloatingWindowChrome fold helper not found")
text = text[:start] + '''    private func folds(_ proxy: GeometryProxy) -> [CGRect] {
        // GeometryProxy.reservedRegions is unavailable in the archive SDK.
        return []
    }

'''+text[end:]
p.write_text(text)

# ChatToolbarHost contains the corresponding iOS 27 visibility/vertical-bar
# APIs. Keep the toolbar and fallback menu structure; only the unavailable
# placement/probe calls become no-ops on this SDK.
p = ios / "Views/Chat/AIChatView/Toolbar/ChatToolbarHost.swift"
replace_once(
    p,
    "if #available(iOS 27.0, *) { item.visibilityPriority = .high }",
    "// UIBarButtonItem.visibilityPriority is unavailable in this SDK.",
    "single visibility priority",
)
replace_once(
    p,
    '''            if #available(iOS 27.0, *) {
                searchItem.visibilityPriority = .high
                shareItem.visibilityPriority = .standard
                item.visibilityPriority = UIBarButtonItemVisibilityPriority(higherThan: .high)
            }''',
    "            // iOS 27 bar-item visibility priorities are unavailable in this SDK.",
    "grouped visibility priorities",
)
replace_once(
    p,
    '''            if #available(iOS 27.1, *) {
                vertical = view.traitCollection.verticalBarEdge != .unspecified
            }''',
    "            vertical = false // verticalBarEdge is unavailable in this SDK.",
    "vertical-bar probe",
)
# The registration API is present, but its iOS 27.1 trait type is not in the
# Xcode 26 SDK. Remove the complete availability block: replacing only the
# unavailable type with [] leaves an uninferable generic argument.
text = p.read_text()
marker = "view.registerForTraitChanges(UITraitCollection.systemTraitsAffectingVerticalBarEdge)"
position = text.find(marker)
if position < 0:
    raise SystemExit("vertical-bar trait registration anchor not found")
block_start = text.rfind("if #available(iOS 27.1, *) {", 0, position)
if block_start < 0:
    raise SystemExit("vertical-bar trait availability block not found")
line_start = text.rfind("\n", 0, block_start) + 1
open_brace = text.find("{", block_start)
depth = 0
close_brace = None
for index in range(open_brace, len(text)):
    if text[index] == "{":
        depth += 1
    elif text[index] == "}":
        depth -= 1
        if depth == 0:
            close_brace = index
            break
if close_brace is None:
    raise SystemExit("unterminated vertical-bar trait availability block")
text = text[:line_start] + "            // iOS 27.1 vertical-bar trait registration is unavailable in this SDK.\n" + text[close_brace + 1:]
p.write_text(text)

print("PASS: replaced Xcode-26-incompatible reserved-region, toolbar-priority and vertical-bar API references")
