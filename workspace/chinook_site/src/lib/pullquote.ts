// Extracts a single pull-quote sentence from a brief's raw markdown body —
// the first sentence of its first section (after the leading H1/lede),
// mirroring the design-review artifact's `pullQuoteOf()`. Falls back to
// the entry's own description when the body has no clean first sentence.

function firstSentence(text: string): string {
  const match = text.match(/^.{20,220}?[.!?](?=\s|$)/);
  if (match) return match[0];
  return text.length > 160 ? `${text.slice(0, 160).trimEnd()}…` : text;
}

/**
 * `body` is the raw markdown source (`entry.body`). We strip the leading
 * H1/lede paragraph (everything before the first `## ` heading) and any
 * stray corruption marker some early posts carry, then take the first
 * sentence of whatever remains.
 */
export function pullQuoteOf(body: string | undefined, fallback: string): string {
  if (!body) return firstSentence(fallback);
  const cleaned = body.trim().replace(/^\+/, '');
  const chunks = cleaned.split(/^##\s+/m);
  const firstSection = chunks[1]; // chunks[0] is the H1/lede preamble
  if (!firstSection) return firstSentence(fallback);
  const lines = firstSection.split('\n', 2);
  const sectionBody = lines.length > 1 ? firstSection.slice(lines[0].length).trim() : '';
  if (!sectionBody) return firstSentence(fallback);
  return firstSentence(sectionBody);
}
