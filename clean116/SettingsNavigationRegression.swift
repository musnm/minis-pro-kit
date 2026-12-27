
    @MainActor
    func testSettingsBackNavigationAndRowIsolation() throws {
        let app = XCUIApplication()
        app.launchArguments = ["-AppleLanguages", "(en)", "-AppleLocale", "en_US",
                               "-appLanguage", "en", "-launchScreen", "0",
                               "-agent.linux.acceleration.mode", "source"]
        app.launch()
        let settings = app.buttons["Settings"].firstMatch
        XCTAssertTrue(settings.waitForExistence(timeout: 30))
        settings.tap()
        XCTAssertTrue(app.navigationBars["Settings"].waitForExistence(timeout: 10))
        func open(_ name: String) throws {
            let row = app.buttons["settings.row." + name].firstMatch
            for _ in 0..<10 {
                if row.isHittable { break }
                app.swipeUp()
            }
            if !row.isHittable {
                for _ in 0..<10 {
                    if row.isHittable { break }
                    app.swipeDown()
                }
            }
            XCTAssertTrue(row.isHittable, "Missing row: \(name)\n\(app.debugDescription)")
            row.tap()
        }
        func back() {
            let button = app.navigationBars.buttons.firstMatch
            XCTAssertTrue(button.waitForExistence(timeout: 5))
            button.tap()
            XCTAssertTrue(app.navigationBars["Settings"].waitForExistence(timeout: 5),
                          "Back failed: \(app.debugDescription)")
            XCTAssertTrue(app.buttons["Done"].isEnabled)
            XCTAssertEqual(app.state, .runningForeground)
        }
        let destinations = [("skills", "Skills"), ("tools", "Agent Tools"),
                            ("soul", "Soul"), ("environments", "Environment Variables"),
                            ("memory", "Memory"), ("appearance", "Appearance")]
        for _ in 0..<2 {
            for (route, title) in destinations {
                try open(route)
                XCTAssertTrue(app.navigationBars[title].waitForExistence(timeout: 8),
                              "Wrong destination for \(route): \(app.debugDescription)")
                for (_, other) in destinations where other != title {
                    XCTAssertFalse(app.navigationBars[other].exists, "Another row activated: \(other)")
                }
                back()
            }
        }
        try open("soul")
        let persona = app.buttons.containing(.staticText, identifier: "思维注入").firstMatch
        for _ in 0..<8 {
            if persona.isHittable { break }
            app.swipeUp()
        }
        XCTAssertTrue(persona.isHittable)
        persona.tap()
        XCTAssertTrue(app.staticTexts["persona.empty"].waitForExistence(timeout: 8))
        XCTAssertFalse(app.staticTexts["内置破甲"].exists)
        XCTAssertFalse(app.staticTexts["主导权回收尾注（固定在 system 末尾）"].exists)
        XCTAssertTrue(app.buttons.containing(.staticText, identifier: "新增思维").firstMatch.exists)
        XCTAssertEqual(app.state, .runningForeground)
    }
