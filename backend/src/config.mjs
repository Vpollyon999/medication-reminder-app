// Every secret and setting comes from environment variables. Nothing is hardcoded.
export function loadConfig(env = process.env) {
  const sms = {
    accountSid: env.TWILIO_ACCOUNT_SID || "",
    authToken: env.TWILIO_AUTH_TOKEN || "",
    from: env.TWILIO_FROM || "",
  };
  return {
    patientToken: env.PATIENT_TOKEN || "",
    caregiverToken: env.CAREGIVER_TOKEN || "",
    timeZone: env.APP_TIMEZONE || "Africa/Casablanca",
    ai: {
      apiKey: env.ANTHROPIC_API_KEY || "",
      baseUrl: env.ANTHROPIC_BASE_URL || "https://api.anthropic.com",
      model: env.AI_MODEL || "claude-haiku-5-5",
    },
    sms: { ...sms, enabled: Boolean(sms.accountSid && sms.authToken && sms.from) },
  };
}
