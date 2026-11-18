import type { Metadata } from "next";
import { AdminIntegrations } from "@/components/admin/integrations";

export const dynamic = "force-dynamic";
export const metadata: Metadata = {
  title: "Integracje | Panel SENSORIA",
  robots: { index: false, follow: false, noarchive: true },
  referrer: "no-referrer",
};

export default function Page() {
  return <AdminIntegrations />;
}
