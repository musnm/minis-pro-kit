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
        let consentCancel = app.buttons.matching(identifier: "Cancel").matching(NSPredicate(format: "hittable == true")).firstMatch
        XCTAssertTrue(consentCancel.waitForExistence(timeout: 5))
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
    }
}
