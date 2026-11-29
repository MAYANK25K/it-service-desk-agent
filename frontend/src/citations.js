const CITATION = /\[Source:\s*([^,\]]+?)\s*,\s*Section\s*([^\]\s]+)\s*\]/gi;

export function splitCitations(text) {
  const parts = [];
  let last = 0;
  for (const match of text.matchAll(CITATION)) {
    if (match.index > last) parts.push({ type: "text", value: text.slice(last, match.index) });
    parts.push({
      type: "citation",
      source: match[1].trim(),
      section: match[2].trim().replace(/\.$/, ""),
      raw: match[0],
    });
    last = match.index + match[0].length;
  }
  if (last < text.length) parts.push({ type: "text", value: text.slice(last) });
  return parts;
}