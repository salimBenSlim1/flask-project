// Streams an answer. Server-sent events: `sources` once, many `token`, then `done` (or `error`).
export async function askStream(docId, { question, history }, { signal, onSources, onToken }) {
  const res = await authedResponse(`/documents/${docId}/ask`, {
    method: "POST",
    json: { question, history, stream: true },
    signal,
  });
  if (!res.ok) throw await toError(res);
  if (!res.body) {
    throw new ApiError(502, "stream_unavailable", "The server did not provide a response stream.");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let completed = false;

  // Parse one complete SSE frame. Data fields may span multiple lines.
  const dispatch = (frame) => {
    let event = "message";
    const data = [];
    for (const line of frame.split(/\\r\\n|\\n|\\r/)) {
      if (!line || line.startsWith(":")) continue;
      const separator = line.indexOf(":");
      const field = separator < 0 ? line : line.slice(0, separator);
      const value = separator < 0 ? "" : line.slice(separator + 1).replace(/^ /, "");
      if (field === "event") event = value;
      else if (field === "data") data.push(value);
    }
    if (!data.length) return;

    let payload;
    try {
      payload = JSON.parse(data.join("\\n"));
    } catch {
      throw new ApiError(502, "invalid_stream", "The server sent an invalid streaming response.");
    }

    if (event === "sources") onSources(payload);
    else if (event === "token" && typeof payload.text === "string") onToken(payload.text);
    else if (event === "error") {
      throw new ApiError(502, payload.code || "stream_error", payload.message || "The AI response failed.");
    } else if (event === "done") {
      completed = true;
    }
  };

  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      // Keep incomplete frames in the buffer; delimiters can cross network chunks.
      let boundary;
      while ((boundary = /\\r\\n\\r\\n|\\n\\n|\\r\\r/.exec(buffer))) {
        dispatch(buffer.slice(0, boundary.index));
        buffer = buffer.slice(boundary.index + boundary[0].length);
      }
    }

    buffer += decoder.decode();
    if (buffer.trim()) dispatch(buffer);
    if (!completed) {
      throw new ApiError(502, "stream_incomplete", "The connection ended before the answer was complete. Please try again.");
    }
  } finally {
    reader.releaseLock();
  }
}
