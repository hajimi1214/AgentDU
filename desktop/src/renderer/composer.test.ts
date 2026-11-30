import { describe, expect, it } from "vitest";
import { canSubmitPrompt } from "./composer";

const remoteProvider = {
  name: "OpenAI",
  model: "gpt-6.2-astra",
  default: true,
  credentialAvailable: true,
  baseUrl: "https://api.example.com/v1",
};

describe("canSubmitPrompt", () => {
  it("allows a configured remote provider with a credential", () => {
    expect(canSubmitPrompt("session-1", "Fix a bug", false, remoteProvider)).toBe(true);
  });

  it("blocks a remote provider whose credential is unavailable", () => {
    expect(canSubmitPrompt("session-1", "Fix a bug", false, {
      ...remoteProvider,
      credentialAvailable: false,
    })).toBe(false);
  });

  it("allows a local provider without a credential", () => {
    expect(canSubmitPrompt("session-1", "Fix a bug", false, {
      ...remoteProvider,
      credentialAvailable: false,
      baseUrl: "http://127.0.0.1:8000/v1",
    })).toBe(true);
  });

  it("blocks empty, busy, or sessionless submissions", () => {
    expect(canSubmitPrompt(null, "Fix a bug", false, remoteProvider)).toBe(false);
    expect(canSubmitPrompt("session-1", "  ", false, remoteProvider)).toBe(false);
    expect(canSubmitPrompt("session-1", "Fix a bug", true, remoteProvider)).toBe(false);
  });
});
