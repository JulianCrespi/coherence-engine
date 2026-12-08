const encoder = new TextEncoder();
const decoder = new TextDecoder("utf-8", {fatal: true});

export class Structure {
  constructor(tag, ...fields) {
    this.tag = tag;
    this.fields = fields;
  }
}

export function unpack(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let offset = 0;
  function int(size) {
    const start = offset;
    offset += size;
    if (size === 1) return view.getInt8(start);
    if (size === 2) return view.getInt16(start);
    if (size === 4) return view.getInt32(start);
    return Number(view.getBigInt64(start));
  }
  function size(width) {
    const start = offset;
    offset += width;
    if (width === 1) return view.getUint8(start);
    if (width === 2) return view.getUint16(start);
    return view.getUint32(start);
  }
  function string(length) {
    const start = offset;
    offset += length;
    return decoder.decode(bytes.subarray(start, offset));
  }
  const list = length => Array.from({length}, read);
  function map(length) {
    return Object.fromEntries(Array.from({length}, () => [read(), read()]));
  }
  function read() {
    const marker = size(1);
    if (marker < 0x80) return marker;
    if (marker >= 0xf0) return marker - 0x100;
    const tiny = marker & 15;
    if (marker <= 0x8f) return string(tiny);
    if (marker <= 0x9f) return list(tiny);
    if (marker <= 0xaf) return map(tiny);
    if (marker <= 0xbf) return new Structure(size(1), ...list(tiny));
    switch (marker) {
      case 0xc0: return null;
      case 0xc1: {
        const value = view.getFloat64(offset);
        offset += 8;
        return value;
      }
      case 0xc2: return false;
      case 0xc3: return true;
      case 0xc8: return int(1);
      case 0xc9: return int(2);
      case 0xca: return int(4);
      case 0xcb: return int(8);
      case 0xd0: return string(size(1));
      case 0xd1: return string(size(2));
      case 0xd2: return string(size(4));
      case 0xd4: return list(size(1));
      case 0xd5: return list(size(2));
      case 0xd6: return list(size(4));
      case 0xd8: return map(size(1));
      case 0xd9: return map(size(2));
      case 0xda: return map(size(4));
      default: throw new Error("Unsupported Bolt parameter type.");
    }
  }
  return read();
}

export function pack(value) {
  const buffer = [];
  const scratch = new DataView(new ArrayBuffer(8));
  function integer(value, width) {
    if (width === 1) scratch.setInt8(0, value);
    else if (width === 2) scratch.setInt16(0, value);
    else if (width === 4) scratch.setInt32(0, value);
    else scratch.setBigInt64(0, BigInt(value));
    for (let i = 0; i < width; i++) buffer.push(scratch.getUint8(i));
  }
  function length(n, tiny, marker) {
    if (n < 16) buffer.push(tiny | n);
    else if (n < 256) { buffer.push(marker); integer(n, 1); }
    else if (n < 65536) { buffer.push(marker + 1); integer(n, 2); }
    else { buffer.push(marker + 2); integer(n, 4); }
  }
  function write(value) {
    if (value === null || value === undefined) buffer.push(0xc0);
    else if (value === false) buffer.push(0xc2);
    else if (value === true) buffer.push(0xc3);
    else if (typeof value === "number") {
      if (Number.isSafeInteger(value)) {
        if (value >= -16 && value < 128) buffer.push(value & 255);
        else if (value >= -128 && value < 128) { buffer.push(0xc8); integer(value, 1); }
        else if (value >= -32768 && value < 32768) { buffer.push(0xc9); integer(value, 2); }
        else if (value >= -2147483648 && value < 2147483648) { buffer.push(0xca); integer(value, 4); }
        else { buffer.push(0xcb); integer(value, 8); }
      } else {
        buffer.push(0xc1);
        scratch.setFloat64(0, value);
        for (let i = 0; i < 8; i++) buffer.push(scratch.getUint8(i));
      }
    } else if (typeof value === "string") {
      const bytes = encoder.encode(value);
      length(bytes.length, 0x80, 0xd0);
      for (const byte of bytes) buffer.push(byte);
    } else if (value instanceof Structure) {
      buffer.push(0xb0 | value.fields.length, value.tag);
      value.fields.forEach(write);
    } else if (Array.isArray(value)) {
      length(value.length, 0x90, 0xd4);
      value.forEach(write);
    } else {
      const entries = Object.entries(value);
      length(entries.length, 0xa0, 0xd8);
      for (const [key, item] of entries) { write(key); write(item); }
    }
  }
  write(value);
  return Uint8Array.from(buffer);
}
