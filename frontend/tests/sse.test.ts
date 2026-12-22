import { describe, expect, it } from "vitest";
import { createSSEParser, ParsedSSEEvent } from "../src/lib/sse";

describe("createSSEParser", () => {
  it("handles partial chunks, multiple events per chunk, and multiline data", () => {
    const events: ParsedSSEEvent[] = [];
    const parser = createSSEParser((ev) => events.push(ev));

    parser.feed("id: 1\nevent: agent_update\ndata: {\"a\":");
    expect(events.length).toBe(0);

    parser.feed("1}\n\nid: 2\nevent: status\ndata: line1\ndata: line2\n\n");
    expect(events.length).toBe(2);
    expect(events[0]).toEqual({ id: "1", event: "agent_update", data: "{\"a\":1}" });
    expect(events[1]).toEqual({ id: "2", event: "status", data: "line1\nline2" });
  });
});

it("keeps CRLF frames intact when each byte arrives separately", () => {
  const events: ParsedSSEEvent[] = [];
  const parser = createSSEParser(event => events.push(event));
  for (const char of "id: 7\r\nevent: status\r\ndata: done\r\n\r\n") parser.feed(char);
  parser.end();
  expect(events).toEqual([{ id: "7", event: "status", data: "done" }]);
});
