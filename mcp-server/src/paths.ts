import { realpath } from "node:fs/promises";
import { homedir } from "node:os";
import { isAbsolute, join, resolve } from "node:path";

// Same config directory as SKILL.md Step 0. An empty XDG_CONFIG_HOME falls
// through to ~/.config.
export function configRoot(env: NodeJS.ProcessEnv = process.env): string {
  return join(env.XDG_CONFIG_HOME || join(homedir(), ".config"), "personify");
}

export type VoiceGuide = { path: string; realpath: string };

// SKILL.md Step 0 order: first candidate that resolves wins. `realpath` is
// what a Read rule must name for a symlinked guide.
export async function resolveVoiceGuide(
  env: NodeJS.ProcessEnv = process.env,
): Promise<VoiceGuide | null> {
  const candidates = [
    env.PERSONIFY_VOICE,
    join(configRoot(env), "VOICE.md"),
  ].filter((c): c is string => Boolean(c));
  for (const candidate of candidates) {
    const path = isAbsolute(candidate) ? candidate : resolve(candidate);
    try {
      return { path, realpath: await realpath(candidate) };
    } catch {
      // Try the next candidate.
    }
  }
  // No guide is a supported state: the skill falls back to VOICE.example.md,
  // which the installPath Read rule already covers.
  return null;
}
