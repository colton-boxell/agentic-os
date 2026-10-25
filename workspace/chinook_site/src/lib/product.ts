// src/lib/product.ts — the one paid product this site links to (the Payhip
// research paper). Single source of truth so every placement (homepage,
// archive, article footer, /research, site footer) points at the same URL
// with a placement-specific UTM campaign, matching the convention
// chinook_daily.py/chinook_monthly.py already use for outbound queue links.
//
// PAYHIP_PRODUCT_SLUG is unset until the individual product page
// (payhip.com/b/<slug>) is confirmed from the dashboard — deep-linking one
// product converts better than dropping visitors on a storefront that makes
// them choose. Until then this falls back to the storefront, which still
// works and still measures the chinook->payhip clickthrough content_gates.json
// needs (payhip_ga4.py's PAYHIP_HOST = "payhip.com" check).
const PAYHIP_STORE_URL = 'https://payhip.com/TheChinookBrief';
const PAYHIP_PRODUCT_SLUG: string | null = null;

export const product = {
  title: 'Organizational Readiness for AI',
  price: '$27',
  pageCount: 14,
  sourceCount: 25,
  /** One-line promise, machine voice — no claimed human author. */
  tagline:
    "25 peer-reviewed sources on why 87% of AI deployments report no business impact, and the three readiness gates that explain it.",
} as const;

function baseUrl(): string {
  return PAYHIP_PRODUCT_SLUG ? `https://payhip.com/b/${PAYHIP_PRODUCT_SLUG}` : PAYHIP_STORE_URL;
}

/** Build the outbound Payhip link for one placement, UTM-tagged so GA4 (and
 * content_gates.json's clickthrough gate) can attribute it to that surface. */
export function productHref(campaign: string): string {
  const url = new URL(baseUrl());
  url.searchParams.set('utm_source', 'chinook_site');
  url.searchParams.set('utm_medium', 'referral');
  url.searchParams.set('utm_campaign', campaign);
  return url.toString();
}
