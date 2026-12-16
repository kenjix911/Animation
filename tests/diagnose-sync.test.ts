// Read-only WAV parser regression tests for tools/diagnose-sync.ts.
// Run: node tests/diagnose-sync.test.ts
import assert from "node:assert/strict";
import { firstAudibleSample } from "../tools/diagnose-sync.ts";

function wav(samples: number[], sampleRate = 1000): Buffer {
  const dataSize = samples.length * 2;
  const b = Buffer.alloc(44 + dataSize);
  b.write("RIFF", 0); b.writeUInt32LE(36 + dataSize, 4); b.write("WAVE", 8);
  b.write("fmt ", 12); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20);
  b.writeUInt16LE(1, 22); b.writeUInt32LE(sampleRate, 24);
  b.writeUInt32LE(sampleRate * 2, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34);
  b.write("data", 36); b.writeUInt32LE(dataSize, 40);
  samples.forEach((s, i) => b.writeInt16LE(s, 44 + i * 2));
  return b;
}

assert.deepEqual(firstAudibleSample(wav([0, 0, 0, 1000, 2000])), {
  seconds: 0.003, sampleRate: 1000, channels: 1,
});
assert.deepEqual(firstAudibleSample(wav([0, 0, 1000, 0, 0], 500)), {
  seconds: 0.004, sampleRate: 500, channels: 1,
});
assert.equal(firstAudibleSample(Buffer.from("not a wav")), null);
assert.deepEqual(firstAudibleSample(wav([0, 0, 0])), { seconds: 0.003, sampleRate: 1000, channels: 1 });
console.log("diagnose-sync: ok");
