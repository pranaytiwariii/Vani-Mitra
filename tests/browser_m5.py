"""Opt-in Chromium integration check. See README for how to run it."""
import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from websockets.sync.client import connect

from app import main, practice, voice

app = main.app


async def analysis_fixture(wav, key, native, target, feedback, history=()):
    assert wav.startswith(b"RIFF") and target is voice.Language.english
    return voice.Analysis(
        transcript="Yesterday, I go to college. I made a decision about my classes.",
        feedback="आपकी बात समझ में आई। बीते समय के लिए क्रिया का भूतकाल रूप बोलें।",
        speech_detected=True, transcript_reliable=True,
        corrected_sentence="Yesterday, I went to college. I made a decision about my classes.",
        mistakes=[voice.Mistake(
            pattern_id=voice.PatternID.past_tense_usage, original_expression="I go",
            corrected_expression="I went", explanation="कल की बात के लिए “go” की जगह “went” कहें।",
            additional_example="Last week, I went to the library.",
        )],
        naturalness_suggestions=[voice.NaturalnessSuggestion(
            original_expression="I made a decision", suggested_expression="I decided",
            explanation="“I decided” बोलचाल में थोड़ा छोटा है।",
        )],
    )


async def practice_fixture(key, prompt, schema, wav=None, **kwargs):
    if schema is practice.ExerciseContent:
        return schema(
            instructions="अंग्रेज़ी में जवाब दीजिए।", prompt="पिछले रविवार को आपने क्या किया?",
            objective="भूतकाल का प्रयोग करें।", criteria=["रविवार की गतिविधि बताइए।"],
            example_answer="I visited my aunt on Sunday.",
        )
    assert wav.startswith(b"RIFF")
    return schema(
        transcript="I visited my aunt.", transcript_reliable=True, outcome=practice.Outcome.correct,
        applied_correctly=True, supporting_expression="I visited my aunt", corrected_expression=None,
        explanation="आपने भूतकाल का सही प्रयोग किया।", feedback="बहुत अच्छा। फिर से कोशिश करें।",
    )


def wait_for(predicate):
    for _ in range(100):
        try:
            result = predicate()
            if result:
                return result
        except OSError:
            pass
        time.sleep(.08)
    raise AssertionError("Timed out waiting for the browser or local server")


def port_number():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


class Page:
    def __init__(self, ws, directory):
        self.ws = ws
        self.directory = directory
        self.sequence = 0

    def call(self, method, **params):
        self.sequence += 1
        self.ws.send(json.dumps({"id": self.sequence, "method": method, "params": params}))
        while True:
            response = json.loads(self.ws.recv(timeout=5))
            if response.get("id") == self.sequence:
                if "error" in response:
                    raise AssertionError(response["error"])
                return response["result"]

    def js(self, expression):
        response = self.call("Runtime.evaluate", expression=expression, returnByValue=True, userGesture=True)
        if response.get("exceptionDetails"):
            raise AssertionError(response["exceptionDetails"])
        return response["result"].get("value")

    def until(self, expression):
        try:
            wait_for(lambda: self.js(expression))
        except AssertionError as exc:
            raise AssertionError(f"{expression}\nVisible page: {self.js('document.body.innerText')}") from exc

    def click(self, selector):
        self.js(f"document.querySelector({json.dumps(selector)}).click()")

    def view(self, name):
        self.js(f"navigate({json.dumps(name)})")
        self.until(f"document.body.dataset.screen === {json.dumps(name)}")

    def viewport(self, width, height):
        self.call("Emulation.setDeviceMetricsOverride", width=width, height=height,
                  mobile=width < 700, deviceScaleFactor=1)

    def screenshot(self, name):
        if self.directory:
            self.js("window.scrollTo(0, 0)")
            output = self.call("Page.captureScreenshot", format="png", fromSurface=True)
            (self.directory / f"{name}.png").write_bytes(base64.b64decode(output["data"]))

    def capture_views(self, names):
        for width, height, label in [(390, 844, "mobile"), (1440, 1000, "desktop")]:
            self.viewport(width, height)
            for name in names:
                self.view(name)
                self.screenshot(f"{name}-{label}")


def assert_layout(page):
    for width, height in [(360, 800), (390, 844), (768, 1024), (1440, 1000)]:
        page.viewport(width, height)
        for name in ("home", "speaking", "feedback", "practice", "progress", "settings"):
            page.view(name)
            assert page.js("document.documentElement.scrollWidth <= window.innerWidth"), (width, name)
        assert page.js("Array.from(document.querySelectorAll('nav a')).every(link => link.getBoundingClientRect().height >= 44)")
        assert page.js("getComputedStyle(document.querySelector('nav')).position") == (
            "fixed" if width < 700 else "static"
        )
    for theme in ("light", "dark"):
        page.call("Emulation.setEmulatedMedia", features=[
            {"name": "prefers-color-scheme", "value": theme},
            {"name": "prefers-reduced-motion", "value": "reduce"},
        ])
        assert page.js("""
          (() => {
            const mic = document.querySelector('#mic');
            mic.dataset.recording = '';
            const animation = getComputedStyle(mic).animationName;
            delete mic.dataset.recording;
            const style = getComputedStyle(document.querySelector('select'));
            const luminance = color => color.match(/[0-9]+/g).slice(0, 3)
              .map(n => Number(n) / 255)
              .map(n => n <= .04045 ? n / 12.92 : ((n + .055) / 1.055) ** 2.4)
              .reduce((sum, n, i) => sum + n * [.2126, .7152, .0722][i], 0);
            const levels = [luminance(style.color), luminance(style.backgroundColor)].sort((a,b) => b-a);
            return (levels[0] + .05) / (levels[1] + .05) >= 4.5 && animation === 'none';
          })()
        """)
    page.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "light"}])


def verify(page, url):
    page.viewport(390, 844)
    page.call("Page.navigate", url=url)
    page.until("document.body.dataset.screen === 'onboarding' && !document.querySelector('#memory-enabled').disabled")
    assert page.js("!document.querySelector('#memory-enabled').checked && !document.querySelector('#consent').checked")
    page.until("document.querySelector('.hero-art').naturalWidth > 0")
    page.screenshot("onboarding-mobile")
    page.viewport(1440, 1000)
    page.screenshot("onboarding-desktop")
    page.viewport(390, 844)
    page.call("Input.dispatchKeyEvent", type="keyDown", key="Tab", code="Tab", windowsVirtualKeyCode=9)
    page.call("Input.dispatchKeyEvent", type="keyUp", key="Tab", code="Tab", windowsVirtualKeyCode=9)
    assert page.js("document.activeElement.classList.contains('skip-link')")
    page.js("""
      document.querySelector('[name=native]').value = 'Marathi';
      document.querySelector('[name=native]').dispatchEvent(new Event('change', {bubbles:true}));
    """)
    page.click('#onboarding-form button[type="submit"]')
    page.until("document.body.dataset.screen === 'home'")
    page.call("Page.reload")
    page.until("document.body.dataset.screen === 'home' && document.querySelector('#language-route').textContent === 'Marathi → English'")
    assert page.js("document.querySelector('[name=feedback]').value === 'Hindi'")
    page.js("""
      document.querySelector('[name=native]').value = 'Hindi';
      document.querySelector('[name=native]').dispatchEvent(new Event('change', {bubbles:true}));
    """)
    page.capture_views(("home",))
    for name in ("speaking", "practice", "progress", "settings", "home"):
        x, y = page.js(f"""(() => {{
          const icon = document.querySelector('nav [data-screen-link="{name}"] svg').getBoundingClientRect();
          return [icon.x + icon.width / 2, icon.y + icon.height / 2];
        }})()""")
        page.call("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", clickCount=1)
        page.call("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="left", clickCount=1)
        page.until(f"document.body.dataset.screen === '{name}' && location.hash === '#{name}'")
    page.view("settings")
    page.until("!document.querySelector('#memory-enabled').disabled")
    page.click("#memory-enabled")
    page.until("document.querySelector('#memory-status').textContent === 'Learning memory is on.'")
    page.view("speaking")
    page.click("#consent")
    page.click("#mic")
    page.until("!document.querySelector('#timer').hidden && document.querySelector('#speaking-activity').children.length === 17")
    page.until("Array.from(document.querySelector('#speaking-activity').children).some(bar => Number(bar.style.getPropertyValue('--level')) > .1)")
    page.screenshot("speaking-recording-mobile" if page.js("window.innerWidth < 700") else "speaking-recording-desktop")
    page.click("nav a[href='#settings']")
    page.until("document.body.dataset.screen === 'settings' && !window.captureLocked")
    page.click("nav a[href='#speaking']")
    page.until("document.body.dataset.screen === 'speaking' && !document.querySelector('#speaking-preview').hidden")
    page.click("#speaking-preview [data-discard]")
    page.click("#mic")
    page.until("!document.querySelector('#timer').hidden")
    page.click("#speaking-cancel")
    page.until("document.querySelector('#hint').textContent === 'Recording cancelled.'")
    assert page.js("document.querySelector('#speaking-preview').hidden && !document.querySelector('#last-analysis').offsetHeight")
    page.click("#mic")
    page.until("document.querySelector('#timer').textContent.includes('0:01')")
    page.click("#mic")
    page.until("!document.querySelector('#speaking-preview').hidden && document.querySelector('#speaking-preview audio').readyState >= 1")
    page.js("document.querySelector('#speaking-preview audio').play()")
    page.until("document.querySelector('#speaking-preview audio').currentTime > 0")
    page.view("home")
    page.view("speaking")
    assert page.js("!document.querySelector('#speaking-preview').hidden && document.querySelector('#speaking-preview audio').paused")
    page.capture_views(("speaking",))
    page.js("""
      window.originalFetch = window.fetch;
      window.fetch = (url, options) => String(url).startsWith('/api/analyze')
        ? Promise.resolve(new Response(JSON.stringify({detail:'Speech analysis is rate limited. Please try again later.'}), {status:429}))
        : window.originalFetch(url, options);
    """)
    page.click("#speaking-preview [data-send]")
    page.until("document.querySelector('#hint').textContent.includes('rate limited')")
    assert page.js("!document.querySelector('#speaking-preview').hidden")
    page.js("window.fetch = window.originalFetch")
    page.click("#speaking-preview [data-send]")
    page.until("document.body.dataset.screen === 'feedback' && document.querySelector('.pattern-note').textContent.includes('Identified')")
    assert page.js("document.querySelector('#transcript').textContent.includes('I go') && document.querySelector('.mistake').textContent.includes('I went') && !document.querySelector('#suggestion-section').hidden")
    page.capture_views(("feedback",))
    page.click("#practise-mistakes")
    page.until("document.body.dataset.screen === 'practice' && !document.querySelector('#practice-generate').disabled")
    page.click("#practice-generate")
    page.until("!document.querySelector('#practice-mic').disabled")
    page.click("#practice-mic")
    page.until("document.querySelector('#practice-timer').textContent.includes('0:01')")
    page.click("#practice-mic")
    page.until("!document.querySelector('#practice-preview').hidden")
    page.click("#practice-preview [data-send]")
    page.until("document.querySelector('#practice-outcome').textContent === 'Correct' && document.querySelector('#practice-reason').textContent.includes('1 successful')")
    page.capture_views(("practice", "progress", "settings"))
    page.view("progress")
    assert page.js("document.querySelector('.progress-card').textContent.includes('Practised') && document.querySelector('.progress-card progress').value === 0")
    assert_layout(page)
    page.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
    page.view("home")
    page.screenshot("home-desktop-dark")
    print("Chromium passed onboarding, preference persistence, keyboard focus, measured audio, cancel, preview, protected navigation, feedback, practice and responsive theme checks.")


def run_browser(directory, *, no_key=False):
    port = port_number()
    with tempfile.TemporaryDirectory() as temporary:
        tmp = Path(temporary)
        recording = tmp / "test-microphone.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=420:duration=3",
                        str(recording)], check=True)
        env = {**os.environ, "DATA_DIR": temporary, "GEMINI_API_KEY": "" if no_key else "fixture-key"}
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "--port", str(port), "browser_m5:app"],
                                  env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        browser = subprocess.Popen([
            "chromium", "--headless", "--no-sandbox", "--disable-dev-shm-usage", "--no-proxy-server",
            "--disable-background-networking", "--disable-extensions", "--use-fake-device-for-media-stream",
            "--use-fake-ui-for-media-stream", f"--use-file-for-fake-audio-capture={recording}",
            "--remote-debugging-port=0", f"--user-data-dir={tmp / 'chromium'}", "about:blank",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            url = f"http://127.0.0.1:{port}"
            wait_for(lambda: urlopen(f"{url}/health", timeout=1).status == 200)
            debug_port = wait_for(lambda: (tmp / "chromium/DevToolsActivePort").read_text()).splitlines()[0]
            with urlopen(f"http://127.0.0.1:{debug_port}/json/list") as response:
                tab = next(tab for tab in json.load(response) if tab["url"] == "about:blank" and tab["type"] == "page")
            with connect(tab["webSocketDebuggerUrl"]) as ws:
                page = Page(ws, directory)
                if no_key:
                    page.viewport(360, 800)
                    page.call("Page.navigate", url=url)
                    page.until("document.body.dataset.screen === 'onboarding'")
                    page.click('#onboarding-form button[type="submit"]')
                    page.view("speaking")
                    page.until("!document.querySelector('[data-service-message]').hidden")
                    assert page.js("document.documentElement.scrollWidth <= window.innerWidth")
                    print("Chromium loaded the app without credentials and displayed the speech availability message.")
                else:
                    verify(page, url)
        finally:
            for process in (browser, server):
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


if __name__ == "browser_m5":
    voice.analyze_audio = analysis_fixture
    practice.generate_structured = practice_fixture
elif __name__ == "__main__":
    screenshots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if screenshots:
        screenshots.mkdir(parents=True, exist_ok=True)
    run_browser(screenshots)
    run_browser(None, no_key=True)
