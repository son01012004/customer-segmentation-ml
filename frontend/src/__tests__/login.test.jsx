import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import Login from "../components/Login.jsx";

describe("Login", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows demo account hints", () => {
    render(<Login onLogin={() => {}} />);
    expect(screen.getByText("Demo accounts")).toBeTruthy();
    expect(screen.getByText(/admin \/ admin123/)).toBeTruthy();
    expect(screen.getByText(/marketer \/ marketer123/)).toBeTruthy();
  });

  it("logs in and calls onLogin with the user profile", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        access_token: "jwt-token",
        token_type: "bearer",
        user: { id: 1, username: "admin", role: "admin" },
      }),
    });
    vi.stubGlobal("fetch", fetchMock);
    const onLogin = vi.fn();
    render(<Login onLogin={onLogin} />);

    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(onLogin).toHaveBeenCalledWith({ id: 1, username: "admin", role: "admin" }));
    const [, options] = fetchMock.mock.calls[0];
    expect(options.method).toBe("POST");
  });

  it("shows the error message when login fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        statusText: "Unauthorized",
        json: async () => ({ detail: "incorrect username or password" }),
      }),
    );
    render(<Login onLogin={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() =>
      expect(screen.getByText("incorrect username or password")).toBeTruthy(),
    );
  });
});
