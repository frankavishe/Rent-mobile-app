import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { MediaManager, photoErrors, videoErrors } from "@/components/listings/media-manager";
import type { Media } from "@/lib/types";

import { staffUrl } from "./msw/handlers";
import { server } from "./msw/server";
import { nav } from "./nav-mock";
import { renderStaff } from "./render";

const t = (key: string, v?: Record<string, string | number>) => `${key}${v?.name ? `:${v.name}` : ""}`;
const file = (name: string, type: string, size = 100) => {
  const f = new File(["x"], name, { type });
  Object.defineProperty(f, "size", { value: size });
  return f;
};
const media = (id: number, order: number): Media => ({ id, kind: "photo", order, file_url: `/media/${id}.jpg`, thumbnail_url: `/media/${id}_t.jpg` });

describe("media rules", () => {
  it("accepts jpg, png and webp up to 10 MB", () => {
    expect(photoErrors([file("a.jpg", "image/jpeg"), file("b.webp", "image/webp")], t)).toEqual([]);
    expect(photoErrors([file("c.gif", "image/gif")], t)).toEqual(["photoType:c.gif"]);
    expect(photoErrors([file("d.png", "image/png", 11 * 1024 * 1024)], t)).toEqual(["photoSize:d.png"]);
  });

  it("needs an mp4 with a poster", () => {
    expect(videoErrors(file("v.mov", "video/quicktime"), file("p.jpg", "image/jpeg"), t)).toEqual(["videoType"]);
    expect(videoErrors(file("v.mp4", "video/mp4"), null, t)).toEqual(["posterRequired"]);
    expect(videoErrors(file("v.mp4", "video/mp4", 201 * 1024 * 1024), file("p.jpg", "image/jpeg"), t)).toEqual(["videoSize"]);
    expect(videoErrors(file("v.mp4", "video/mp4"), file("p.jpg", "image/jpeg"), t)).toEqual([]);
  });
});

describe("MediaManager", () => {
  it("refuses a wrong photo type without uploading", async () => {
    const send = vi.spyOn(XMLHttpRequest.prototype, "send");
    renderStaff(<MediaManager listingId={7} media={[]} />);
    fireEvent.change(screen.getByLabelText("Add photos"), { target: { files: [file("x.gif", "image/gif")] } });
    expect(await screen.findByText("x.gif: photos must be JPEG, PNG or WebP.")).toBeInTheDocument();
    expect(send).not.toHaveBeenCalled();
    send.mockRestore();
  });

  it("reorders by swapping positions", async () => {
    const patches: { id: string; order: number }[] = [];
    server.use(
      http.patch(staffUrl("listings/7/media/:id"), async ({ request, params }) => {
        patches.push({ id: String(params.id), ...((await request.json()) as { order: number }) });
        return HttpResponse.json({});
      }),
    );
    const user = userEvent.setup();
    renderStaff(<MediaManager listingId={7} media={[media(1, 0), media(2, 1), media(3, 2)]} />);
    await user.click(screen.getAllByRole("button", { name: "Move down" })[0]);
    await waitFor(() => expect(nav.refresh).toHaveBeenCalled());
    expect(patches).toEqual([{ id: "1", order: 1 }, { id: "2", order: 0 }]);
  });

  it("shows the server's refusal to remove the last item of a verified listing", async () => {
    server.use(
      http.delete(staffUrl("listings/7/media/1"), () =>
        HttpResponse.json({ detail: "A verified listing needs at least one photo or video.", code: "no_media" }, { status: 400 }),
      ),
    );
    const user = userEvent.setup();
    renderStaff(<MediaManager listingId={7} media={[media(1, 0)]} />);
    await user.click(screen.getByRole("button", { name: "Remove this item?" }));
    await user.click(await screen.findByRole("button", { name: "Confirm" }));
    expect(await screen.findByText("A verified listing needs at least one photo or video.")).toBeInTheDocument();
  });
});
