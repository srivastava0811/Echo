import { build } from "../extension/node_modules/vite/dist/node/index.js";
import path from "node:path";
import { fileURLToPath } from "node:url";
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
await build({ configFile: false, build: { outDir: path.join(root, "extension/.harness"), emptyOutDir: true,
  lib: { entry: path.join(root, "extension/tests/browser-harness.ts"), name: "EchoRecorderHarness", formats: ["iife"], fileName: () => "recorder.js" } } });
