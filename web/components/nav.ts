/** Sidebar groups. Areas whose screens aren't built yet stay out of the menu (no stubs). */
export type NavItem = { key: string; href: string };
export type NavGroup = { key: string; items: NavItem[] };

export const NAV: NavGroup[] = [
  { key: "dashboard", items: [{ key: "dashboard", href: "/dashboard" }] },
  {
    key: "listings",
    items: [
      { key: "allListings", href: "/listings" },
      { key: "landlords", href: "/listings/landlords" },
      { key: "neighbourhoods", href: "/listings/neighbourhoods" },
      { key: "favourites", href: "/listings/favourites" },
    ],
  },
  { key: "audit", items: [{ key: "audit", href: "/audit" }] },
];
