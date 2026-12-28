//
//  VerticalBarProbe.swift
//  Minis
//
//  The iOS 27.1 vertical-bar trait symbols are not present in the Xcode 26.5
//  SDK used for this archive. Preserve the probe interface and report the
//  same false/no-fold result that older iOS versions receive.
//
import SwiftUI
import UIKit

struct VerticalBarProbe: UIViewRepresentable {
    @Binding var usesVerticalBar: Bool

    final class ProbeView: UIView {
        var onChange: ((Bool) -> Void)?
        private var last: Bool?

        override init(frame: CGRect) {
            super.init(frame: frame)
            isUserInteractionEnabled = false
            isHidden = true
        }

        @available(*, unavailable)
        required init?(coder: NSCoder) { fatalError("init(coder:) is not used") }

        override func didMoveToWindow() {
            super.didMoveToWindow()
            if window != nil { report() }
        }

        func report() {
            let vertical = false
            guard vertical != last else { return }
            last = vertical
            let onChange = onChange
            DispatchQueue.main.async { onChange?(vertical) }
        }
    }

    @MainActor
    static func sceneUsesVerticalBar() -> Bool { false }

    func makeUIView(context: Context) -> ProbeView {
        let view = ProbeView(frame: .zero)
        let binding = $usesVerticalBar
        view.onChange = { value in
            if binding.wrappedValue != value { binding.wrappedValue = value }
        }
        return view
    }

    func updateUIView(_ uiView: ProbeView, context: Context) {}

    func sizeThatFits(_ proposal: ProposedViewSize, uiView: ProbeView, context: Context) -> CGSize? {
        .zero
    }
}
