import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { RegisterPage } from "../../pages/RegisterPage";
import { useAuth } from "../../auth/useAuth";

vi.mock("../../auth/useAuth");

function mockAuth(register: ReturnType<typeof vi.fn>) {
  vi.mocked(useAuth).mockReturnValue({
    accessToken: null,
    refreshToken: null,
    currentUser: null,
    org: null,
    entitlements: null,
    login: vi.fn(),
    register,
    logout: vi.fn(),
    refreshAccessToken: vi.fn(),
    switchOrg: vi.fn(),
    isAuthenticated: () => false,
  });
}

describe("RegisterPage", () => {
  it("submits email and password and calls register", async () => {
    const register = vi.fn().mockResolvedValue(undefined);
    mockAuth(register);

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <RegisterPage />
      </MemoryRouter>,
    );

    await user.type(screen.getByPlaceholderText("Email"), "new@b.com");
    await user.type(screen.getByPlaceholderText(/Password/), "pass1234");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    await waitFor(() => expect(register).toHaveBeenCalledWith("new@b.com", "pass1234"));
  });

  it("shows an error message when registration fails", async () => {
    const register = vi.fn().mockRejectedValue(new Error("An account with this email already exists"));
    mockAuth(register);

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <RegisterPage />
      </MemoryRouter>,
    );

    await user.type(screen.getByPlaceholderText("Email"), "dupe@b.com");
    await user.type(screen.getByPlaceholderText(/Password/), "pass1234");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    expect(await screen.findByText("An account with this email already exists")).toBeInTheDocument();
  });
});
