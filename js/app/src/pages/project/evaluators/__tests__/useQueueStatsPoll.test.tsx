import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useQueueStatsPoll } from "../evaluationQueueStatParts";

function QueueStatsFetchKey() {
  const { fetchKey } = useQueueStatsPoll("refresh");
  return <output>{fetchKey}</output>;
}

function setPageVisibility(visibilityState: DocumentVisibilityState) {
  Object.defineProperty(document, "visibilityState", {
    configurable: true,
    get: () => visibilityState,
  });
  document.dispatchEvent(new Event("visibilitychange"));
}

describe("useQueueStatsPoll", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    vi.useFakeTimers();
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
    setPageVisibility("visible");
    vi.useRealTimers();
  });

  it("stops polling while the page is hidden and polls once when it is shown", () => {
    act(() => root.render(<QueueStatsFetchKey />));
    act(() => setPageVisibility("hidden"));

    act(() => {
      vi.advanceTimersByTime(90_000);
    });

    expect(container.textContent).toBe("refresh:0");

    act(() => setPageVisibility("visible"));

    expect(container.textContent).toBe("refresh:1");
  });
});
