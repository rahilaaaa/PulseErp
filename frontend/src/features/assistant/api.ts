import api from "../../shared/api/axios";
import type { Capabilities, Question, Turn } from "./types";

export async function getCapabilities(signal: AbortSignal) {
  return (await api.get<Capabilities>("/assistant/capabilities/", { signal })).data;
}

export async function sendMessage(context: string, question: Question, signal: AbortSignal) {
  return (await api.post<Turn>("/assistant/messages/", { context, ...question }, { signal })).data;
}
