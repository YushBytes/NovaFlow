import * as z from "@/lib/zod";
import type * as Api from "./schema";
import type { Equals, Expect } from "./contract";
import { sessionSchema } from "./auth";
import { request, requestNoContent } from "./client";

// Contracts for /auth/guest (backend/guest.py): the limited live demo.

const offerSchema = z.object({
  enabled: z.boolean(),
  minutes: z.int(),
  max_upload_bytes: z.int(),
  max_video_seconds: z.int(),
  analyses: z.int(),
  corrections: z.int(),
  policies: z.array(
    z.object({
      id: z.string(),
      name: z.string(),
      summary: z.string(),
      rules: z.array(z.string()),
    }),
  ),
});
const startedSchema = z.object({ session: sessionSchema, project_id: z.string() });

export type GuestOffer = z.infer<typeof offerSchema>;

export type _Checks = [
  Expect<Equals<GuestOffer, Api.GuestOffer>>,
  Expect<Equals<z.infer<typeof startedSchema>, Api.GuestStarted>>,
];

export const getGuestOffer = (signal?: AbortSignal) =>
  request("/auth/guest", { schema: offerSchema, signal }).then((r) => r.data);

export const startGuest = (body: Api.GuestStart) =>
  request("/auth/guest", { schema: startedSchema, method: "POST", body }).then((r) => r.data);

/** Ends the demo at once; the server then erases its data. */
export const endGuest = () => requestNoContent("/auth/guest", { method: "DELETE" });
