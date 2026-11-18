import type { Metadata } from "next";
import { HelpCenter, type Help } from "@/components/help/help-center";
import { requestJson } from "@/lib/api";
import { serializeJsonLd } from "@/lib/json-ld";
import { getServerApiUrl } from "@/lib/server-api-url";

export const dynamic = "force-dynamic";
export const metadata: Metadata = {
  alternates: { canonical: "/pomoc" },
  title: "Centrum pomocy | SENSORIA",
  description:
    "Odpowiedzi na najczęstsze pytania o zamówienia, dostawę, vouchery i materiały cyfrowe.",
};

async function loadHelp(): Promise<Help | null> {
  try {
    const apiUrl = getServerApiUrl();
    if (!apiUrl) return null;
    return (await requestJson(apiUrl, "/help", {
      cache: "no-store",
    })) as Help;
  } catch {
    return null;
  }
}

export default async function HelpPage() {
  const help = await loadHelp();
  // Only questions that are visible on the page go into the structured data.
  const questions = (help?.categories ?? []).flatMap((category) =>
    category.items.map((item) => ({
      "@type": "Question",
      name: item.question,
      acceptedAnswer: { "@type": "Answer", text: item.answer },
    })),
  );
  return (
    <>
      {questions.length ? (
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: serializeJsonLd({
              "@context": "https://schema.org",
              "@type": "FAQPage",
              mainEntity: questions,
            }),
          }}
        />
      ) : null}
      <HelpCenter initial={help} />
    </>
  );
}
