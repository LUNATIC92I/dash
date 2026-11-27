'use strict';
/**
 * Minimal RFC 6455 WebSocket server (server -> client push, ping/pong, close).
 * Zero dependencies: used only to notify dashboards that a source was refreshed.
 */
const crypto = require('crypto');

const GUID = '258EAFA5-E914-47DA-95CA-C5AB0DC85B11';

class WsHub {
  constructor() { this.clients = new Set(); this.heartbeat = null; }

  attach(server, pathName = '/ws', onConnect) {
    server.on('upgrade', (req, socket) => {
      const url = new URL(req.url, 'http://localhost');
      const key = req.headers['sec-websocket-key'];
      if (url.pathname !== pathName || !key || (req.headers.upgrade || '').toLowerCase() !== 'websocket') {
        socket.end('HTTP/1.1 400 Bad Request\r\n\r\n');
        return;
      }
      const accept = crypto.createHash('sha1').update(key + GUID).digest('base64');
      socket.write('HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n' +
        `Sec-WebSocket-Accept: ${accept}\r\n\r\n`);
      socket.setNoDelay(true);
      socket.isAlive = true;
      this.clients.add(socket);
      socket.on('data', (buf) => this._onData(socket, buf));
      const drop = () => this.clients.delete(socket);
      socket.on('close', drop);
      socket.on('end', drop);
      socket.on('error', drop);
      if (onConnect) onConnect((msg) => this._send(socket, msg));
    });
    this.heartbeat = setInterval(() => {
      for (const s of this.clients) {
        if (!s.isAlive) { s.destroy(); this.clients.delete(s); continue; }
        s.isAlive = false;
        this._frame(s, 0x9, Buffer.alloc(0));
      }
    }, 30000);
    this.heartbeat.unref();
  }

  _onData(socket, buf) {
    if (buf.length < 2) return;
    const opcode = buf[0] & 0x0f;
    if (opcode === 0x8) { this._frame(socket, 0x8, Buffer.alloc(0)); socket.end(); this.clients.delete(socket); return; }
    if (opcode === 0xA) { socket.isAlive = true; return; }
    if (opcode === 0x9) {
      // reply pong with the (unmasked) payload
      const masked = buf[1] & 0x80; let len = buf[1] & 0x7f; let off = 2;
      if (len === 126) { len = buf.readUInt16BE(2); off = 4; }
      let payload = Buffer.alloc(0);
      if (masked) { const mask = buf.slice(off, off + 4); payload = Buffer.from(buf.slice(off + 4, off + 4 + len)); for (let i = 0; i < payload.length; i++) payload[i] ^= mask[i % 4]; }
      this._frame(socket, 0xA, payload);
      return;
    }
    socket.isAlive = true; // text frames from client are ignored (one-way channel)
  }

  _frame(socket, opcode, payload) {
    const len = payload.length;
    let header;
    if (len < 126) { header = Buffer.from([0x80 | opcode, len]); }
    else if (len < 65536) { header = Buffer.alloc(4); header[0] = 0x80 | opcode; header[1] = 126; header.writeUInt16BE(len, 2); }
    else { header = Buffer.alloc(10); header[0] = 0x80 | opcode; header[1] = 127; header.writeBigUInt64BE(BigInt(len), 2); }
    try { socket.write(Buffer.concat([header, payload])); } catch { /* socket gone */ }
  }

  _send(socket, msg) { this._frame(socket, 0x1, Buffer.from(JSON.stringify(msg))); }

  broadcast(msg) { for (const s of this.clients) this._send(s, msg); }

  close() { clearInterval(this.heartbeat); for (const s of this.clients) s.destroy(); this.clients.clear(); }
}

module.exports = { WsHub };
