const maxApi = require("max-api");
const dgram = require("dgram");

const PORT = Number(process.env.ABLETON_MCP_PROGRAM_CHANGE_HELPER_PORT || 9879);
const HOST = "127.0.0.1";
const HELPER_VERSION = "1.1.0";
const OUTPUT_MODE = "midiformat";
const server = dgram.createSocket("udp4");

function reply(payload, body) {
  if (!payload.reply_port) {
    return;
  }

  const response = Buffer.from(JSON.stringify(body));
  const host = payload.reply_host || HOST;
  const port = Number(payload.reply_port);
  server.send(response, port, host);
}

function toInteger(value, name, minimum, maximum) {
  const parsed = Number(value);
  if (!Number.isInteger(parsed) || parsed < minimum || parsed > maximum) {
    throw new Error(`${name} must be an integer from ${minimum} to ${maximum}`);
  }
  return parsed;
}

function optionalProgramValue(value, name) {
  if (value === undefined || value === null) {
    return null;
  }
  return toInteger(value, name, 1, 128) - 1;
}

function emitMidiFormat(message, ...values) {
  maxApi.outlet(message, ...values);
}

function sendProgramChange(payload) {
  const channel = toInteger(payload.channel === undefined ? 1 : payload.channel, "channel", 1, 16);
  const program = optionalProgramValue(payload.program, "program");
  if (program === null) {
    throw new Error("program is required");
  }

  const bank = optionalProgramValue(payload.bank, "bank");
  const subBank = optionalProgramValue(payload.sub_bank, "sub_bank");
  const sent = [];

  emitMidiFormat("channel", channel);
  if (bank !== null) {
    emitMidiFormat("controlchange", bank, 0);
    sent.push({ type: "cc", controller: 0, value: bank });
  }
  if (subBank !== null) {
    emitMidiFormat("controlchange", subBank, 32);
    sent.push({ type: "cc", controller: 32, value: subBank });
  }

  emitMidiFormat("programchange", program);
  sent.push({ type: "program_change", value: program });

  return {
    status: "ok",
    helper: "AbletonMCP Program Change",
    version: HELPER_VERSION,
    output_mode: OUTPUT_MODE,
    action: "send",
    channel,
    bank: payload.bank === undefined ? null : payload.bank,
    sub_bank: payload.sub_bank === undefined ? null : payload.sub_bank,
    program: payload.program,
    midi_messages: sent,
  };
}

server.on("message", (message) => {
  let payload = {};
  try {
    payload = JSON.parse(message.toString("utf8"));
    const action = payload.action;

    if (action === "status") {
      reply(payload, {
        status: "ok",
        helper: "AbletonMCP Program Change",
        version: HELPER_VERSION,
        output_mode: OUTPUT_MODE,
        port: PORT,
      });
      return;
    }

    if (action === "send") {
      reply(payload, sendProgramChange(payload));
      return;
    }

    reply(payload, { status: "error", message: `Unknown action: ${action}` });
  } catch (error) {
    reply(payload, { status: "error", message: error.message });
  }
});

server.on("error", (error) => {
  maxApi.post(`AbletonMCP Program Change UDP error: ${error.message}`);
});

server.bind(PORT, HOST, () => {
  maxApi.post(`AbletonMCP Program Change listening on ${HOST}:${PORT}`);
});

maxApi.addHandler("status", () => {
  maxApi.outlet("status", "ok");
});
