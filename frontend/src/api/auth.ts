import { apiRequest } from "./client";

export interface RegisterInput {
  email: string;
  password: string;
}

export interface LoginInput {
  email: string;
  password: string;
}

export interface UserRead {
  id: string;
  email: string;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface RegisterResponse {
  user: UserRead;
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface AccessTokenResponse {
  access_token: string;
  token_type: string;
}

export const authApi = {
  register: (input: RegisterInput) =>
    apiRequest<RegisterResponse>("/auth/register", { method: "POST", body: input, skipAuthRefresh: true }),

  login: (input: LoginInput) =>
    apiRequest<TokenResponse>("/auth/login", { method: "POST", body: input, skipAuthRefresh: true }),

  refresh: (refreshToken: string) =>
    apiRequest<AccessTokenResponse>("/auth/refresh", {
      method: "POST",
      body: { refresh_token: refreshToken },
      skipAuthRefresh: true,
    }),

  me: () => apiRequest<UserRead>("/auth/me"),
};
