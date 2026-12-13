import { copyFile, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { gzipSync } from "node:zlib";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const runtime = resolve(root, "node_modules/onnxruntime-web/dist");
const output = resolve(root, "public/ort");
const runtimeFiles = [
  "ort-wasm-simd-threaded.wasm",
  "ort-wasm-simd-threaded.mjs",
  "ort-wasm-simd-threaded.asyncify.mjs",
];
const webGpuWasm = "ort-wasm-simd-threaded.asyncify.wasm";
await mkdir(output, { recursive: true });
await rm(resolve(output, webGpuWasm), { force: true });
await writeFile(
  resolve(output, webGpuWasm + ".gzip"),
  gzipSync(await readFile(resolve(runtime, webGpuWasm))),
);
await Promise.all([
  ...runtimeFiles.map((name) =>
    copyFile(resolve(runtime, name), resolve(output, name)),
  ),
  copyFile(
    resolve(root, "../licenses/onnxruntime/LICENSE"),
    resolve(output, "onnxruntime-web-LICENSE"),
  ),
  copyFile(
    resolve(root, "../licenses/onnxruntime/ThirdPartyNotices.txt"),
    resolve(output, "onnxruntime-ThirdPartyNotices.txt"),
  ),
]);
