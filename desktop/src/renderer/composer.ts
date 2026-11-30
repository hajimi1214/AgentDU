import type { RuntimeStatus } from "../shared/protocol";

type ProviderProfile = NonNullable<RuntimeStatus["providerProfiles"]>[number];

export function canSubmitPrompt(
  sessionId: string | null,
  prompt: string,
  busy: boolean,
  profile: ProviderProfile | undefined,
): boolean {
  if (!sessionId || !prompt.trim() || busy || !profile) return false;
  if (profile.credentialAvailable) return true;

  try {
    return ["localhost", "127.0.0.1", "::1"].includes(new URL(profile.baseUrl ?? "").hostname);
  } catch {
    return false;
  }
}
