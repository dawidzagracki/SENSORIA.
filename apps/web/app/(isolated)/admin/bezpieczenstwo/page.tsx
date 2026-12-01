import type { Metadata } from "next";
import { AdminSecurity } from "@/components/admin/security";

export const dynamic = "force-dynamic";
export const metadata: Metadata = {
  title: "Bezpieczeństwo | Panel SENSORIA",
  robots: { index: false, follow: false, noarchive: true },
  referrer: "no-referrer",
};

export default function Page() {
  return <AdminSecurity />;
}
