#!/usr/bin/env python3
"""Make the add-provider presentation stable on iOS 14+ and TrollStore installs."""
from pathlib import Path
import subprocess
import sys

app = Path(sys.argv[1] if len(sys.argv) > 1 else "app").resolve()
root = app / "src/ios"
changed = []


def save(relative: str, text: str) -> None:
    path = root / relative
    if path.read_text() != text:
        path.write_text(text)
        changed.append(path)


def once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    assert count == 1, f"{label}: expected one site, got {count}"
    return text.replace(old, new, 1)

# The onboarding view is mounted as a conditional List overlay. A sheet
# attached to that overlay can lose its presenter when the state change causes
# the overlay to be rebuilt. Keep the state in ContentView, but attach the
# presentation to ContentView's stable root instead.
relative = "Views/ContentView/ContentView+EmptyState.swift"
text = (root / relative).read_text()
text = once(
    text,
    '''        .sheet(isPresented: $showAddProvider) {
            CompatNavigationStack {
                AddProviderView()
            }
        }
''',
    "",
    relative,
)
save(relative, text)

relative = "Views/ContentView/ContentView.swift"
text = (root / relative).read_text()
anchor = '''        .sheet(item: $activeToolSheet) { sheet in
            toolSheetContent(sheet)
        }
'''
addition = '''        .sheet(isPresented: $showAddProvider) {
            CompatNavigationStack {
                AddProviderView()
            }
            .macSheetFrame()
        }
'''
text = once(text, anchor, anchor + addition, relative)
save(relative, text)

# AddProviderView is itself presented as a sheet. Presenting its consent sheet
# synchronously from onAppear races the outer sheet transition on iOS and can
# leave the tap looking inert. Defer only the presentation; the consent and
# persistence rules stay unchanged.
relative = "Views/Providers/AddProviderView.swift"
text = (root / relative).read_text()
old = '''        .onAppear {
            if !consentAccepted && store.instances.isEmpty {
                showDataSharingConsent = true
            }
        }
'''
new = '''        .onAppear {
            guard !consentAccepted && store.instances.isEmpty else { return }
            DispatchQueue.main.async {
                guard !consentAccepted && store.instances.isEmpty else { return }
                showDataSharingConsent = true
            }
        }
'''
text = once(text, old, new, relative)
save(relative, text)

# Source-level checks for the exact behavior changed here.
empty_state = (root / "Views/ContentView/ContentView+EmptyState.swift").read_text()
content_view = (root / "Views/ContentView/ContentView.swift").read_text()
add_view = (root / "Views/Providers/AddProviderView.swift").read_text()
assert ".sheet(isPresented: $showAddProvider)" not in empty_state
assert content_view.count(".sheet(isPresented: $showAddProvider)") == 1
assert "DispatchQueue.main.async" in add_view
assert add_view.count("showDataSharingConsent = true") == 1

swift_files = [str(path) for path in changed if path.suffix == ".swift"]
if swift_files:
    subprocess.run(["xcrun", "swiftc", "-frontend", "-parse", *swift_files], check=True, timeout=180)
print("PROVIDER PRESENTATION CHECK PASSED", flush=True)
for path in changed:
    print(path, flush=True)
