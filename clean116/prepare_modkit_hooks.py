#!/usr/bin/env python3
"""Apply narrow compatibility fixes to the pinned ModKit build hooks."""
from pathlib import Path
import sys

kit = Path(sys.argv[1])
p = kit / 'build/complete_feature_hooks.py'
s = p.read_text()
old = "old='        let pendingAttachments = attachments'"
new = "old='        SendPerf.step(\"prepare\", \"attachments=\\(pendingAttachments.count)\")'"
assert s.count(old) == 1
s = s.replace(old, new)
p.write_text(s)
# The local-only persona receipt must honor the 1.16 attachment snapshot and
# must not consume attachments from a programmatic caller.
p = kit / 'build/ModKitLocalReceipt.swift'
s = p.read_text().replace('usingComposer: Bool) -> Bool', 'usingComposer: Bool, pendingAttachments: [InputAttachment]) -> Bool').replace('attachments.isEmpty,', 'pendingAttachments.isEmpty,')
s = s.replace('await self.ensureSession()', 'await self.ensureSession(reason: .send)')
p.write_text(s)
p = kit / 'build/complete_feature_hooks.py'
s = p.read_text().replace('modKitLocalReceipt(text: text, usingComposer: usingComposer)', 'modKitLocalReceipt(text: text, usingComposer: usingComposer, pendingAttachments: pendingAttachments)')
p.write_text(s)
print('Pinned ModKit hooks adapted to 1.16 send attachment/performance lifecycle')
