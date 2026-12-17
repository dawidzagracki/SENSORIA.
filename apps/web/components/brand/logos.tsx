/**
 * Payment and delivery marks shown next to their names.
 *
 * Vector marks (Visa, Mastercard, Apple Pay, Google Pay, Stripe) are the CC0 paths from
 * simple-icons 13.21 (https://simpleicons.org), drawn inline so nothing loads from a third
 * party. Every mark sits in the same card-shaped tile so the row reads as one set; brand
 * colours are the providers' own and are intentionally not design tokens.
 */
import type { ReactNode } from "react";

type LogoProps = { className?: string };

function MarkTile({
  label,
  className = "",
  children,
}: {
  label: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span
      aria-label={label}
      className={`inline-flex h-8 w-12 shrink-0 items-center justify-center rounded-md border border-border bg-surface px-1.5 ${className}`}
      role="img"
    >
      {children}
    </span>
  );
}

export function BlikLogo({ className }: LogoProps) {
  return (
    <MarkTile className={className} label="BLIK">
      <svg aria-hidden="true" className="h-5 w-auto" viewBox="0 0 40 20">
        <rect fill="#000" height="20" rx="4" width="40" />
        <text
          fill="#fff"
          fontFamily="Arial, Helvetica, sans-serif"
          fontSize="12.5"
          fontWeight="700"
          letterSpacing="-0.3"
          x="5"
          y="14.5"
        >
          blik
        </text>
        <circle cx="33.2" cy="7" fill="#e2187b" r="2.3" />
      </svg>
    </MarkTile>
  );
}

export function VisaLogo({ className }: LogoProps) {
  return (
    <MarkTile className={className} label="Visa">
      <svg aria-hidden="true" className="h-3 w-auto" viewBox="0 8.2 24 7.6">
        <path
          d="M9.112 8.262L5.97 15.758H3.92L2.374 9.775c-.094-.368-.175-.503-.461-.658C1.447 8.864.677 8.627 0 8.479l.046-.217h3.3a.904.904 0 01.894.764l.817 4.338 2.018-5.102zm8.033 5.049c.008-1.979-2.736-2.088-2.717-2.972.006-.269.262-.555.822-.628a3.66 3.66 0 011.913.336l.34-1.59a5.207 5.207 0 00-1.814-.333c-1.917 0-3.266 1.02-3.278 2.479-.012 1.079.963 1.68 1.698 2.04.756.367 1.01.603 1.006.931-.005.504-.602.725-1.16.734-.975.015-1.54-.263-1.992-.473l-.351 1.642c.453.208 1.289.39 2.156.398 2.037 0 3.37-1.006 3.377-2.564m5.061 2.447H24l-1.565-7.496h-1.656a.883.883 0 00-.826.55l-2.909 6.946h2.036l.405-1.12h2.488zm-2.163-2.656l1.02-2.815.588 2.815zm-8.16-4.84l-1.603 7.496H8.34l1.605-7.496z"
          fill="#1a1f71"
        />
      </svg>
    </MarkTile>
  );
}

export function MastercardLogo({ className }: LogoProps) {
  return (
    <MarkTile className={className} label="Mastercard">
      <svg aria-hidden="true" className="h-5 w-auto" viewBox="0 0 32 20">
        <circle cx="10" cy="10" fill="#eb001b" r="10" />
        <circle cx="22" cy="10" fill="#f79e1b" r="10" />
        <path d="M16 2a10 10 0 0 1 0 16 10 10 0 0 1 0-16z" fill="#ff5f00" />
      </svg>
    </MarkTile>
  );
}

export function GooglePayLogo({ className }: LogoProps) {
  return (
    <MarkTile className={className} label="Google Pay">
      <svg aria-hidden="true" className="h-4 w-auto" viewBox="0 7 24 10.5">
        <path
          d="M3.963 7.235A3.963 3.963 0 00.422 9.419a3.963 3.963 0 000 3.559 3.963 3.963 0 003.541 2.184c1.07 0 1.97-.352 2.627-.957.748-.69 1.18-1.71 1.18-2.916a4.722 4.722 0 00-.07-.806H3.964v1.526h2.14a1.835 1.835 0 01-.79 1.205c-.356.241-.814.379-1.35.379-1.034 0-1.911-.697-2.225-1.636a2.375 2.375 0 010-1.517c.314-.94 1.191-1.636 2.225-1.636a2.152 2.152 0 011.52.594l1.132-1.13a3.808 3.808 0 00-2.652-1.033z"
          fill="#4285f4"
        />
        <path
          d="M10.464 7.785v6.9h.886V11.89h1.465c.603 0 1.11-.196 1.522-.588a1.911 1.911 0 00.635-1.464 1.92 1.92 0 00-.635-1.456 2.125 2.125 0 00-1.522-.598zm2.427.85a1.156 1.156 0 01.823.365 1.176 1.176 0 010 1.686 1.171 1.171 0 01-.877.357H11.35V8.635h1.487a1.156 1.156 0 01.054 0zm4.124 1.175c-.842 0-1.477.308-1.907.925l.781.491c.288-.417.68-.626 1.175-.626a1.255 1.255 0 01.856.323 1.009 1.009 0 01.366.785v.202c-.34-.193-.774-.289-1.3-.289-.617 0-1.11.145-1.479.434-.37.288-.554.677-.554 1.165a1.476 1.476 0 00.525 1.156c.35.308.785.463 1.305.463.61 0 1.098-.27 1.465-.81h.038v.655h.848v-2.909c0-.61-.19-1.09-.568-1.44-.38-.35-.896-.525-1.551-.525zm2.263.154l1.946 4.422-1.098 2.38h.915L24 9.963h-.965l-1.368 3.391h-.02l-1.406-3.39zm-2.146 2.368c.494 0 .88.11 1.156.33 0 .372-.147.696-.44.973a1.413 1.413 0 01-.997.414 1.081 1.081 0 01-.69-.232.708.708 0 01-.293-.578c0-.257.12-.47.363-.647.24-.173.54-.26.9-.26Z"
          fill="#5f6368"
        />
      </svg>
    </MarkTile>
  );
}

export function ApplePayLogo({ className }: LogoProps) {
  return (
    <MarkTile className={className} label="Apple Pay">
      <svg aria-hidden="true" className="h-4 w-auto" viewBox="2.6 7.9 19 7.6">
        <path
          d="M6.86 8.53c-.3.016-.668.199-.88.456-.191.22-.36.58-.316.918.338.03.675-.169.888-.418.205-.258.345-.603.308-.955zm2.207.42v5.493h.852v-1.877h1.18c1.078 0 1.835-.739 1.835-1.812 0-1.07-.742-1.805-1.808-1.805zm.852.719h.982c.739 0 1.161.396 1.161 1.089 0 .692-.422 1.092-1.164 1.092h-.979zm-3.154.3c-.45.01-.83.28-1.05.28-.235 0-.593-.264-.981-.257a1.446 1.446 0 0 0-1.23.747c-.527.908-.139 2.255.374 2.995.249.366.549.769.944.754.373-.014.52-.242.973-.242.454 0 .586.242.98.235.41-.007.667-.366.915-.733.286-.417.403-.82.41-.841-.007-.008-.79-.308-.797-1.209-.008-.754.615-1.113.644-1.135-.352-.52-.9-.578-1.09-.593a1.123 1.123 0 0 0-.092-.002zm8.204.397c-.99 0-1.606.533-1.652 1.256h.777c.072-.358.369-.586.845-.586.502 0 .803.266.803.711v.309l-1.097.064c-.951.054-1.488.484-1.488 1.184 0 .72.548 1.207 1.332 1.207.526 0 1.032-.281 1.264-.727h.019v.659h.788v-2.76c0-.803-.62-1.317-1.591-1.317zm1.94.072l1.446 4.009c0 .003-.073.24-.073.247-.125.41-.33.571-.711.571-.069 0-.206 0-.267-.015v.666c.06.011.267.019.335.019.83 0 1.226-.312 1.568-1.283l1.5-4.214h-.868l-1.012 3.259h-.015l-1.013-3.26zm-1.167 2.189v.316c0 .521-.45.917-1.024.917-.442 0-.731-.228-.731-.579 0-.342.278-.56.769-.593z"
          fill="#000"
        />
      </svg>
    </MarkTile>
  );
}

export function InPostLogo({ className }: LogoProps) {
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      alt="InPost"
      className={`h-8 w-auto shrink-0 ${className ?? ""}`}
      height={241}
      src="/brand/inpost.png"
      width={400}
    />
  );
}

/** "Obsługuje Stripe" line: the processor is named, not dressed up as a payment method. */
export function StripeLogo({ className }: LogoProps) {
  return (
    <span
      className={`inline-flex shrink-0 items-center gap-1.5 text-caption text-ink-muted ${className ?? ""}`}
    >
      <span>obsługuje</span>
      <svg aria-hidden="true" className="h-3.5 w-3.5" viewBox="0 0 24 24">
        <path
          d="M13.976 9.15c-2.172-.806-3.356-1.426-3.356-2.409 0-.831.683-1.305 1.901-1.305 2.227 0 4.515.858 6.09 1.631l.89-5.494C18.252.975 15.697 0 12.165 0 9.667 0 7.589.654 6.104 1.872 4.56 3.147 3.757 4.992 3.757 7.218c0 4.039 2.467 5.76 6.476 7.219 2.585.92 3.445 1.574 3.445 2.583 0 .98-.84 1.545-2.354 1.545-1.875 0-4.965-.921-6.99-2.109l-.9 5.555C5.175 22.99 8.385 24 11.714 24c2.641 0 4.843-.624 6.328-1.813 1.664-1.305 2.525-3.236 2.525-5.732 0-4.128-2.524-5.851-6.594-7.305h.003z"
          fill="#635bff"
        />
      </svg>
      <span className="font-semibold text-ink">Stripe</span>
    </span>
  );
}

/** Multi-colour Google "G" used on the sign-in button. */
export function GoogleMark({ className = "h-5 w-5" }: LogoProps) {
  return (
    <svg aria-hidden="true" className={className} viewBox="0 0 48 48">
      <path
        d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"
        fill="#EA4335"
      />
      <path
        d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"
        fill="#4285F4"
      />
      <path
        d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"
        fill="#FBBC05"
      />
      <path
        d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"
        fill="#34A853"
      />
    </svg>
  );
}

export function PaymentLogos({ className = "" }: LogoProps) {
  return (
    <span className={`flex flex-wrap items-center gap-1.5 ${className}`}>
      <BlikLogo />
      <VisaLogo />
      <MastercardLogo />
      <ApplePayLogo />
      <GooglePayLogo />
    </span>
  );
}
