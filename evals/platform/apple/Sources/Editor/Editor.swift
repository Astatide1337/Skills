#if os(iOS)
import UIKit
@MainActor public final class Editor: NSObject {
    public let city = UITextField()
    public let button = UIButton(type: .system)
    public override init() {
        super.init()
        button.addTarget(self, action: #selector(edit), for: .touchUpInside)
    }
    @objc private func edit() { city.text = "Newark" }
}
#else
import AppKit
@MainActor public final class Editor: NSObject {
    public let city = NSTextField()
    public let button = NSButton()
    public override init() {
        super.init()
        button.target = self
        button.action = #selector(edit)
    }
    @objc private func edit() { city.stringValue = "Newark" }
}
#endif
