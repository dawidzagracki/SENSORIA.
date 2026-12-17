import Image from "next/image";
import Link from "next/link";
import { Alert, Badge, Price } from "@/components/ui";
import { formatMoney } from "@/lib/format-money";
import {
  productMetric,
  productTypeLabel,
  type HomepageFeaturedProducts,
} from "@/lib/homepage-products";
import type { CatalogListItem } from "@/types/catalog-list";
import type { HomepageContent } from "@/types/homepage";
import { RecommendedProducts } from "./recommended-products";

type HomepageProps = {
  content: HomepageContent;
  featured: HomepageFeaturedProducts;
  recommendations: CatalogListItem[];
  catalogUnavailable: boolean;
  recommendationsUnavailable: boolean;
};

function BenefitIcon({
  name,
}: {
  name: HomepageContent["benefits"][number]["icon"];
}) {
  const paths: Record<typeof name, string> = {
    payment: "M3 7h18v11H3z M3 10h18 M7 15h3",
    email: "M3 5h18v14H3z M3 6l9 7 9-7",
    parcel: "M4 8l8-4 8 4v9l-8 4-8-4z M4 8l8 4 8-4 M12 12v9",
    voucher: "M5 5h14v14H5z M8 9h.01 M16 9h.01 M8 15h8",
  };
  return (
    <svg aria-hidden="true" className="h-6 w-6" fill="none" viewBox="0 0 24 24">
      <path
        d={paths[name]}
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.7"
      />
    </svg>
  );
}

function ProductArtwork({ product }: { product: CatalogListItem }) {
  if (product.image) {
    return (
      <Image
        alt=""
        className="object-cover"
        fill
        sizes="(min-width: 1024px) 28vw, (min-width: 640px) 45vw, 90vw"
        src={product.image.url}
        unoptimized
      />
    );
  }

  if (product.kind === "VOUCHER") {
    return (
      <div className="absolute inset-4 flex flex-col justify-between rounded-card border border-border bg-surface p-4 text-ink shadow-subtle sm:inset-6 sm:p-6">
        <span className="uppercase-label text-accent-action">
          VOUCHER NA WIZYTĘ
        </span>
        <span className="max-w-content font-interface text-subtitle font-bold">
          {product.name}
        </span>
        <span className="flex items-end justify-between gap-4">
          <span className="font-interface text-caption font-bold tracking-caps text-accent-action">
            PODGLĄD
          </span>
          <svg
            aria-hidden="true"
            className="h-12 w-12 shrink-0 text-accent-action"
            fill="currentColor"
            viewBox="0 0 36 36"
          >
            <path d="M1 1h10v10H1zM4 4v4h4V4zM14 1h10v10H14zM17 4v4h4V4zM25 1h10v10H25zM28 4v4h4V4zM1 14h10v10H1zM4 17v4h4v-4zM14 14h4v4h-4zM21 14h3v3h-3zM27 14h8v4h-8zM15 21h5v4h-5zM23 20h4v4h-4zM30 20h5v5h-5zM1 27h10v8H1zM4 29v4h4v-4zM14 28h4v7h-4zM21 27h5v4h-5zM29 28h6v7h-6z" />
          </svg>
        </span>
      </div>
    );
  }

  if (product.kind === "AUDIOBOOK") {
    return (
      <div
        aria-hidden="true"
        className="absolute inset-0 flex items-center justify-center bg-surface-muted p-6"
      >
        <div className="flex h-2/3 w-2/3 items-center justify-center gap-2 rounded-card border border-border bg-surface p-6 text-accent-action shadow-subtle">
          {[
            "h-4",
            "h-8",
            "h-12",
            "h-16",
            "h-10",
            "h-14",
            "h-6",
            "h-12",
            "h-8",
          ].map((height, index) => (
            <span
              aria-hidden="true"
              className={`w-2 rounded-pill bg-current ${height}`}
              key={`${height}-${index}`}
            />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div
      aria-hidden="true"
      className="absolute inset-0 flex items-center justify-center bg-surface-muted p-6"
    >
      <div className="relative flex h-2/3 w-2/3 items-center justify-center rounded-card border border-border bg-surface p-6 shadow-subtle">
        <div className="w-full space-y-3 text-accent">
          <span className="block h-2 rounded-pill bg-current" />
          <span className="block h-2 w-3/4 rounded-pill bg-current" />
          <span className="block h-2 w-5/6 rounded-pill bg-current" />
          <span className="block h-2 w-2/3 rounded-pill bg-current" />
        </div>
      </div>
    </div>
  );
}

function HeroProductCard({
  product,
  slot,
  priority = false,
}: {
  product: CatalogListItem;
  slot: "voucher" | "audiobook" | "course";
  priority?: boolean;
}) {
  const tall = slot === "voucher";
  const type = productTypeLabel(product);

  return (
    <Link
      aria-label={`${type}: ${product.name}, ${formatMoney(product.price)}`}
      className={`group flex w-[72%] shrink-0 snap-center flex-col overflow-hidden rounded-card border border-border bg-surface transition-colors hover:border-accent-action focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-action focus-visible:ring-offset-2 focus-visible:ring-offset-surface sm:w-[44%] md:w-[31%] lg:w-auto ${tall ? "lg:row-span-2" : ""}`}
      href={`/sklep/${encodeURIComponent(product.slug)}`}
    >
      <div
        className={`relative aspect-product-image overflow-hidden bg-surface-muted lg:aspect-auto lg:min-h-0 lg:flex-1`}
      >
        {product.image ? (
          <Image
            alt=""
            className="object-cover"
            fill
            priority={priority}
            sizes="(min-width: 1024px) 34vw, (min-width: 640px) 44vw, 90vw"
            src={product.image.url}
            unoptimized
          />
        ) : (
          <ProductArtwork product={product} />
        )}
        <div className="absolute left-3 top-3">
          <Badge label={type} />
        </div>
      </div>
      <div className="min-w-0 space-y-1 p-4">
        <h2 className="line-clamp-2 font-display text-body-small font-extrabold text-ink">
          {product.name}
        </h2>
        {/* No reduced-price claim without the Omnibus 30-day price, which this feed lacks. */}
        <Price
          amountInGrosze={product.price}
          lowestPriceInGrosze={null}
          previousAmountInGrosze={product.compare_at_price ?? undefined}
        />
        <p className="break-words text-caption text-ink-muted">
          {productMetric(product)}
        </p>
      </div>
    </Link>
  );
}

const featuredCategories = [
  {
    slot: "voucher",
    label: "Vouchery na wizyty",
    title: "Konsultacje, diagnoza i terapia w gabinecie",
    href: "/sklep?kind=VOUCHER",
    icon: "M4 7h16v4a2 2 0 0 0 0 4v4H4v-4a2 2 0 0 0 0-4z M14 7v12",
  },
  {
    slot: "audiobook",
    label: "Audiobooki",
    title: "Słuchaj w przeglądarce, od razu po zakupie",
    href: "/sklep?kind=AUDIOBOOK",
    icon: "M4 14v-2a8 8 0 0 1 16 0v2 M4 14h3v6H4z M17 14h3v6h-3z",
  },
  {
    slot: "course",
    label: "Kursy i e-booki PDF",
    title: "Ćwiczenia do pracy z dzieckiem w domu",
    href: "/sklep?kind=DIGITAL",
    icon: "M7 3h7l5 5v13H7z M14 3v5h5 M10 13h6 M10 17h6",
  },
] as const;

/** Plain section link shown when there are no products to feature. */
function HeroCategoryLink({
  category,
}: {
  category: (typeof featuredCategories)[number];
}) {
  return (
    <li>
      <Link
        className="group flex min-h-touch items-center gap-4 rounded-card border border-border bg-surface p-4 transition-colors hover:border-accent-action focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-action focus-visible:ring-offset-2 focus-visible:ring-offset-surface sm:p-5"
        href={category.href}
      >
        <span
          aria-hidden="true"
          className="flex h-12 w-12 shrink-0 items-center justify-center rounded-control bg-surface-muted text-accent-action"
        >
          <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24">
            <path
              d={category.icon}
              stroke="currentColor"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="1.7"
            />
          </svg>
        </span>
        <span className="min-w-0 flex-1">
          <span className="block font-display text-body font-extrabold text-ink">
            {category.label}
          </span>
          <span className="mt-1 block text-body-small text-ink-muted">
            {category.title}
          </span>
        </span>
        <span
          aria-hidden="true"
          className="shrink-0 text-subtitle text-accent-action transition-transform group-hover:translate-x-1"
        >
          →
        </span>
      </Link>
    </li>
  );
}

export function Homepage({
  content,
  featured,
  recommendations,
  catalogUnavailable,
  recommendationsUnavailable,
}: HomepageProps) {
  const voucherHref = featured.voucher
    ? `/sklep/${encodeURIComponent(featured.voucher.slug)}`
    : "/sklep?kind=VOUCHER";
  // The tilted collage needs three real products; otherwise list the shop sections.
  const showCollage = Boolean(
    featured.voucher && featured.audiobook && featured.course,
  );

  return (
    <main className="page-shell min-h-screen" id="main-content" tabIndex={-1}>
      <section
        aria-labelledby="home-title"
        className="grid gap-12 py-10 md:gap-16 lg:grid-cols-[5fr_6fr] lg:items-center lg:py-16"
      >
        <div className="min-w-0">
          <p className="uppercase-label mb-6 flex items-center gap-3 text-accent-action">
            <span aria-hidden="true" className="h-px w-6 bg-current" />
            {content.eyebrow}
          </p>
          <h1
            className="max-w-content text-balance font-display text-title font-extrabold leading-tight tracking-tight text-ink md:text-display"
            id="home-title"
          >
            {content.headline.before_emphasis}{" "}
            <em className="font-decorative font-normal text-accent-action">
              {content.headline.emphasis}
            </em>{" "}
            {content.headline.after_emphasis}
          </h1>
          <p className="mt-6 max-w-content text-body text-ink-muted">
            {content.paragraph}
          </p>
          <div className="mt-6 grid grid-cols-2 gap-3 md:flex md:flex-wrap lg:mt-12">
            <Link
              className="inline-flex min-h-control-lg items-center justify-center rounded-pill border border-accent-action bg-accent-action px-3 py-3 text-center font-interface text-body-small leading-tight md:px-8 md:py-4 md:text-body font-semibold text-surface transition-colors hover:border-accent hover:bg-accent hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-action focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
              href={content.catalog_button_target}
            >
              {content.catalog_button_label}
            </Link>
            <Link
              className="inline-flex min-h-control-lg items-center justify-center rounded-pill border border-accent-action bg-surface px-3 py-3 text-center font-interface text-body-small leading-tight md:px-8 md:py-4 md:text-body font-semibold text-accent-action transition-colors hover:bg-surface-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-action focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
              href={voucherHref}
            >
              {content.voucher_button_label}
            </Link>
          </div>
          <ul
            aria-label="Obietnice sklepu"
            className="mt-8 grid max-w-content grid-cols-1 gap-x-8 gap-y-3 border-t border-border pt-6 sm:grid-cols-2 lg:mt-10"
          >
            {content.benefits.map((benefit) => (
              <li
                className="flex items-center gap-3 text-body-small text-ink"
                key={benefit.icon}
              >
                <span className="shrink-0 text-accent-action">
                  <BenefitIcon name={benefit.icon} />
                </span>
                <span>{benefit.text}</span>
              </li>
            ))}
          </ul>
        </div>

        <div
          aria-label="Polecane rodzaje materiałów"
          className={`relative min-w-0 ${showCollage ? "lg:h-[34rem]" : ""}`}
          role="group"
        >
          {catalogUnavailable ? (
            <Alert title="Nie można pobrać produktów" variant="error">
              Spróbuj ponownie później. Linki i ceny nie są zastępowane
              przykładowymi danymi.
            </Alert>
          ) : showCollage ? (
            <>
              <div className="-mx-4 flex snap-x snap-mandatory gap-4 overflow-x-auto px-4 pb-4 lg:mx-0 lg:grid lg:h-full lg:grid-cols-2 lg:grid-rows-2 lg:overflow-visible lg:px-0 lg:pb-0">
                {featuredCategories.map((category) => {
                  const product = featured[category.slot];
                  return product ? (
                    <HeroProductCard
                      key={category.slot}
                      product={product}
                      priority={
                        category.slot === "voucher" && Boolean(product.image)
                      }
                      slot={category.slot}
                    />
                  ) : null;
                })}
              </div>
            </>
          ) : (
            <div className="md:rounded-card md:bg-surface-muted md:p-6 lg:p-8">
              <p className="uppercase-label mb-4 text-ink-muted">
                Co znajdziesz w sklepie
              </p>
              <ul className="space-y-3">
                {featuredCategories.map((category) => (
                  <HeroCategoryLink category={category} key={category.slot} />
                ))}
              </ul>
            </div>
          )}
        </div>
      </section>

      <section
        aria-labelledby="recommended-title"
        className="border-t border-border py-12 md:py-16"
      >
        <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="uppercase-label text-accent-action">
              WYBRANE DLA CIEBIE
            </p>
            <h2
              className="mt-2 font-display text-title font-extrabold tracking-tight text-ink"
              id="recommended-title"
            >
              Polecane materiały
            </h2>
          </div>
          <Link
            className="inline-flex min-h-touch items-center rounded-pill px-4 font-interface text-button font-semibold text-accent-action underline decoration-accent-action underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-action"
            href="/sklep"
          >
            Zobacz cały katalog
          </Link>
        </div>
        {recommendationsUnavailable ? (
          <Alert title="Katalog jest chwilowo niedostępny" variant="error">
            Nie można teraz pobrać polecanych produktów.
          </Alert>
        ) : recommendations.length ? (
          <RecommendedProducts products={recommendations} />
        ) : (
          <p className="rounded-card border border-border bg-surface-muted p-6 text-body-small text-ink-muted">
            Brak opublikowanych produktów do polecenia.
          </p>
        )}
      </section>
    </main>
  );
}
