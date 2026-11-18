import { formatMoney } from "../../lib/format-money";

export type PriceProps = {
  amountInGrosze: number;
  previousAmountInGrosze?: number;
  /**
   * Omnibus: lowest price from the 30 days before the reduction. `undefined` means the caller
   * does not track it; `null` means it could not be established, so the reduction is not shown.
   */
  lowestPriceInGrosze?: number | null;
  /** Accepted for compatibility; VAT is shown only on invoices, never next to prices. */
  vatRate?: unknown;
};

export function Price({
  amountInGrosze,
  previousAmountInGrosze,
  lowestPriceInGrosze,
}: PriceProps) {
  const formattedAmount = formatMoney(amountInGrosze);
  const formattedPrevious =
    previousAmountInGrosze === undefined || lowestPriceInGrosze === null
      ? undefined
      : formatMoney(previousAmountInGrosze);
  const formattedLowest =
    formattedPrevious && typeof lowestPriceInGrosze === "number"
      ? formatMoney(lowestPriceInGrosze)
      : undefined;

  return (
    <span className="inline-flex flex-wrap items-baseline gap-2">
      <strong className="font-interface text-subtitle font-bold text-ink">
        {formattedAmount}
      </strong>
      {formattedPrevious ? (
        <span className="text-caption text-ink-muted">
          <span className="sr-only">Poprzednia cena: </span>
          <s>{formattedPrevious}</s>
        </span>
      ) : null}
      {formattedLowest ? (
        <span className="basis-full text-caption text-ink-muted">
          Najniższa cena z 30 dni przed obniżką: {formattedLowest}
        </span>
      ) : null}
    </span>
  );
}
