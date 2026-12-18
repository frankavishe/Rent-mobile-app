import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { VisitReview } from "@/components/scouting/visit-review";

import { staffUrl, visitJson } from "./msw/handlers";
import { server } from "./msw/server";
import { nav } from "./nav-mock";
import { renderStaff } from "./render";

describe("VisitReview", () => {
  it("loads the consent slip through the staff proxy", () => {
    renderStaff(<VisitReview visit={visitJson()} />);
    const slip = screen.getByRole("img", { name: "Signed consent slip" });
    expect(slip).toHaveAttribute("src", "/api/staff/scouting/consents/31/slip");
    expect(slip.getAttribute("src")).not.toContain("/media/");
  });

  it("shows the distance, the mismatch badge and the checklist", () => {
    renderStaff(<VisitReview visit={visitJson({ distance_m: 420, location_mismatch: true, is_mocked_location: true })} />);
    expect(screen.getByTestId("distance")).toHaveTextContent("420 m from the pin");
    expect(screen.getByTestId("mismatch")).toHaveTextContent("Outside the 150 m radius");
    expect(screen.getByText("Mocked location")).toBeInTheDocument();
    const checklist = screen.getByTestId("checklist");
    expect(checklist).toHaveTextContent("Mama Rehema");
    expect(checklist).toHaveTextContent("TSh 180,000");
  });

  it("requires a reason to reject", async () => {
    let body: unknown = null;
    server.use(http.post(staffUrl("scouting/visits/21/reject"), async ({ request }) => {
      body = await request.json();
      return HttpResponse.json(visitJson({ status: "rejected", allowed_actions: [] }));
    }));
    const user = userEvent.setup();
    renderStaff(<VisitReview visit={visitJson()} />);
    await user.click(within(screen.getByTestId("action-bar")).getByRole("button", { name: "Reject" }));
    await user.click(await screen.findByRole("button", { name: "Confirm" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/reason/i);
    expect(body).toBeNull();
    await user.type(screen.getByLabelText("Reason"), "Video too dark");
    await user.click(screen.getByRole("button", { name: "Confirm" }));
    await waitFor(() => expect(body).toEqual({ reason: "Video too dark" }));
    expect(nav.refresh).toHaveBeenCalled();
  });

  it("approves and refreshes", async () => {
    let called = false;
    server.use(http.post(staffUrl("scouting/visits/21/approve"), () => {
      called = true;
      return HttpResponse.json(visitJson({ status: "approved", allowed_actions: [] }));
    }));
    const user = userEvent.setup();
    renderStaff(<VisitReview visit={visitJson()} />);
    await user.click(screen.getByRole("button", { name: "Approve" }));
    await user.click(await screen.findByRole("button", { name: "Confirm" }));
    await waitFor(() => expect(called).toBe(true));
    expect(nav.refresh).toHaveBeenCalled();
  });

  it("asks to confirm an unconfirmed slip before approving", () => {
    const visit = visitJson({
      allowed_actions: ["reject", "confirm_consent"],
      consent: { ...visitJson().consent!, needs_confirmation: true, verified_at: null, confirmed_by: null },
    });
    renderStaff(<VisitReview visit={visit} />);
    const bar = screen.getByTestId("action-bar");
    expect(within(bar).queryByRole("button", { name: "Approve" })).toBeNull();
    expect(within(bar).getByRole("button", { name: "Confirm consent slip" })).toBeInTheDocument();
    expect(screen.getByText("Confirm the consent slip before approving.")).toBeInTheDocument();
  });
});
