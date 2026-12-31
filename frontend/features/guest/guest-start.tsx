"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/states";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { describeError } from "@/lib/api/client";
import { getGuestOffer, startGuest, type GuestOffer } from "@/lib/api/guest";
import { REPOSITORY_URL } from "@/lib/site";
import { useSession } from "@/features/session/session";

const link = "text-ink underline underline-offset-4";

/** The door to the live demo: real analysis, a chosen policy, stated limits. */
export function GuestStart() {
  const offer = useQuery({
    queryKey: ["guest-offer"],
    queryFn: ({ signal }) => getGuestOffer(signal),
  });
  const session = useSession();
  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-col gap-3">
        <p className="type-caption text-muted">§ Live demo</p>
        <h1 className="type-h1">Check your own clip.</h1>
        <p className="type-body text-ink-2">
          The AI model runs on your video while you wait. Nothing here is recorded in advance. To
          see saved results instead,{" "}
          <Link href="/#try" className={link}>
            open the guided sample
          </Link>
          .
        </p>
      </header>
      {session.status === "signed-in" ? (
        <div className="flex flex-col items-start gap-4">
          <p className="type-body text-ink-2">
            You are already signed in as {session.session.user.display_name}.
          </p>
          <Button asChild size="lg">
            <Link href="/projects">Open your projects</Link>
          </Button>
        </div>
      ) : offer.data ? (
        offer.data.enabled ? (
          <StartForm offer={offer.data} />
        ) : (
          <NotRunning />
        )
      ) : offer.isError ? (
        <ErrorState
          title="The live demo could not be reached"
          description={describeError(offer.error, "Try again in a moment.")}
          onRetry={() => void offer.refetch()}
          retrying={offer.isFetching}
        />
      ) : (
        <LoadingRegion label="Checking whether the live demo is running">
          <Skeleton className="h-48 w-full" />
        </LoadingRegion>
      )}
    </div>
  );
}

function NotRunning() {
  return (
    <div className="border-warning flex flex-col gap-3 border-l-2 pl-3">
      <p className="type-label">The live demo is not running here.</p>
      <p className="type-body text-ink-2">
        It needs a machine running the AI model. You can{" "}
        <Link href="/#try" className={link}>
          open the guided sample
        </Link>
        , which shows saved results from a real run, or{" "}
        <a href={REPOSITORY_URL} className={link}>
          run NovaFlow yourself
        </a>
        .
      </p>
    </div>
  );
}

function StartForm({ offer }: { offer: GuestOffer }) {
  const router = useRouter();
  const [policy, setPolicy] = useState(offer.policies[0]?.id ?? "");
  const start = useMutation({
    mutationFn: startGuest,
    // The workspace reads the new session itself.
    onSuccess: ({ project_id }) => router.push(`/projects/${project_id}`),
  });
  return (
    <form
      className="flex flex-col gap-6"
      onSubmit={(event) => {
        event.preventDefault();
        if (!start.isPending) start.mutate({ policy });
      }}
    >
      <fieldset className="flex flex-col gap-3">
        <legend className="type-label mb-3">Rules to check against</legend>
        {offer.policies.map((item) => (
          <label
            key={item.id}
            className="border-control has-checked:border-ink has-checked:bg-raised hover:bg-sunken flex cursor-pointer items-start gap-3 border p-4"
          >
            <input
              type="radio"
              name="policy"
              value={item.id}
              checked={policy === item.id}
              onChange={() => setPolicy(item.id)}
              className="accent-ink mt-1 size-4 shrink-0"
            />
            <span className="flex min-w-0 flex-col gap-1">
              <span className="type-label">{item.name}</span>
              <span className="type-small text-ink-2">{item.summary}</span>
              <span className="type-small text-muted">{item.rules.join(" · ")}</span>
            </span>
          </label>
        ))}
      </fieldset>
      <div className="type-small text-ink-2 flex flex-col gap-2">
        <p>
          Up to {offer.max_video_seconds} seconds and {Math.floor(offer.max_upload_bytes / 1048576)}{" "}
          MB per video, {offer.analyses} analyses and {offer.corrections} corrections. One analysis
          can take several minutes.
        </p>
        <p>
          Your files are private to this browser and are erased after {offer.minutes} minutes, or
          sooner if you end the demo. Do not upload anything confidential.
        </p>
        <p>
          No clip to hand?{" "}
          <a href="/sample/original.mp4" download="sample-advert.mp4" className={link}>
            Download the sample advert
          </a>{" "}
          and upload it.
        </p>
      </div>
      <div role="alert">
        {start.isError ? (
          <p className="type-small text-danger border-danger border-l-2 py-1 pl-3">
            {describeError(start.error, "The demo could not be started. Try again.")}
          </p>
        ) : null}
      </div>
      <Button type="submit" size="lg" loading={start.isPending} className="w-full">
        {start.isPending ? "Preparing…" : "Start the live demo"}
      </Button>
    </form>
  );
}
