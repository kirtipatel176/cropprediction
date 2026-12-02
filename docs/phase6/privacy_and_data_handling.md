# Privacy and Data Handling Policy

## 1. Data Minimization
- Only operational fields needed for agricultural decision support are stored: `user_id` (pseudonymous), preferred `crop`, `market`, `lang`, optional approximate `district`/coordinates (never exposed in `/api/v1/advice/history`), and explicit consent timestamps (`consent_records` table).
- No Aadhaar, PAN, bank account, or sensitive financial identity data is collected.

## 2. Consent Enforcement (Verified in Codebase)
- `POST /consent` rejects `consented=false` with HTTP `400`.
- `GET /api/v1/advice/history` returns HTTP `403` when `store.get_consent(user_id)` is `False`.
- `POST /api/v1/advice/recommendation` only persists `recommendation` and `risk_analysis` records when explicit consent exists (`payload.consent_given` or stored consent).
- `src/farmprice/serve/bot.py` gates advice queries behind explicit `AGREE` consent.

## 3. Anonymization & Access Control
- `advice_history_endpoint` strips `farmer_lat`, `farmer_lon`, and `user_id` from serialized responses.
- Research exports for pilot evaluation must replace `user_id` with a salted one-way research ID before analysis.
- Production API supports Bearer JWT (`FARMPRICE_REQUIRE_AUTH=true`) and API key (`FARMPRICE_API_KEY`) guards.

## 4. Retention & Deletion
- Active pilot records retained only for the pilot duration + evaluation window (max 6 months post-pilot unless renewed).
- Participants can trigger notification opt-out immediately and request full record deletion (`farmer_profiles`, `consent_records`, `recommendations`, `alert_subscriptions`, `notification_history`).
