import { afterEach, describe, expect, it, vi } from "vitest";
import { copyText } from "../../utils/copyText";

const originalSecure = Object.getOwnPropertyDescriptor(window, "isSecureContext");

function setSecure(value: boolean) {
  Object.defineProperty(window, "isSecureContext", { configurable: true, value });
}

afterEach(() => {
  if (originalSecure) Object.defineProperty(window, "isSecureContext", originalSecure);
  vi.restoreAllMocks();
  Reflect.deleteProperty(navigator, "clipboard");
  Reflect.deleteProperty(document, "execCommand");
});

describe("copyText", () => {
  it("uses the Clipboard API on secure pages", async () => {
    setSecure(true);
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText } });
    expect(await copyText("hello")).toBe(true);
    expect(writeText).toHaveBeenCalledWith("hello");
  });

  it("falls back to execCommand on plain HTTP, where the Clipboard API is missing", async () => {
    setSecure(false);
    const execCommand = vi.fn().mockReturnValue(true);
    Object.defineProperty(document, "execCommand", { configurable: true, value: execCommand });
    expect(await copyText("http-link")).toBe(true);
    expect(execCommand).toHaveBeenCalledWith("copy");
    expect(document.querySelector("textarea")).toBeNull(); // temporary element cleaned up
  });

  it("reports failure instead of pretending to copy", async () => {
    setSecure(false);
    Object.defineProperty(document, "execCommand", { configurable: true, value: vi.fn().mockReturnValue(false) });
    expect(await copyText("x")).toBe(false);
  });
});
