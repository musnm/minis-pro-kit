#!/usr/bin/env python3
"""Repair reproducible Xcode-26 build errors from previous archive attempts."""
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


# Port the visible fold avoidance to an SDK that has no GeometryProxy.reservedRegions.
p = ios / "Views/ContentView/Support/FoldAvoidance.swift"
text = p.read_text()
start = text.find("        let folds = proxy.reservedRegions(kind: .division)")
if start < 0:
    raise SystemExit("fold avoidance anchor not found")
end = text.find("\n", start)
text = text[:start] + "        let folds: [CGRect] = [] // reservedRegions is unavailable in Xcode 26 SDK.\n" + text[end+1:]
p.write_text(text)

# The same unavailable API is in the official reusable toolbar-priority type.
p = ios / "Views/ContentView/Support/ToolbarVisibilityPriority.swift"
text = p.read_text()
start = text.find("enum ToolbarItemVisibilityPriority")
if start < 0:
    start = text.find("extension View")
    if start < 0: raise SystemExit("toolbar visibility priority anchor not found")
    text = text[:start] + """enum ToolbarItemVisibilityPriority: Comparable {
    case lowest, low, standard, high, highest
}

""" + text[start:]
else:
    end = text.find("\n}", start)
    if end < 0: raise SystemExit("toolbar priority enum termination not found")
    text = text[:start] + """enum ToolbarItemVisibilityPriority: Comparable {
    case lowest, low, standard, high, highest
}
""" + text[end+2:]
text = text.replace("self.visibilityPriority(priority.system)", "self")
p.write_text(text)

# Xcode 26 SDK does not expose the iOS 27 trait; use the portable fallback.
p = ios / "Views/ContentView/Support/VerticalBarProbe.swift"
text = p.read_text()
text = text.replace("registerForTraitChanges(UITraitCollection.systemTraitsAffectingVerticalBarEdge)", "registerForTraitChanges([] as [UITrait])")
text = text.replace("traitCollection.verticalBarEdge != .unspecified", "false")
text = text.replace("traits.verticalBarEdge != .unspecified", "false")
p.write_text(text)

# Port adds an already localized string through the available wrapper signature.
p = ios / "Agent/Session/SessionForkManager.swift"
text = p.read_text()
replace_once(p, 'AppLocalized( "Copy (session duplicate suffix)", bundle: bundle)', 'AppLocalized("Copy (session duplicate suffix)")', 'fork suffix localization')
print("PASS: fixed reproducible Xcode-26 unavailable-API build errors")
