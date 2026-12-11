// The ElevenLabs voices, with their labels (gender, age), kept while the app is open (window.VOICES in the old app).
// Shared by the Voice step (choosing it) and the Actor step (actors that fit the voice come first).
import { api } from "../../lib/api";

export type VoiceT = { voice_id: string; name: string; about?: string; preview?: string; gender?: string; age?: string };

let VOICES: VoiceT[] | null = null;

export const peekVoices = () => VOICES;
export async function loadVoices(): Promise<VoiceT[]> {
  return VOICES || (VOICES = await api<VoiceT[]>("/api/voices", {}, true));
}

/** The voice's gender in the actors' words ("man" / "woman"), "" when ElevenLabs doesn't say. */
export function voiceGender(v?: VoiceT | null): "" | "man" | "woman" {
  const g = (v?.gender || "").toLowerCase();
  return g.startsWith("fem") || g === "woman" ? "woman" : g === "male" || g === "man" ? "man" : "";
}

/** The actors that fit the voice first; the others keep their order after them. */
export function fitFirst<T extends { gender?: string }>(list: T[], gender: string): T[] {
  return gender ? [...list.filter((x) => x.gender === gender), ...list.filter((x) => x.gender !== gender)] : list;
}

/** True when both are known and differ: a man's face with a woman's voice, or the other way round. */
export const mismatch = (actorGender?: string, gender?: string) => !!actorGender && !!gender && actorGender !== gender;
