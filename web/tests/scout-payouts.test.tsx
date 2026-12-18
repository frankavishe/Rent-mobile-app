import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { PayoutsTable } from "@/components/scouting/payouts-table";

import { payoutJson, scoutJson, staffUrl } from "./msw/handlers";
import { server } from "./msw/server";
import { nav } from "./nav-mock";
import { renderStaff } from "./render";

const rows = [
  payoutJson({ id: 41 }),
  payoutJson({ id: 42 }),
  payoutJson({ id: 43, status: "paid", paid_at: "2026-12-05T10:00:00Z", allowed_actions: ["revert"] }),
];

describe("PayoutsTable", () => {
  it("marks the selected payouts paid in one call", async () => {
    let body: unknown = null;
    server.use(http.post(staffUrl("scouting/payouts/mark-paid"), async ({ request }) => {
      body = await request.json();
      return HttpResponse.json({ updated: [payoutJson({ id: 41, status: "paid" })], skipped: [] });
    }));
    const user = userEvent.setup();
    renderStaff(<PayoutsTable rows={rows} count={3} scouts={[scoutJson()]} />);
    const button = screen.getByRole("button", { name: "Mark paid" });
    expect(button).toBeDisabled();
    // Each row renders twice (table + phone cards): take the first checkbox.
    await user.click(screen.getAllByRole("checkbox", { name: "Select payout 41" })[0]);
    await user.click(screen.getByRole("button", { name: "Mark 1 paid" }));
    await waitFor(() => expect(body).toEqual({ ids: [41] }));
    expect(nav.refresh).toHaveBeenCalled();
  });

  it("selects every pending payout on the page", async () => {
    const user = userEvent.setup();
    renderStaff(<PayoutsTable rows={rows} count={3} scouts={[]} />);
    await user.click(screen.getByRole("checkbox", { name: "Select all pending on this page" }));
    expect(screen.getByRole("button", { name: "Mark 2 paid" })).toBeEnabled();
  });

  it("requires a reason to revert", async () => {
    let body: unknown = null;
    server.use(http.post(staffUrl("scouting/payouts/43/revert"), async ({ request }) => {
      body = await request.json();
      return HttpResponse.json(payoutJson({ id: 43 }));
    }));
    const user = userEvent.setup();
    renderStaff(<PayoutsTable rows={rows} count={3} scouts={[]} />);
    await user.click(screen.getAllByRole("button", { name: "Revert to pending" })[0]);
    await user.click(await screen.findByRole("button", { name: "Confirm" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/reason/i);
    expect(body).toBeNull();
    await user.type(screen.getByLabelText("Reason"), "Paid the wrong scout");
    await user.click(screen.getByRole("button", { name: "Confirm" }));
    await waitFor(() => expect(body).toEqual({ reason: "Paid the wrong scout" }));
  });
});
