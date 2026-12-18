import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { CARD_LINKS, DashboardCards } from "@/components/dashboard-cards";

import { dashboardJson } from "./msw/handlers";
import { renderStaff } from "./render";

describe("DashboardCards", () => {
  it("shows every count", () => {
    renderStaff(<DashboardCards data={dashboardJson()} />);
    expect(screen.getByTestId("count-listings_draft")).toHaveTextContent("3");
    expect(screen.getByTestId("count-rent_overdue")).toHaveTextContent("1");
    expect(screen.getByTestId("count-commissions_owed")).toHaveTextContent("0");
  });

  it("links draft listings to the filtered list", () => {
    renderStaff(<DashboardCards data={dashboardJson()} />);
    const link = screen.getByTestId("count-listings_draft").closest("a");
    expect(link).toHaveAttribute("href", `/en${CARD_LINKS.listings_draft}`);
  });

  it("does not link cards for areas without screens yet", () => {
    renderStaff(<DashboardCards data={dashboardJson()} />);
    expect(screen.getByTestId("count-payouts_failed").closest("a")).toBeNull();
  });

  it("breaks failed payouts down by app", () => {
    renderStaff(<DashboardCards data={dashboardJson()} />);
    const list = screen.getByRole("list", { name: "By area" });
    expect(list).toHaveTextContent("Deals: 1");
    expect(list).toHaveTextContent("Rent: 1");
    expect(list).not.toHaveTextContent("Moving");
  });
});
