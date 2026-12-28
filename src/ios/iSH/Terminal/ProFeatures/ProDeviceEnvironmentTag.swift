import SwiftUI

struct ProDeviceEnvironmentTag: View {
    @State private var info = DeviceEnvironmentInfo.current

    var body: some View {
        Text(info.shortLabel)
            .font(.system(size: 8, weight: .medium))
            .foregroundStyle(info.supportsDeviceShell ? Color.orange : ChatColors.tertiaryText)
            .lineLimit(1)
            .truncationMode(.tail)
            .fixedSize(horizontal: false, vertical: true)
            .accessibilityLabel(Text("Runtime environment"))
            .accessibilityValue(Text(info.shortLabel))
            .onReceive(NotificationCenter.default.publisher(for: .deviceEnvironmentDidUpdate)) { _ in
                info = DeviceEnvironmentInfo.current
            }
    }
}
