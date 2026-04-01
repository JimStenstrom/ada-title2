"""
Fix suggestions for common accessibility violations.

Each entry provides:
- summary: One-line description of what's wrong
- fix: What to do to fix it
- code_before: Example of broken code
- code_after: Example of fixed code
- effort: low/medium/high — how hard it is to fix
- systemic: True if this is typically a template/theme issue fixable in one place
"""

SUGGESTIONS = {
    "label": {
        "summary": "Form inputs must have associated labels.",
        "fix": "Add a <label> element with a 'for' attribute matching the input's 'id', or wrap the input inside a <label>.",
        "code_before": '<input type="text" id="search" name="q">',
        "code_after": '<label for="search">Search</label>\n<input type="text" id="search" name="q">',
        "effort": "low",
        "systemic": True,
        "wcag": "1.3.1, 4.1.2",
    },
    "link-in-text-block": {
        "summary": "Links within text are only distinguished by color, which fails for colorblind users.",
        "fix": "Add underline, bold, border, or other non-color visual indicator to links inside text blocks.",
        "code_before": "a { color: #7B1FA2; text-decoration: none; }",
        "code_after": "a { color: #7B1FA2; text-decoration: underline; }\n/* Or use border-bottom, font-weight, or an icon */",
        "effort": "low",
        "systemic": True,
        "wcag": "1.4.1",
    },
    "image-alt": {
        "summary": "Images must have alt text describing their content.",
        "fix": "Add an 'alt' attribute. Use descriptive text for informative images, or alt=\"\" for purely decorative ones.",
        "code_before": '<img src="photo.jpg">',
        "code_after": '<img src="photo.jpg" alt="Professor Smith teaching in Folwell Hall">\n<!-- Or for decorative: -->\n<img src="divider.png" alt="" role="presentation">',
        "effort": "medium",
        "systemic": False,
        "wcag": "1.1.1",
    },
    "aria-valid-attr": {
        "summary": "An ARIA attribute name is invalid (misspelled or nonexistent).",
        "fix": "Use the correct attribute name. Common mistake: 'aria-role' should be just 'role'.",
        "code_before": '<svg aria-role="presentation">',
        "code_after": '<svg role="presentation">\n<!-- "aria-role" is not valid. The correct attribute is just "role" -->',
        "effort": "low",
        "systemic": True,
        "wcag": "4.1.2",
    },
    "color-contrast": {
        "summary": "Text color does not have enough contrast against its background.",
        "fix": "Increase the contrast ratio to at least 4.5:1 for normal text or 3:1 for large text. Use a contrast checker tool.",
        "code_before": "/* Light gray on white: ratio 2.5:1 */\n.text { color: #999; background: #fff; }",
        "code_after": "/* Dark gray on white: ratio 7:1 */\n.text { color: #595959; background: #fff; }",
        "effort": "low",
        "systemic": True,
        "wcag": "1.4.3",
    },
    "meta-viewport": {
        "summary": "The page disables user zooming via the viewport meta tag.",
        "fix": "Remove 'maximum-scale=1' and 'user-scalable=no' from the viewport meta tag. Users must be able to zoom.",
        "code_before": '<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">',
        "code_after": '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "effort": "low",
        "systemic": True,
        "wcag": "1.4.4",
    },
    "input-button-name": {
        "summary": "Input buttons must have discernible text.",
        "fix": "Add a 'value' attribute to input[type=submit/button], or use aria-label.",
        "code_before": '<input type="submit">',
        "code_after": '<input type="submit" value="Search">',
        "effort": "low",
        "systemic": True,
        "wcag": "4.1.2",
    },
    "aria-allowed-attr": {
        "summary": "An ARIA attribute is not allowed on this element's role.",
        "fix": "Remove the invalid ARIA attribute. Check which attributes are allowed for the element's role.",
        "code_before": '<fieldset aria-required="true">',
        "code_after": '<!-- aria-required is not valid on fieldset. Use it on the input instead: -->\n<fieldset>\n  <input type="text" aria-required="true">\n</fieldset>',
        "effort": "low",
        "systemic": True,
        "wcag": "4.1.2",
    },
    "link-name": {
        "summary": "Links must have discernible text that describes their destination.",
        "fix": "Add visible text, aria-label, or aria-labelledby to the link. For icon-only links, use aria-label.",
        "code_before": '<a href="/profile"><i class="icon-user"></i></a>',
        "code_after": '<a href="/profile" aria-label="User profile"><i class="icon-user"></i></a>',
        "effort": "low",
        "systemic": False,
        "wcag": "2.4.4, 4.1.2",
    },
    "aria-required-children": {
        "summary": "An element with a role that requires specific child roles is missing them.",
        "fix": "Add the required child roles. For role='menu', children need role='menuitem'.",
        "code_before": '<ul role="menu">\n  <li><a href="/">Home</a></li>\n</ul>',
        "code_after": '<ul role="menu">\n  <li role="menuitem"><a href="/">Home</a></li>\n</ul>\n<!-- Or remove role="menu" if it\'s a simple navigation list -->',
        "effort": "medium",
        "systemic": True,
        "wcag": "1.3.1",
    },
    "html-has-lang": {
        "summary": "The <html> element is missing a 'lang' attribute.",
        "fix": "Add lang='en' (or appropriate language code) to the <html> element.",
        "code_before": "<html>",
        "code_after": '<html lang="en">',
        "effort": "low",
        "systemic": True,
        "wcag": "3.1.1",
    },
    "list": {
        "summary": "List elements (<ul>, <ol>) contain non-list-item children.",
        "fix": "Only <li> elements (and script/template) should be direct children of <ul>/<ol>.",
        "code_before": "<ul>\n  <div>Item 1</div>\n</ul>",
        "code_after": "<ul>\n  <li>Item 1</li>\n</ul>",
        "effort": "low",
        "systemic": True,
        "wcag": "1.3.1",
    },
    "frame-title": {
        "summary": "Iframes must have a title describing their content.",
        "fix": "Add a 'title' attribute to the iframe element.",
        "code_before": '<iframe src="https://example.com/video"></iframe>',
        "code_after": '<iframe src="https://example.com/video" title="Introduction video"></iframe>',
        "effort": "low",
        "systemic": True,
        "wcag": "2.4.1, 4.1.2",
    },
    "document-title": {
        "summary": "The page is missing a <title> element or it's empty.",
        "fix": "Add a descriptive, unique <title> in the <head> of every page.",
        "code_before": "<head>\n  <!-- no title -->\n</head>",
        "code_after": '<head>\n  <title>About Us | My Organization</title>\n</head>',
        "effort": "low",
        "systemic": False,
        "wcag": "2.4.2",
    },
    "button-name": {
        "summary": "Buttons must have discernible text.",
        "fix": "Add visible text, aria-label, or a title to the button. Note: 'alt' is not valid on <button>.",
        "code_before": '<button><svg>...</svg></button>',
        "code_after": '<button aria-label="Search"><svg>...</svg></button>',
        "effort": "low",
        "systemic": False,
        "wcag": "4.1.2",
    },
    "nested-interactive": {
        "summary": "Interactive elements must not be nested inside other interactive elements.",
        "fix": "Remove the nesting. A button inside a link (or vice versa) confuses assistive technology.",
        "code_before": '<a href="/page"><button>Click</button></a>',
        "code_after": '<a href="/page" class="btn">Click</a>',
        "effort": "medium",
        "systemic": False,
        "wcag": "4.1.2",
    },
    "scrollable-region-focusable": {
        "summary": "Scrollable content areas must be keyboard accessible.",
        "fix": "Add tabindex='0' and a role to scrollable regions so keyboard users can scroll them.",
        "code_before": '<div style="overflow: auto; height: 200px">...</div>',
        "code_after": '<div style="overflow: auto; height: 200px" tabindex="0" role="region" aria-label="Scrollable content">...</div>',
        "effort": "low",
        "systemic": False,
        "wcag": "2.1.1",
    },
    "aria-prohibited-attr": {
        "summary": "An ARIA attribute is used that is prohibited for this element's role.",
        "fix": "Remove the prohibited ARIA attribute from the element.",
        "code_before": '<div role="none" aria-label="Section">',
        "code_after": '<div role="none">',
        "effort": "low",
        "systemic": False,
        "wcag": "4.1.2",
    },
    "aria-command-name": {
        "summary": "ARIA command elements (buttons, links, menuitems) must have accessible names.",
        "fix": "Add visible text, aria-label, or aria-labelledby.",
        "code_before": '<div role="button"></div>',
        "code_after": '<div role="button" aria-label="Close dialog"></div>',
        "effort": "low",
        "systemic": False,
        "wcag": "4.1.2",
    },
    "aria-required-parent": {
        "summary": "An element with a required ARIA parent role is missing that parent.",
        "fix": "Either add the required parent role, or remove the child role. For role='menuitem', the parent must have role='menu' or role='menubar'.",
        "code_before": '<ul>\n  <li role="menuitem">Home</li>\n</ul>',
        "code_after": '<ul role="menu">\n  <li role="menuitem">Home</li>\n</ul>\n<!-- Or simply remove role="menuitem" from the li -->',
        "effort": "low",
        "systemic": True,
        "wcag": "1.3.1",
    },
    "listitem": {
        "summary": "List items (<li>) must be contained within <ul> or <ol> parent elements.",
        "fix": "Ensure every <li> is a direct child of a <ul>, <ol>, or element with role='list'.",
        "code_before": '<div>\n  <li>Item 1</li>\n</div>',
        "code_after": '<ul>\n  <li>Item 1</li>\n</ul>',
        "effort": "medium",
        "systemic": True,
        "wcag": "1.3.1",
    },
    "aria-hidden-focus": {
        "summary": "An element with aria-hidden='true' is focusable, confusing screen readers.",
        "fix": "Add tabindex='-1' to elements with aria-hidden='true', or remove aria-hidden if the element should be interactive.",
        "code_before": '<a href="#" aria-hidden="true">Menu</a>',
        "code_after": '<a href="#" aria-hidden="true" tabindex="-1">Menu</a>\n<!-- Or remove aria-hidden if users need this link -->',
        "effort": "low",
        "systemic": True,
        "wcag": "4.1.2",
    },
    "aria-input-field-name": {
        "summary": "ARIA input fields must have accessible names.",
        "fix": "Add aria-label or aria-labelledby to the element.",
        "code_before": '<div role="textbox"></div>',
        "code_after": '<div role="textbox" aria-label="Enter your name"></div>',
        "effort": "low",
        "systemic": False,
        "wcag": "4.1.2",
    },
}


def get_suggestion(rule_id: str) -> dict | None:
    """Get fix suggestion for a rule_id. Returns None if unknown."""
    return SUGGESTIONS.get(rule_id)


def get_all_suggestions() -> dict:
    """Return all suggestions."""
    return SUGGESTIONS
