import { apiRequest } from "./client";
import type { BacktestResultsResponse, RunBacktestInput } from "./types";

export const backtestingApi = {
  getResults: () => apiRequest<BacktestResultsResponse>("/backtesting/results"),

  run: (input: RunBacktestInput) =>
    apiRequest<BacktestResultsResponse>("/backtesting/run", { method: "POST", body: input }),
};
