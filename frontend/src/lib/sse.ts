export interface ParsedSSEEvent {
  id: string;
  event: string;
  data: string;
}

/**
 * Incrementally parses SSE frames across arbitrary network chunk boundaries,
 * supporting multiline `data:`, `id:`, and `event:` fields.
 */
export function createSSEParser(onEvent: (ev: ParsedSSEEvent) => void) {
  let buffer = "";
  let endedWithCR = false;
  let curId = "";
  let curEvent = "message";
  let dataLines: string[] = [];

  const flush = () => {
    if (dataLines.length > 0 || curEvent !== "message" || curId !== "") {
      onEvent({
        id: curId,
        event: curEvent,
        data: dataLines.join("\n"),
      });
    }
    curId = "";
    curEvent = "message";
    dataLines = [];
  };

  return {
    feed(chunk: string) {
      if (!chunk) return;
      // A CR already terminated the previous line. Consume its paired LF once.
      if (endedWithCR && chunk.startsWith("\n")) chunk = chunk.slice(1);
      endedWithCR = chunk.endsWith("\r");
      buffer += chunk.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
      let nlIdx = buffer.indexOf("\n");
      while (nlIdx !== -1) {
        const line = buffer.slice(0, nlIdx);
        buffer = buffer.slice(nlIdx + 1);
        if (line === "") {
          flush();
        } else if (line.startsWith(":")) {
          // SSE comment / heartbeat
        } else if (line.startsWith("id:")) {
          curId = line.slice(3).trim();
        } else if (line.startsWith("event:")) {
          curEvent = line.slice(6).trim() || "message";
        } else if (line.startsWith("data:")) {
          dataLines.push(line.slice(5).trimStart());
        }
        nlIdx = buffer.indexOf("\n");
      }
    },
    end() {
      if (buffer.length > 0) {
        const rem = buffer;
        buffer = "";
        if (rem.startsWith("data:")) dataLines.push(rem.slice(5).trimStart());
      }
      flush();
    },
  };
}
