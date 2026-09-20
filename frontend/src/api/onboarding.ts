import { apiRequest } from "./client";
import type { AskQuestionResponse, ModuleGuidesResponse } from "./types";

export const onboardingApi = {
  getGuides: () => apiRequest<ModuleGuidesResponse>("/onboarding/guides"),

  ask: (question: string) =>
    apiRequest<AskQuestionResponse>("/onboarding/ask", { method: "POST", body: { question } }),
};
