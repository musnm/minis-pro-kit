#!/usr/bin/env python3
"""Keep ModKit host-write confirmations reachable from the existing chat UI."""
from pathlib import Path
import sys
app=Path(sys.argv[1]);ios=app/'src/ios';dest=ios/'iSH/Terminal/ModKit'
p=ios/'Views/Chat/OffloadPermissionDialog.swift';s=p.read_text()
needle='    @ObservedObject private var manager = OffloadPermissionManager.shared\n'
assert s.count(needle)==1
s=s.replace(needle,needle+'    @ObservedObject private var hostApproval = ModKitHostWriteApproval.shared\n')
needle='''                    .interactiveDismissDisabled()
            }
'''
assert s.count(needle)==1
s=s.replace(needle,needle+'''            .alert("宿主文件修改确认", isPresented: Binding(
                get: { hostApproval.pending != nil },
                set: { if !$0 { hostApproval.resolve(false) } }
            )) {
                Button("取消", role: .cancel) { hostApproval.resolve(false) }
                Button("允许本次", role: .destructive) { hostApproval.resolve(true) }
            } message: { Text(hostApproval.pending ?? "") }
''')
p.write_text(s)
# The Pro router owns App/Device/Hybrid. Extension tools that run Linux
# analysis must explicitly use the guest, not a possibly-selected host shell.
p=ios/'Agent/Chat/AIChatViewModel+ISHCommand.swift';s=p.read_text()
s=s.replace('    private func runAppEnvironmentCommand(', '    func runAppEnvironmentCommand(')
p.write_text(s)
p=dest/'ModKitIntegration.swift';s=p.read_text()
s=s.replace('executeCommand(":", timeout:30, lineCallback:{_ in})','runAppEnvironmentCommand(":", timeout:30, lineCallback:{_ in}, partialCallback:{_ in})')
s=s.replace('executeCommand("mkdir -p \'" + deliveryGuest + "\'", timeout:30, lineCallback:{_ in})','runAppEnvironmentCommand("mkdir -p \'" + deliveryGuest + "\'", timeout:30, lineCallback:{_ in}, partialCallback:{_ in})')
s=s.replace('executeCommand(invocation.shellCommand,timeout:300,lineCallback:{_ in})','runAppEnvironmentCommand(invocation.shellCommand,timeout:300,lineCallback:{_ in},partialCallback:{_ in})')
s=s.replace('executeCommand(command,timeout:300,lineCallback:{_ in})','runAppEnvironmentCommand(command,timeout:300,lineCallback:{_ in},partialCallback:{_ in})')
p.write_text(s)
print('Host-write confirmation wired to existing conversation presentation; analysis explicitly runs in iSH')
