import type { Metadata, Viewport } from "next";
import { getPublicSiteUrl } from "@/lib/catalog-urls";
import type { ReactNode } from "react";
import "@fontsource-variable/plus-jakarta-sans";
import "@fontsource-variable/lora";
import "@fontsource-variable/lora/wght-italic.css";
import "./globals.css";

export async function generateMetadata(): Promise<Metadata> {
  // Static pages (e.g. 404) are prerendered at image build time, before SITE_URL exists.
  let base: URL | undefined;
  try {
    base = getPublicSiteUrl();
  } catch {
    base = undefined;
  }
  const description =
    "Vouchery na wizyty, książki, audiobooki i kursy PDF z terapii integracji sensorycznej — materiały cyfrowe od razu po zakupie, książki wysyłamy InPostem.";
  return {
    metadataBase: base,
    // Pages carry their own "… | SENSORIA" titles, so there is deliberately no title template.
    title: "SENSORIA — materiały i wizyty z integracji sensorycznej",
    description,
    applicationName: "SENSORIA",
    openGraph: {
      type: "website",
      siteName: "SENSORIA",
      locale: "pl_PL",
      title: "SENSORIA — materiały i wizyty z integracji sensorycznej",
      description,
      images: [
        {
          url: "/og-default.png",
          width: 1200,
          height: 630,
          alt: "SENSORIA — materiały dla rodziców i terapeutów",
        },
      ],
    },
    twitter: { card: "summary_large_image" },
  };
}

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({
  children,
}: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="pl">
      <body>
        <a className="skip-link" href="#main-content">
          Przejdź do treści
        </a>
        {children}
      </body>
    </html>
  );
}
