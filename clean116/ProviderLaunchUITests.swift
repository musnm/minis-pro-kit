import XCTest

/// Runs only inside the workflow's new disposable Simulator.
final class ProviderLaunchUITests: XCTestCase {
    override func setUp() { continueAfterFailure = false }

    @MainActor
    func testLaunchAndProviderPresentationLifecycle() throws {
        let app = XCUIApplication()
        app.launchArguments = ["-AppleLanguages", "(en)", "-AppleLocale", "en_US",
                               "-appLanguage", "en", "-launchScreen", "0",
                               "-agent.linux.acceleration.mode", "source"]
        app.launch()
        let onboarding = app.buttons.containing(.staticText, identifier: "Add a Provider").firstMatch
        XCTAssertTrue(onboarding.waitForExistence(timeout: 30),
                      "No onboarding: \(app.debugDescription)")
        XCTAssertEqual(app.state, .runningForeground)
        onboarding.tap()
        let consentTitle = app.staticTexts["AI Data Sharing Notice"]
        XCTAssertTrue(consentTitle.waitForExistence(timeout: 10))
        let consentCancels = app.buttons.matching(identifier: "Cancel")
        let cancelReady = XCTNSPredicateExpectation(
            predicate: NSPredicate { _, _ in
                consentCancels.allElementsBoundByIndex.contains { $0.isHittable }
            }, object: app)
        XCTAssertEqual(XCTWaiter.wait(for: [cancelReady], timeout: 5), .completed)
        let consentCancel = try XCTUnwrap(
            consentCancels.allElementsBoundByIndex.first { $0.isHittable })
        consentCancel.tap()
        XCTAssertTrue(onboarding.waitForExistence(timeout: 10), "Consent cancellation did not dismiss both sheets")
        onboarding.tap()
        XCTAssertTrue(consentTitle.waitForExistence(timeout: 10))
        let agree = app.buttons["I Understand & Agree"]
        XCTAssertTrue(agree.waitForExistence(timeout: 5))
        agree.tap()
        XCTAssertTrue(app.navigationBars["Add Provider"].waitForExistence(timeout: 10))
        XCTAssertTrue(consentTitle.waitForNonExistence(timeout: 5))
        let anthropic = app.buttons.containing(.staticText, identifier: "Anthropic / Compatible API").firstMatch
        XCTAssertTrue(anthropic.waitForExistence(timeout: 5), "Provider picker did not become interactive")
        anthropic.tap()
        let back = app.buttons["Back"]
        XCTAssertTrue(back.waitForExistence(timeout: 5))
        back.tap()
        XCTAssertTrue(app.navigationBars["Add Provider"].waitForExistence(timeout: 5))
        app.buttons["Cancel"].tap()
        XCTAssertTrue(onboarding.waitForExistence(timeout: 10))
        onboarding.tap()
        XCTAssertTrue(app.navigationBars["Add Provider"].waitForExistence(timeout: 10))
        XCTAssertFalse(consentTitle.exists)
        app.buttons["Cancel"].tap()
        XCTAssertTrue(onboarding.waitForExistence(timeout: 10))
        XCTAssertEqual(app.state, .runningForeground)

        // Persist a keyless local endpoint; no real credential or remote service.
        onboarding.tap()
        XCTAssertTrue(anthropic.waitForExistence(timeout: 10))
        anthropic.tap()
        let apiKey = app.buttons.containing(.staticText, identifier: "API Key").firstMatch
        XCTAssertTrue(apiKey.waitForExistence(timeout: 5))
        apiKey.tap()
        let label = app.textFields["Provider label"]
        XCTAssertTrue(label.waitForExistence(timeout: 5))
        let baseURL = app.textFields["https://api.anthropic.com"]
        for _ in 0..<5 {
            if baseURL.isHittable { break }
            app.swipeUp()
        }
        XCTAssertTrue(baseURL.isHittable)
        baseURL.tap()
        baseURL.typeText("http://127.0.0.1:9\n")
        let save = app.buttons["Add Provider"]
        for _ in 0..<5 {
            if save.isHittable { break }
            app.swipeUp()
        }
        XCTAssertTrue(save.isHittable)
        XCTAssertTrue(save.isEnabled)
        save.tap()
        XCTAssertTrue(app.navigationBars["Add Provider"].waitForNonExistence(timeout: 10))
        XCTAssertTrue(onboarding.waitForExistence(timeout: 10))
        XCTAssertFalse(onboarding.isEnabled, "Provider was not added")
        app.terminate()
        app.launch()
        XCTAssertTrue(onboarding.waitForExistence(timeout: 30))
        XCTAssertFalse(onboarding.isEnabled, "Saved provider was lost after relaunch")
        XCTAssertEqual(app.state, .runningForeground)
    }

    @MainActor
    func testNativeSettingsDestinations() throws {
        let app = XCUIApplication()
        app.launchArguments = ["-AppleLanguages", "(en)", "-AppleLocale", "en_US",
                               "-appLanguage", "en", "-launchScreen", "0",
                               "-agent.linux.acceleration.mode", "source"]
        app.launch()
        let settings = app.buttons["Settings"].firstMatch
        XCTAssertTrue(settings.waitForExistence(timeout: 30), app.debugDescription)
        settings.tap()
        XCTAssertTrue(app.navigationBars["Settings"].waitForExistence(timeout: 10))
        XCTAssertFalse(app.staticTexts["扩展功能"].exists)
        func open(_ label: String) {
            let row = app.buttons.containing(.staticText, identifier: label).firstMatch
            for _ in 0..<10 {
                if row.isHittable { break }
                app.swipeUp()
            }
            XCTAssertTrue(row.isHittable, "Missing native entry: \(label)\n\(app.debugDescription)")
            row.tap()
        }
        open("Agent Tools")
        XCTAssertTrue(app.navigationBars["Agent Tools"].waitForExistence(timeout: 10))
        XCTAssertFalse(app.staticTexts["Commands run inside the app's own Linux environment. Nothing outside /var/minis is reachable."].exists)
        open("终端设置")
        XCTAssertTrue(app.navigationBars["终端"].waitForExistence(timeout: 10))
        app.navigationBars.buttons.firstMatch.tap()
        open("Mount External Folders")
        XCTAssertTrue(app.navigationBars["Mount External Folders"].waitForExistence(timeout: 10))
        open("宿主访问")
        XCTAssertTrue(app.navigationBars["宿主访问"].waitForExistence(timeout: 10))
        XCTAssertEqual(app.state, .runningForeground)
        let shot = XCTAttachment(screenshot: app.screenshot())
        shot.name = "Native-host-access-settings"
        shot.lifetime = .keepAlways
        add(shot)
    }
}
