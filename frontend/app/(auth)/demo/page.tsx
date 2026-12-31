import type { Metadata } from "next";
import { GuestStart } from "@/features/guest/guest-start";

export const metadata: Metadata = {
  title: "Live demo",
  description: "Run NovaFlow's real analysis on a short video, without an account.",
};

export default function DemoPage() {
  return <GuestStart />;
}
