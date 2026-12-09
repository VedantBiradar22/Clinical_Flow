# Clinical AI provider configuration

ClinicFlow clinical AI is disabled by default (`CLINICAL_AI_ENABLED=false`). It creates a draft only; the backend keeps the summary in `pending_review` until an assigned doctor reviews and approves it. Provider selection is explicit (`CLINICAL_AI_PROVIDER=gemini` or `groq`); an outage never silently sends the note to a second vendor.

## Local demo settings

Put secrets in the backend `.env` file, never in React, source control, or screenshots. Use only fictional notes when trying free provider tiers.

```dotenv
CLINICAL_AI_ENABLED=true
CLINICAL_AI_PROVIDER=gemini
GEMINI_API_KEY=your-local-secret
GEMINI_MODEL=gemini-3.1-flash-lite
```

To select the optional Groq adapter instead, set `CLINICAL_AI_PROVIDER=groq`, `GROQ_API_KEY`, and `GROQ_MODEL=openai/gpt-oss-20b`. The free-tier quota and model availability depend on the account and may change. Change provider explicitly, then restart the API.

## Clinical data boundary

Do not send real patient information through a free developer tier. Google's Gemini API pricing page states that free-tier content may be used to improve Google products; the paid tier says content is not used for that purpose: https://ai.google.dev/gemini-api/docs/pricing. Groq says inference data is not retained by default, but may be temporarily retained for reliability troubleshooting or abuse investigation for up to 30 days unless Zero Data Retention is enabled: https://console.groq.com/docs/your-data. These statements are not, by themselves, a healthcare compliance agreement. Before using protected patient data, review current provider terms, regional processing, and any required healthcare contracts with the clinic.

The automated tests stub both providers and use wholly fictional data. A mocked pass confirms request construction, error handling, database draft/review/approval state, and role enforcement; it does not prove that a live provider key, quota, or account is working.
