import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { ListingForm, toPayload } from "@/components/listings/listing-form";
import type { Neighbourhood } from "@/lib/types";

import { listingJson, staffUrl } from "./msw/handlers";
import { server } from "./msw/server";
import { nav } from "./nav-mock";
import { renderStaff } from "./render";

const hoods: Neighbourhood[] = [{ id: 1, name: "Sinza", slug: "sinza", ward: "Sinza", district: "Ubungo", center: { lat: -6.78, lng: 39.22 } }];

async function fillRequired(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText("Title"), "Room in Sinza");
  await user.selectOptions(screen.getByLabelText("Type"), "single_room");
  await user.selectOptions(screen.getByLabelText("Neighbourhood"), "1");
  await user.type(screen.getByLabelText("Monthly rent (TSh)"), "150000");
  await waitFor(() => expect(screen.getByRole("option", { name: "Mama Neema" })).toBeInTheDocument());
  await user.selectOptions(screen.getByLabelText("Landlord"), "1");
  await user.click(screen.getByTestId("map-pin"));
}

describe("ListingForm", () => {
  it("blocks a fractional rent and a missing pin before sending", async () => {
    let posted = false;
    server.use(http.post(staffUrl("listings"), () => { posted = true; return HttpResponse.json({}); }));
    const user = userEvent.setup();
    renderStaff(<ListingForm neighbourhoods={hoods} />);
    await user.type(screen.getByLabelText("Monthly rent (TSh)"), "1500.50");
    await user.click(screen.getByRole("button", { name: "Save draft" }));
    expect(await screen.findByText("Rent must be a whole number of TSh.")).toBeInTheDocument();
    expect(screen.getByText("Drop the pin on the map.")).toBeInTheDocument();
    expect(posted).toBe(false);
  });

  it("creates a draft with integer rent and the pin, then opens it", async () => {
    let body: Record<string, unknown> = {};
    server.use(
      http.post(staffUrl("listings"), async ({ request }) => {
        body = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json(listingJson({ id: 42 }), { status: 201 });
      }),
    );
    const user = userEvent.setup();
    renderStaff(<ListingForm neighbourhoods={hoods} />);
    await fillRequired(user);
    await user.click(screen.getByRole("button", { name: "Save draft" }));
    await waitFor(() => expect(nav.push).toHaveBeenCalledWith("/en/listings/42"));
    expect(body).toMatchObject({ title: "Room in Sinza", rent_tsh: 150000, neighbourhood: 1, landlord: 1, location: { lat: -6.78, lng: 39.27 } });
  });

  it("shows the server's field errors next to the fields", async () => {
    server.use(
      http.post(staffUrl("listings"), () =>
        HttpResponse.json({ detail: "Invalid", code: "invalid", field_errors: { neighborhood: ["Pick another area."] } }, { status: 400 }),
      ),
    );
    const user = userEvent.setup();
    renderStaff(<ListingForm neighbourhoods={hoods} />);
    await fillRequired(user);
    await user.click(screen.getByRole("button", { name: "Save draft" }));
    expect(await screen.findByText("Pick another area.")).toBeInTheDocument();
  });

  it("saves edits with PATCH", async () => {
    let method = "";
    server.use(http.patch(staffUrl("listings/7"), ({ request }) => { method = request.method; return HttpResponse.json(listingJson()); }));
    const user = userEvent.setup();
    renderStaff(<ListingForm neighbourhoods={hoods} listing={listingJson()} />);
    await user.clear(screen.getByLabelText("Title"));
    await user.type(screen.getByLabelText("Title"), "New title");
    await user.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(method).toBe("PATCH"));
    expect(nav.refresh).toHaveBeenCalled();
  });

  it("converts the form values to the API's integers", () => {
    const payload = toPayload({
      title: "x", description: "", listing_type: "house", rent_tsh: "200000", advance_months: "3", neighbourhood: "2", landlord: "5",
      landmark: "", amenities: [], luku_meter: "own", water_source: "none", water_tank: true, location: { lat: 1, lng: 2 },
    });
    expect(payload).toMatchObject({ rent_tsh: 200000, advance_months: 3, neighbourhood: 2, landlord: 5 });
  });
});
