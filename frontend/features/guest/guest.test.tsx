import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PolicyLibrary } from "@/features/policies/policy-library";
import { ProjectOverview } from "@/features/projects/project-detail";
import { RequireSession } from "@/features/session/require-session";
import { UploadPanel } from "@/features/videos/upload-panel";
import { SESSION, fakeApi, project, renderApp } from "@/test-utils/app";
import { GuestBanner } from "./guest-banner";
import { GuestStart } from "./guest-start";

const router = { replace: vi.fn(), push: vi.fn() };
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => "/projects",
  useSearchParams: () => new URLSearchParams(),
}));

const ANONYMOUS = { "GET /auth/session": { status: 401, body: { code: "not_authenticated" } } };
const OFFER = {
  enabled: true,
  minutes: 120,
  max_upload_bytes: 30 * 1024 * 1024,
  max_video_seconds: 15,
  analyses: 3,
  corrections: 3,
  policies: [
    { id: "a", name: "Sample advert rules", summary: "For the sample.", rules: ["No Zestra"] },
    { id: "b", name: "Restricted products", summary: "Alcohol.", rules: ["No alcohol"] },
  ],
};
const GUEST = {
  ...SESSION,
  user: { ...SESSION.user, email: null, display_name: "Guest", guest: true },
};

beforeEach(() => {
  router.push.mockReset();
  router.replace.mockReset();
});
afterEach(() => vi.unstubAllGlobals());

describe("GuestStart", () => {
  it("states the limits and starts with the chosen policy", async () => {
    const api = fakeApi({
      ...ANONYMOUS,
      "GET /auth/guest": { status: 200, body: OFFER },
      "POST /auth/guest": { status: 201, body: { session: GUEST, project_id: "p1" } },
    });
    renderApp(<GuestStart />);
    await userEvent.click(await screen.findByRole("radio", { name: /Restricted products/ }));
    expect(screen.getByText(/Up to 15 seconds and 30 MB per video/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Start the live demo" }));
    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/projects/p1"));
    expect(api.calls.find((c) => c.method === "POST")!.body).toEqual({ policy: "b" });
  });

  it("points to the saved sample, and starts nothing, when the demo is not running", async () => {
    fakeApi({
      ...ANONYMOUS,
      "GET /auth/guest": { status: 200, body: { ...OFFER, enabled: false } },
    });
    renderApp(<GuestStart />);
    expect(await screen.findByText("The live demo is not running here.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Start/ })).not.toBeInTheDocument();
  });

  it("says when today's places are used up", async () => {
    const detail = "The live demo has reached today's limit. Try again tomorrow.";
    fakeApi({
      ...ANONYMOUS,
      "GET /auth/guest": { status: 200, body: OFFER },
      "POST /auth/guest": { status: 429, body: { detail, code: "guest_full" } },
    });
    renderApp(<GuestStart />);
    await userEvent.click(await screen.findByRole("button", { name: "Start the live demo" }));
    expect(await screen.findByText(detail)).toBeInTheDocument();
  });
});

describe("GuestBanner", () => {
  it("is shown only to a guest", async () => {
    const api = fakeApi({ "GET /auth/session": { status: 200, body: SESSION } });
    renderApp(<GuestBanner />);
    await waitFor(() => expect(api.calls).toHaveLength(1));
    expect(screen.queryByText("Live demo.")).not.toBeInTheDocument();
  });

  it("asks before erasing, then ends the session", async () => {
    const api = fakeApi({
      "GET /auth/session": { status: 200, body: GUEST },
      "DELETE /auth/guest": { status: 204 },
    });
    renderApp(<GuestBanner />);
    await userEvent.click(await screen.findByRole("button", { name: "End and erase" }));
    expect(api.calls.some((c) => c.method === "DELETE")).toBe(false);
    const dialog = await screen.findByRole("dialog", { name: "End the demo?" });
    await userEvent.click(
      [...dialog.querySelectorAll("button")].find((b) => b.textContent === "End and erase")!,
    );
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/"));
  });
});

describe("the workspace of a guest", () => {
  it("states the live demo's own upload limits", async () => {
    fakeApi({
      "GET /auth/session": { status: 200, body: GUEST },
      "GET /auth/guest": { status: 200, body: OFFER },
    });
    renderApp(
      <RequireSession>
        <UploadPanel projectId="p1" onClose={() => {}} />
      </RequireSession>,
    );
    expect(await screen.findByText(/Up to 15 seconds and 30 MB in the live demo/)).toBeVisible();
  });

  it("does not offer actions the server refuses", async () => {
    const row = project();
    fakeApi({
      "GET /auth/session": { status: 200, body: GUEST },
      [`GET /projects/${row.project_id}`]: { status: 200, body: row },
    });
    renderApp(
      <RequireSession>
        <ProjectOverview projectId={row.project_id} />
        <PolicyLibrary />
      </RequireSession>,
    );
    expect(await screen.findByRole("heading", { level: 1, name: row.name })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Edit" })).not.toBeInTheDocument();
    for (const name of ["Archive", "New policy"])
      expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
    for (const name of ["Knowledge", "Settings"])
      expect(screen.queryByRole("link", { name })).not.toBeInTheDocument();
  });
});
