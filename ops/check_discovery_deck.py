"""Browser regression check for the public discovery slideshow (requires Playwright)."""
import argparse
from urllib.parse import urljoin

from playwright.sync_api import expect, sync_playwright


def check_view(browser, base, width, height):
    page = browser.new_page(viewport={"width": width, "height": height}, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base)
    active = page.locator("section[data-result]:visible")
    choose = page.locator("#choose-slide")
    expect(active).to_have_count(1)
    expect(active).to_have_attribute("data-result", "code")
    expect(choose).to_be_visible()
    expect(page.locator("#play-slides")).to_have_attribute("aria-label", "Play slideshow")
    page.get_by_role("button", name="Show next error check").click()
    expect(page.locator("#check-caption")).to_contain_text("Check 4 of 8")
    choose.click()
    links = page.locator("#slide-links a")
    ids = links.evaluate_all("(links) => links.map(link => link.hash.slice(1))")
    assert len(set(ids)) == len(ids) == page.locator("section[data-result]").count()
    page.keyboard.press("Escape")
    expect(choose).to_be_focused()

    for target in ids[1:] + ids[:1]:
        page.locator("#next-slide").click()
        expect(active).to_have_attribute("data-result", target)
        size = page.evaluate("({w:document.documentElement.scrollWidth,h:document.documentElement.scrollHeight})")
        assert size["w"] <= width + 1 and size["h"] <= height + 1, (target, width, height, size)

    page.go_back()
    expect(active).to_have_attribute("data-result", ids[-1])
    page.goto(urljoin(base, "#results"))
    expect(active).to_have_attribute("data-result", "code")
    choose.click()
    page.locator('#slide-links a[href="#packing"]').click()
    expect(active).to_have_attribute("data-result", "packing")
    paper = active.locator(".source")
    paper.click()
    page.wait_for_url("**/papers/sphere-packing/")
    page.go_back()
    expect(active).to_have_attribute("data-result", "packing")
    assert not errors, errors
    page.close()
    print(f"{width}×{height}: {len(ids)} slides passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Home URL of a running preview or the published site")
    parser.add_argument("--chrome", help="Optional path to an installed Chrome executable")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chrome, args=["--mute-audio"])
        for width, height in [(1280, 720), (320, 568), (667, 375)]:
            check_view(browser, args.url, width, height)
        browser.close()
