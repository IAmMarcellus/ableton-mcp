const maxApi = require("max-api");
const dgram = require("dgram");

const PORT = Number(process.env.ABLETON_MCP_AUDIO_HELPER_PORT || 9878);
const HOST = "127.0.0.1";
const server = dgram.createSocket("udp4");
let stopTimer = null;

function reply(payload, body) {
  if (!payload.reply_port) {
    return;
  }

  const response = Buffer.from(JSON.stringify(body));
  const host = payload.reply_host || HOST;
  const port = Number(payload.reply_port);
  server.send(response, port, host);
}

function startRecording(payload, onStarted) {
  if (!payload.path) {
    throw new Error("Missing output path");
  }

  const durationMs = Math.max(1, Number(payload.duration_ms || 0));
  maxApi.outlet("open", payload.path, "wave");
  setTimeout(() => {
    maxApi.outlet(1);
    if (stopTimer) {
      clearTimeout(stopTimer);
    }
    stopTimer = setTimeout(() => {
      maxApi.outlet(0);
      stopTimer = null;
    }, durationMs);
    onStarted(durationMs);
  }, 30);
}

function stopRecording() {
  if (stopTimer) {
    clearTimeout(stopTimer);
    stopTimer = null;
  }
  maxApi.outlet(0);
}

server.on("message", (message) => {
  let payload = {};
  try {
    payload = JSON.parse(message.toString("utf8"));
    const action = payload.action;

    if (action === "status") {
      reply(payload, { status: "ok", helper: "AbletonMCP Audio Capture", port: PORT });
      return;
    }

    if (action === "start") {
      startRecording(payload, (durationMs) => {
        reply(payload, {
          status: "ok",
          action: "start",
          capture_id: payload.capture_id || null,
          path: payload.path,
          duration_ms: durationMs,
        });
      });
      return;
    }

    if (action === "stop") {
      stopRecording();
      reply(payload, { status: "ok", action: "stop", capture_id: payload.capture_id || null });
      return;
    }

    reply(payload, { status: "error", message: `Unknown action: ${action}` });
  } catch (error) {
    reply(payload, { status: "error", message: error.message });
  }
});

server.on("error", (error) => {
  maxApi.post(`AbletonMCP Audio Capture UDP error: ${error.message}`);
});

server.bind(PORT, HOST, () => {
  maxApi.post(`AbletonMCP Audio Capture listening on ${HOST}:${PORT}`);
});

maxApi.addHandler("status", () => {
  maxApi.outlet("status", "ok");
});
