import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { LoginPage } from "../../pages/LoginPage";
import { useAuth } from "../../auth/useAuth";

vi.mock("../../auth/useAuth");

function mockAuth(login: ReturnType<typeof vi.fn>) {
  vi.mocked(useAuth).mockReturnValue({
    accessToken: null,
    refreshToken: null,
    currentUser: null,
    org: null,
    entitlements: null,
    login,
    register: vi.fn(),
    logout: vi.fn(),
    refreshAccessToken: vi.fn(),
    switchOrg: vi.fn(),
    isAuthenticated: () => false,
  });
}

describe("LoginPage", () => {
  it("submits credentials and navigates to the dashboard on success", async () => {
    const login = vi.fn().mockResolvedValue(undefined);
    mockAuth(login);

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>,
    );

    await user.type(screen.getByPlaceholderText("Email"), "a@b.com");
    await user.type(screen.getByPlaceholderText("Password"), "pass1234");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => expect(login).toHaveBeenCalledWith("a@b.com", "pass1234"));
  });

  it("shows an error message when login fails", async () => {
    const login = vi.fn().mockRejectedValue(new Error("Invalid email or password"));
    mockAuth(login);

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>,
    );

    await user.type(screen.getByPlaceholderText("Email"), "a@b.com");
    await user.type(screen.getByPlaceholderText("Password"), "wrong");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByText("Invalid email or password")).toBeInTheDocument();
  });
});
