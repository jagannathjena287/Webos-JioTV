"""Run with Python, Playwright, Chromium and ffmpeg. Set JTV_APP_ROOT to test an unpacked IPK."""
import functools
import http.server
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest

from playwright.sync_api import expect, sync_playwright

ROOT = Path(os.environ.get("JTV_APP_ROOT", Path(__file__).resolve().parents[1]))


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class TVTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(ROOT)))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.video = Path(cls.temp.name) / "fixture.webm"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=blue:s=160x90:r=2",
                        "-t", "30", "-c:v", "libvpx", str(cls.video)], check=True)
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        cls.browser = cls.pw.chromium.launch(executable_path=os.environ.get("JTV_CHROMIUM"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(viewport={"width": 1920, "height": 1080})
        self.addCleanup(self.page.context.close)
        self.page.set_default_timeout(5000)
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.route("https://**/*", lambda route: route.fulfill(path=self.video, content_type="video/webm")
                        if route.request.resource_type == "media" else route.abort())
        self.el = self.page.locator

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def open(self):
        self.page.goto(self.url)
        expect(self.el("#hero-channel-name")).not_to_have_text("Loading…")

    def tab(self, name):
        self.el(f'[data-tab="{name}"]').click()

    def remote(self, code):
        self.page.evaluate("code => document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {keyCode:code, bubbles:true,cancelable:true}))", code)

    def test_navigation_and_logos(self):
        self.open()
        expect(self.el('[data-tab="home"]')).to_be_focused()
        self.page.keyboard.press("ArrowRight")
        self.page.keyboard.press("Enter")
        expect(self.el("#view-livetv")).to_have_class("view-panel active")
        self.assertGreater(self.el("#channel-list button").count(), 1)
        expect(self.el("#channel-list .logo-box").first).not_to_be_empty()

    def test_search_keyboard_and_filters(self):
        self.open()
        self.tab("search")
        self.el('[data-key="Z"]').click()
        expect(self.el("#search")).to_have_value("z")
        self.el("#search").fill("no-such-channel")
        expect(self.el("#search-results-list")).to_have_text("No matching channels.")
        self.tab("livetv")
        self.el("#livetv-lang-bar").get_by_text("Hindi", exact=True).click()
        self.assertTrue(all("Hindi" in item for item in self.el("#channel-list small").all_text_contents()))
        self.tab("search")
        self.el("#search").fill("Bangla")
        expect(self.el("#search-results-list button").first).to_be_visible()

    def test_favourites_empty_settings_and_persistence(self):
        self.open()
        self.tab("livetv")
        self.el('[data-focus-key="genre-favorites"]').click()
        self.el("#settings-cta").click()
        expect(self.el("#settings-dialog")).to_be_visible()
        self.page.keyboard.press("Escape")
        self.tab("home")
        self.el("#language-rows .live-card").first.focus()
        self.remote(403)
        self.page.reload()
        expect(self.el("#row-favorites .live-card")).to_have_count(1)

    def test_demo_otp_validation_signin_signout(self):
        self.open()
        self.el("#settings-open").click()
        self.el("#jio-mobile").fill("abcdefghij")
        self.el("#send-otp").click()
        expect(self.el("#settings-message")).to_contain_text("valid")
        self.el("#jio-mobile").fill("9000000000")
        self.el("#send-otp").click()
        expect(self.el("#otp-row")).to_be_visible()
        self.el("#jio-otp").fill("123455")
        self.el("#verify-otp").click()
        expect(self.el("#settings-message")).to_contain_text("incorrect", ignore_case=True)
        self.el("#jio-otp").fill("123456")
        self.el("#verify-otp").click()
        expect(self.el("#settings-dialog")).not_to_be_visible()
        self.page.reload()
        self.el("#settings-open").click()
        expect(self.el("#signed-in")).to_be_visible()
        self.el("#sign-out").click()
        expect(self.el("#login-fields")).to_be_visible()

    def test_playback_remote_and_return(self):
        self.open()
        self.tab("livetv")
        card = self.el("#channel-list button").first
        card.click()
        expect(self.el("#quality-status")).to_have_text("90p")
        self.remote(19)
        self.remote(19)
        self.assertTrue(self.el("#player").evaluate("v=>v.paused"))
        self.remote(415)
        expect(self.el("#play-toggle")).to_have_attribute("aria-label","Pause")
        self.remote(427)
        expect(self.el("#now-title")).to_have_text("Star Jalsha HD")
        self.remote(428)
        expect(self.el("#now-title")).to_have_text("Zee Bangla")
        self.remote(405)
        expect(self.el("#guide-current-title")).not_to_have_text("Loading programme…")
        self.page.keyboard.press("Escape")
        expect(self.el("#osd-guide-btn")).to_be_focused()
        self.el("#osd-channels-btn").click()
        expect(self.el(".switcher-card.playing")).to_be_focused()
        self.page.keyboard.press("Escape")
        expect(self.el("#osd-channels-btn")).to_be_focused()
        self.page.keyboard.press("Escape")
        expect(card).to_be_focused()

    def test_numeric_tune_and_missing_channel(self):
        self.open()
        self.page.keyboard.type("9999")
        self.page.keyboard.press("Enter")
        expect(self.el("#toast")).to_contain_text("No channel")
        self.page.keyboard.type("201")
        self.page.keyboard.press("Enter")
        expect(self.el("#now-title")).to_have_text("Star Plus HD")
        expect(self.el("#quality-status")).to_have_text("90p")
        self.remote(413)
        expect(self.el("#player-view")).not_to_have_class("player-view open")
        expect(self.el("#row-recents-list .live-card").first).to_contain_text("Star Plus HD")

    def test_media_error_retry(self):
        self.page.route("**/BigBuckBunny.mp4", lambda r:r.abort(), times=1)
        self.open()
        self.el("#language-rows .live-card").first.click()
        expect(self.el("#player-error")).to_be_visible()
        self.el("#play-toggle").click()
        expect(self.el("#quality-status")).to_have_text("90p")
        expect(self.el("#player-error")).to_be_hidden()

    def test_viewports(self):
        self.open()
        for w,h in [(1280,720),(1920,1080),(3840,2160)]:
            with self.subTest(viewport=(w,h)):
                self.page.set_viewport_size({"width":w,"height":h})
                self.tab("livetv")
                for css in ["#settings-open","#preview-watch-btn","#preview-schedule-btn","#channel-list button:first-child"]:
                    box = self.el(css).bounding_box()
                    self.assertIsNotNone(box, css)
                    self.assertLessEqual(box["x"]+box["width"], w, css)
                    self.assertLessEqual(box["y"]+box["height"], h, css)

    def mock_tv(self):
        self.page.route("**/webOSTV.js",lambda r:r.fulfill(content_type="text/javascript", body="""
        window.PalmServiceBridge = function(){};
        window.webOS = {service:{request(uri, opts){
          const channels = Array.from({length:185}, (_,i)=>({id:String(i+1),name:'Station '+(i+1),group:'News',language:'Odia'}));
          if(opts.method==='library/getChannels') opts.onSuccess({channels});
          else if(opts.method==='epg/get') opts.onFailure({errorText:'Offline fixture'});
          return {cancel(){}};
        }}};
        """))

    def test_large_catalogue_and_missing_epg(self):
        self.mock_tv()
        self.open()
        self.tab("guide")
        expect(self.el("#guide-channel-picker button")).to_have_count(185)
        self.el("#guide-channel-picker button").last.click()
        expect(self.el("#guide-active-show-name")).to_have_text("Schedule unavailable")
        self.tab("livetv")
        self.el("#load-more-channels").click()
        self.el("#load-more-channels").click()
        expect(self.el("#channel-list .channel-card")).to_have_count(185)
        expect(self.el('#channel-list [data-channel-id="161"]')).to_be_focused()
        self.tab("search")
        self.el("#search-results-list").get_by_text("Show more",exact=False).click()
        expect(self.el("#search-results-list .channel-card")).to_have_count(72)

    def test_tv_signed_out_tune(self):
        self.mock_tv()
        self.open()
        self.el("#language-rows .live-card").first.click()
        expect(self.el("#player-error")).to_contain_text("Sign in")
        expect(self.el("#play-toggle")).to_have_attribute("aria-label","Retry playback")


if __name__ == "__main__":
    unittest.main(verbosity=2)
