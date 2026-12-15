// Test-only bridge; never included in the shipped extension build.
import { BrowserEventCapturer } from "../src/content/event-capturer";
import { ExtractionMode } from "../src/content/extraction-mode";
import type { CapturedEventPayload } from "../src/content/event-capturer";

const events: CapturedEventPayload[] = [];
const capturer = new BrowserEventCapturer(event => events.push(event));
const extraction = new ExtractionMode(spec => capturer.captureExtraction(spec));
Object.assign(window, { echoHarness: { events, start: () => capturer.start(), extract: () => extraction.start(), stop: () => { capturer.stop(); extraction.stop(); } } });
