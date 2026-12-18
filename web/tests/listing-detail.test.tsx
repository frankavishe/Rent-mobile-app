import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { ListingDetailView } from "@/components/listings/listing-detail";

import { listingJson, staffUrl } from "./msw/handlers";
import { server } from "./msw/server";
import { nav } from "./nav-mock";
import { renderStaff } from "./render";

describe("ListingDetailView", () => {
  it("shows only the actions the server allows", () => {
    renderStaff(<ListingDetailView listing={listingJson({ allowed_actions: ["mark_verified", "unpublish"] })} neighbourhoods={[]} />);
    const bar = screen.getByTestId("action-bar");
    expect(within(bar).getByRole("button", { name: "Mark verified" })).toBeInTheDocument();
    expect(within(bar).queryByRole("button", { name: /rented/i })).toBeNull();
  });

  it("marks verified after confirming and refreshes", async () => {
    let called = false;
    server.use(http.post(staffUrl("listings/7/mark-verified"), () => { called = true; return HttpResponse.json(listingJson({ status: "verified" })); }));
    const user = userEvent.setup();
    renderStaff(<ListingDetailView listing={listingJson()} neighbourhoods={[]} />);
    await user.click(screen.getByRole("button", { name: "Mark verified" }));
    expect(await screen.findByText("Publish this listing to tenants?")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Confirm" }));
    await waitFor(() => expect(called).toBe(true));
    expect(nav.refresh).toHaveBeenCalled();
  });

  it("refreshes on a 409 conflict", async () => {
    server.use(
      http.post(staffUrl("listings/7/mark-verified"), () =>
        HttpResponse.json({ detail: "Already verified.", code: "conflict", status: "verified" }, { status: 409 }),
      ),
    );
    const user = userEvent.setup();
    renderStaff(<ListingDetailView listing={listingJson()} neighbourhoods={[]} />);
    await user.click(screen.getByRole("button", { name: "Mark verified" }));
    await user.click(await screen.findByRole("button", { name: "Confirm" }));
    await waitFor(() => expect(nav.refresh).toHaveBeenCalled());
  });

  it("explains scout listings", () => {
    renderStaff(<ListingDetailView listing={listingJson({ source: "scout", allowed_actions: [] })} neighbourhoods={[]} />);
    expect(screen.queryByRole("button", { name: "Mark verified" })).toBeNull();
    expect(screen.getByText(/scout/i)).toBeInTheDocument();
  });

  it("loads the history tab from the audit log", async () => {
    server.use(
      http.get(staffUrl("audit"), ({ request }) => {
        const url = new URL(request.url);
        expect(url.searchParams.get("object_type")).toBe("listings.listing");
        expect(url.searchParams.get("object_id")).toBe("7");
        return HttpResponse.json({ count: 1, next: null, previous: null, results: [{ id: 1, actor: { id: 1, full_name: "Demo Staff" }, action: "listing.create", object_type: "listings.listing", object_id: "7", object_repr: "x", reason: "", changes: {}, created_at: "2026-12-01T10:00:00Z" }] });
      }),
    );
    const user = userEvent.setup();
    renderStaff(<ListingDetailView listing={listingJson()} neighbourhoods={[]} />);
    await user.click(screen.getByRole("tab", { name: "History" }));
    expect(await screen.findByText("listing.create")).toBeInTheDocument();
  });
});
