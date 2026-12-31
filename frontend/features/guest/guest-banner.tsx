"use client";

import { useRouter } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogTrigger } from "@/components/ui/dialog";
import { describeError } from "@/lib/api/client";
import { endGuest } from "@/lib/api/guest";
import { useSession } from "@/features/session/session";

/** On every page of a demo session: what it is, when it ends, how to end it. */
export function GuestBanner() {
  const state = useSession();
  const router = useRouter();
  const end = useMutation({
    mutationFn: endGuest,
    // Leaving the app unmounts its providers, and the session state with them.
    onSuccess: () => router.replace("/"),
  });
  if (state.status !== "signed-in" || !state.session.user.guest) return null;
  const until = new Date(state.session.expires_at).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
  return (
    <div className="border-warning bg-raised flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b px-5 py-2 lg:px-8">
      <p className="type-small text-ink-2">
        <strong className="font-semibold">Live demo.</strong> Results come from the AI model running
        now. Everything here is erased at {until}.
      </p>
      <Dialog>
        <DialogTrigger asChild>
          <Button variant="secondary" size="sm">
            End and erase
          </Button>
        </DialogTrigger>
        <DialogContent title="End the demo?">
          <p className="type-body text-ink-2">
            Your videos, results and corrected files are deleted. This cannot be undone.
          </p>
          <div role="alert">
            {end.isError ? (
              <p className="type-small text-danger mt-3">
                {describeError(end.error, "The demo could not be ended. Try again.")}
              </p>
            ) : null}
          </div>
          <div className="mt-6 flex flex-wrap justify-end gap-3">
            <DialogClose asChild>
              <Button variant="secondary">Keep going</Button>
            </DialogClose>
            <Button variant="danger" loading={end.isPending} onClick={() => end.mutate()}>
              End and erase
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
