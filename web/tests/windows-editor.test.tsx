import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { BlockedDatesEditor } from "@/components/listings/blocked-dates-editor";
import { WindowsEditor } from "@/components/listings/windows-editor";

import { listingJson, staffUrl } from "./msw/handlers";
import { server } from "./msw/server";
import { nav } from "./nav-mock";
import { renderStaff } from "./render";

describe("WindowsEditor", () => {
  it("refuses a window that ends before it starts", async () => {
    const user = userEvent.setup();
    renderStaff(<WindowsEditor listingId={7} windows={[{ weekday: 0, start_time: "12:00:00", end_time: "09:00:00" }]} />);
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The window must end after it starts.");
  });

  it("replaces the whole set with PUT", async () => {
    let body: unknown;
    server.use(http.put(staffUrl("listings/7/windows"), async ({ request }) => { body = await request.json(); return HttpResponse.json(listingJson()); }));
    const user = userEvent.setup();
    renderStaff(<WindowsEditor listingId={7} windows={[{ weekday: 0, start_time: "09:00:00", end_time: "12:00:00" }]} />);
    await user.click(screen.getByRole("button", { name: "Add a window" }));
    await user.selectOptions(screen.getAllByLabelText("Day")[1], "5");
    await user.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(nav.refresh).toHaveBeenCalled());
    expect(body).toEqual({
      windows: [
        { weekday: 0, start_time: "09:00", end_time: "12:00" },
        { weekday: 5, start_time: "09:00", end_time: "12:00" },
      ],
    });
  });

  it("shows the server's overlap error", async () => {
    server.use(
      http.put(staffUrl("listings/7/windows"), () =>
        HttpResponse.json({ detail: "Invalid", code: "invalid", field_errors: { windows: ["Windows on Monday overlap."] } }, { status: 400 }),
      ),
    );
    const user = userEvent.setup();
    renderStaff(<WindowsEditor listingId={7} windows={[{ weekday: 0, start_time: "09:00", end_time: "12:00" }, { weekday: 0, start_time: "11:00", end_time: "13:00" }]} />);
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Windows on Monday overlap.");
  });
});

describe("BlockedDatesEditor", () => {
  it("lists the bookings a new blocked date affects", async () => {
    server.use(
      http.put(staffUrl("listings/7/blocked-dates"), () =>
        HttpResponse.json({ ...listingJson(), warnings: ["1 confirmed viewing on 2026-12-24 still stands."] }),
      ),
    );
    const user = userEvent.setup();
    renderStaff(<BlockedDatesEditor listingId={7} dates={[{ date: "2026-12-24", note: "" }]} />);
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByTestId("blocked-warnings")).toHaveTextContent("1 confirmed viewing on 2026-12-24 still stands.");
  });
});
