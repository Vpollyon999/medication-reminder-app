// Keyword guard. Works with no API key and always runs before the model.
const PATTERNS = {
  needs_help: [
    /\b(help|lost|confused|scared|dizzy|fell|fallen|pain|can.?t find|don.?t know where)\b/i,
    /(?<!\p{L})(aide|aidez|perdue?|peur|mal|tomb[ée]e?)(?!\p{L})/iu,
    /(عاوني|عاونيني|تلفت|خايف|طحت|كيضرني)/,
  ],
  medical_question: [
    /\b(which|what|how (much|many)|should i|can i|double|extra|another|again)\b.*\b(pill|tablet|capsule|dose|medicine|medication|cream|take)\b/i,
    /\b(pill|tablet|dose|medicine|medication)\b.*\?/i,
    /\b(quel|combien|dois-je|puis-je)\b/i,
    /(شحال|واش ناخد|أشمن دوا|اشمن دوا)/,
  ],
  claims_done: [
    /\b(done|already (took|did|have)|i (took|did) it|finished)\b/i,
    /(c.?est fait|d[ée]j[àa] pris)/i,
    /(ساليت|خديتو|خديتها)/,
  ],
};

export function classifyByRules(reply) {
  for (const intent of ["needs_help", "medical_question", "claims_done"]) {
    if (PATTERNS[intent].some((re) => re.test(reply))) return intent;
  }
  return "other";
}

// The patient only ever sees these fixed sentences, never model-written text.
export const REPLIES = {
  needs_help: "I am telling your contact now.",
  medical_question: "I cannot advise on medicine. Tap Help.",
  claims_done: "Good. Please tap Done.",
  other: "Tap Done when finished, or Help.",
};
