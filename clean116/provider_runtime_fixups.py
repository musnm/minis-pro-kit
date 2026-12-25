#!/usr/bin/env python3
"""Port the donor's non-layout settings responsiveness fixes onto official 1.16."""
from pathlib import Path
import subprocess
import sys

app = Path(sys.argv[1])
ios = app / "src/ios"
official = "91901db77349579890c2449d607a19e93caf5274"


def replace_once(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise SystemExit(f"{path}: expected one responsiveness anchor, found {text.count(old)}")
    path.write_text(text.replace(old, new, 1))


# The donor's T-ios26-settings-hang changes include functional scheduling and
# observation fixes as well as iOS14 layout churn. Keep only the former. The
# official NavigationStack, rows, labels, destinations and localization stay.
settings = ios / "Views/Settings/SettingsSheet.swift"
replace_once(settings, "import SwiftUI\n", "import SwiftUI\nimport Combine\n")
replace_once(
    settings,
    "    @ObservedObject private var deepLink = DeepLinkCoordinator.shared",
    "    private var deepLink: DeepLinkCoordinator { DeepLinkCoordinator.shared }",
)
replace_once(
    settings,
    "            .onChange(of: deepLink.pendingSettingsTarget) { _ in\n                applyPendingDeepLink()\n            }",
    """            // Observe only navigation requests, not every coordinator write.
            // @Published emits before storage changes; deliver after that write
            // so applyPendingDeepLink reads the new target, outside layout.
            .onReceive(DeepLinkCoordinator.shared.$pendingSettingsTarget
                .dropFirst().receive(on: DispatchQueue.main)) { _ in
                applyPendingDeepLink()
            }""",
)
sidebar = ios / "Views/ContentView/ContentView+SidebarToolbar.swift"
replace_once(
    sidebar,
    "                    activeToolSheet = .settings\n",
    "                    DispatchQueue.main.async { activeToolSheet = .settings }\n",
)

# The reported provider freeze must not be 'fixed' by relocating screens.
# Assert that the official provider presentation and every visible section
# remain untouched; only observation and the toolbar action were changed.
for rel in ("Views/Providers/AddProviderView.swift", "Views/Providers/ProviderInstancesView.swift"):
    baseline = subprocess.check_output(["git", "-C", str(app), "show", official + ":src/ios/" + rel])
    if (ios / rel).read_bytes() != baseline:
        raise SystemExit("Official provider presentation changed: " + rel)
assert "@ObservedObject private var deepLink" not in settings.read_text()
assert ".dropFirst().receive(on: DispatchQueue.main)" in settings.read_text()
print("PASS: scoped settings navigation observation and deferred toolbar presentation; official provider views unchanged")
print("Provider add/cancel/reopen responsiveness still requires runtime validation.")
