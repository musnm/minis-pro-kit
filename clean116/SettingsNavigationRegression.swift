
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
        let rootList = app.collectionViews["settings.root"].firstMatch
        XCTAssertTrue(rootList.waitForExistence(timeout: 5))
        func visibleRow(_ row: XCUIElement) -> Bool {
            guard row.exists, row.isHittable else { return false }
            let frame = row.frame
            let viewport = rootList.frame.intersection(app.frame)
            let top = max(viewport.minY, app.navigationBars["Settings"].frame.maxY) + 12
            let bottom = viewport.maxY - max(frame.height, 32)
            return !frame.isEmpty && frame.minY >= top && frame.maxY <= bottom
        }
        func open(_ name: String) throws {
            let row = app.buttons["settings.row." + name].firstMatch
            // A full swipe overshoots nearby rows and can oscillate past the viewport.
            // Drag toward the safe area's center, then hold to avoid inertial scrolling.
            for attempt in 0..<20 {
                if visibleRow(row) { break }
                let viewport = rootList.frame.intersection(app.frame)
                let top = max(viewport.minY, app.navigationBars["Settings"].frame.maxY) + 12
                let frame = row.exists ? row.frame : .zero
                let bottom = viewport.maxY - max(frame.height, 32)
                let targetY = (top + bottom) / 2
                let limit = viewport.height * 0.3
                let distance = frame.isEmpty
                    ? (attempt < 10 ? -limit : limit)
                    : max(-limit, min(limit, targetY - frame.midY))
                let start = rootList.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5))
                let end = start.withOffset(CGVector(dx: 0, dy: distance))
                start.press(forDuration: 0.05, thenDragTo: end,
                            withVelocity: .slow, thenHoldForDuration: 0.2)
            }
            XCTAssertTrue(visibleRow(row), "Missing visible row: \(name)\n\(app.debugDescription)")
            row.tap()
        }
        func back(from title: String) {
            let destinationBar = app.navigationBars[title]
            let button = destinationBar.buttons.firstMatch
            XCTAssertTrue(button.waitForExistence(timeout: 5))
            button.tap()
            XCTAssertTrue(destinationBar.waitForNonExistence(timeout: 5))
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
                back(from: title)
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
