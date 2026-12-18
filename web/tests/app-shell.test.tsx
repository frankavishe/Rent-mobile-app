import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { AppShell } from "@/components/app-shell";
import { NAV } from "@/components/nav";

import { nav } from "./nav-mock";
import { renderStaff } from "./render";

describe("AppShell", () => {
  it("lists only the areas the web has, with the current page marked", () => {
    nav.pathname = "/listings/7";
    renderStaff(<AppShell><p>content</p></AppShell>);
    const sidebar = screen.getByTestId("sidebar");
    const links = within(sidebar).getAllByRole("link");
    expect(links.map((l) => l.getAttribute("href"))).toEqual(NAV.flatMap((g) => g.items.map((i) => `/en${i.href}`)));
    expect(within(sidebar).getByRole("link", { name: "All listings" })).toHaveAttribute("aria-current", "page");
    expect(within(sidebar).getByRole("link", { name: "Landlords" })).not.toHaveAttribute("aria-current");
    expect(screen.getByText("content")).toBeInTheDocument();
  });

  it("switches language on the same page", async () => {
    nav.pathname = "/listings";
    const user = userEvent.setup();
    renderStaff(<AppShell><p /></AppShell>);
    await user.selectOptions(screen.getByLabelText("Language"), "sw");
    expect(nav.replace).toHaveBeenCalledWith("/listings", { locale: "sw" });
  });

  it("shows who is signed in", () => {
    renderStaff(<AppShell><p /></AppShell>);
    expect(screen.getByText(/Demo Staff/)).toBeInTheDocument();
  });

  it("opens the menu drawer on a phone", async () => {
    const user = userEvent.setup();
    renderStaff(<AppShell><p /></AppShell>);
    await user.click(screen.getByRole("button", { name: "Menu" }));
    expect(await screen.findByTestId("nav-drawer")).toBeInTheDocument();
  });
});
