// Adapt the Relate WASM storage hooks to immutable snapshots in this worker.
// The worker owns all slots and releases them when the tab closes.
export const OPFS_SLOT_COUNT = 64;
let storage;

export function loadSlots(files) {
  storage = Array.from({length: OPFS_SLOT_COUNT + 1}, (_, id) => files[id] || new Uint8Array());
}

export async function prepareOpfs() {
  if (!storage) throw new Error("Archive bytes have not loaded.");
  return {catalog: 0, slots: Array.from({length: OPFS_SLOT_COUNT}, (_, i) => i + 1)};
}

export function slotSize(slot) {
  return storage[slot].byteLength;
}

export function slotRead(slot, memory, pointer, length, offset) {
  const bytes = storage[slot].subarray(Number(offset), Number(offset) + length);
  new Uint8Array(memory.buffer, pointer, length).set(bytes);
  return bytes.length;
}

export function slotClose() {}
export function slotFlush() {}
export function slotTruncate() {
  throw new Error("Archive slots are read-only.");
}
export function slotWrite() {
  throw new Error("Archive slots are read-only.");
}
