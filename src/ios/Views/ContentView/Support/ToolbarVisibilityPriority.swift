//
//  ToolbarVisibilityPriority.swift
//  Minis
//
//  iOS 27 toolbar visibility symbols are not present in the Xcode 26.5 SDK
//  used for this archive. Keep the official modifier contract as a no-op on
//  this SDK; the surrounding toolbar hierarchy remains unchanged.
//
import SwiftUI

enum MinisToolbarPriority {
    case low, standard, high, highest
}

extension ToolbarContent {
    @ToolbarContentBuilder
    func minisVisibilityPriority(_ priority: MinisToolbarPriority) -> some ToolbarContent {
        self
    }
}
