import { act, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { LoginForm, RESEND_SECONDS } from "@/components/login-form";

import { server } from "./msw/server";
import { nav } from "./nav-mock";
import { renderStaff } from "./render";

const AUTH = "http://localhost:3000/api/auth";

describe("LoginForm", () => {
  it("asks for the code, then signs in and goes to next", async () => {
    const assign = vi.fn();
    vi.stubGlobal("location", { ...window.location, assign });
    nav.search = "next=%2Fen%2Flistings";
    let sentPhone = "";
    server.use(
      http.post(`${AUTH}/request`, async ({ request }) => {
        sentPhone = ((await request.json()) as { phone: string }).phone;
        return HttpResponse.json({ sent: true });
      }),
      http.post(`${AUTH}/verify`, () => HttpResponse.json({ user: { id: 1 } })),
    );
    const user = userEvent.setup();
    renderStaff(<LoginForm />);
    await user.type(screen.getByLabelText("Phone number"), "0711000001");
    await user.click(screen.getByRole("button", { name: "Send code" }));
    expect(await screen.findByLabelText("6-digit code")).toBeInTheDocument();
    expect(sentPhone).toBe("0711000001");
    expect(screen.getByTestId("resend-timer")).toHaveTextContent(String(RESEND_SECONDS));
    await user.type(screen.getByLabelText("6-digit code"), "123456");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(assign).toHaveBeenCalledWith("/en/listings"));
    vi.unstubAllGlobals();
  });

  it("shows the same neutral message for a wrong code and for a non-staff number", async () => {
    server.use(
      http.post(`${AUTH}/request`, () => HttpResponse.json({ sent: true })),
      http.post(`${AUTH}/verify`, () => HttpResponse.json({ detail: "x", code: "invalid_code" }, { status: 400 })),
    );
    const user = userEvent.setup();
    renderStaff(<LoginForm />);
    await user.type(screen.getByLabelText("Phone number"), "0700000097");
    await user.click(screen.getByRole("button", { name: "Send code" }));
    await user.type(await screen.findByLabelText("6-digit code"), "000000");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("That code is not right, or this number has no staff access.");
  });

  it("checks the code is six digits before sending it", async () => {
    server.use(http.post(`${AUTH}/request`, () => HttpResponse.json({ sent: true })));
    const user = userEvent.setup();
    renderStaff(<LoginForm />);
    await user.type(screen.getByLabelText("Phone number"), "0711000001");
    await user.click(screen.getByRole("button", { name: "Send code" }));
    await user.type(await screen.findByLabelText("6-digit code"), "12");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
  });

  it("offers Resend only after the timer runs out", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    server.use(http.post(`${AUTH}/request`, () => HttpResponse.json({ sent: true })));
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    renderStaff(<LoginForm />);
    await user.type(screen.getByLabelText("Phone number"), "0711000001");
    await user.click(screen.getByRole("button", { name: "Send code" }));
    await screen.findByTestId("resend-timer");
    expect(screen.queryByRole("button", { name: "Resend the code" })).toBeNull();
    for (let i = 0; i < RESEND_SECONDS; i++) {
      await act(async () => {
        vi.advanceTimersByTime(1000);
      });
    }
    expect(screen.getByRole("button", { name: "Resend the code" })).toBeInTheDocument();
    vi.useRealTimers();
  });

  it("works in Swahili", () => {
    renderStaff(<LoginForm />, { locale: "sw" });
    expect(screen.getByRole("button", { name: /tuma/i })).toBeInTheDocument();
  });
});
