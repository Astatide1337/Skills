import XCTest
import Editor
#if os(iOS)
import UIKit
#else
import AppKit
#endif
final class EditorTests: XCTestCase {
    func testEdit() async {
        await MainActor.run {
            #if os(iOS)
            let editor = Editor()
            editor.button.sendActions(for: .touchUpInside)
            XCTAssertEqual(editor.city.text, "Newark")
            #else
            _ = NSApplication.shared
            let editor = Editor()
            editor.button.performClick(nil)
            XCTAssertEqual(editor.city.stringValue, "Newark")
            #endif
        }
    }
}
