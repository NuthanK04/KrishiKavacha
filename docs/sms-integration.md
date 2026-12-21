# SMS integration

## Modes

| `SMS_ENABLED` | `SMS_PROVIDER` | Behaviour |
|---|---|---|
| `false` (default) | any | Mock provider: messages are logged (`sms_logs`, provider `mock`) and never leave the server. |
| `true` | `msg91` | Real sending through MSG91. Startup fails unless `SMS_API_KEY` and `SMS_SENDER_ID` are set; production also requires `SMS_WEBHOOK_SECRET`. |

The whole flow (registration OTP, daily alerts, two-way commands, delivery
reports, retries, STOP) is testable in mock mode. **No real SMS is sent until you
deliberately enable it.**

## What has and hasn't been tested

- Mock provider: fully tested (automated tests).
- MSG91 client: written against the documented Flow API
  (`POST https://control.msg91.com/api/v5/flow`, header `authkey`, body
  `template_id` + `recipients[]` with template variables). **Not yet tested against a
  live account.** Send one message to your own number before enabling it for farmers.

## Before going live (India)

1. **DLT registration** (TRAI): register your organisation as a Principal Entity on
   an operator DLT portal (Jio, Airtel, Vi, BSNL), register a 6-character sender
   header (e.g. `KKAVCH`), and register each message template. Service/transactional
   category with explicit consent is appropriate for price alerts.
2. **Register these templates** (one per language) and put their IDs in
   `SMS_TEMPLATE_ID_EN/KN/HI`. The app fills the variables:

   | Template | Variables sent | Example (English) |
   |---|---|---|
   | Price alert | `##prices##`, `##date##` | `KrishiKavach - Market Update ##prices## Source: AGMARKNET. Reply STOP to unsubscribe` |
   | OTP | `##otp##` | `##otp## is your KrishiKavach verification code. Valid for 5 minutes. Do not share it.` |
   | Command reply | `##message##` | `KrishiKavach: ##message##` |

   DLT rules limit variable length per template. If your operator rejects a long
   `##prices##` variable, register one template per crop line instead and adjust
   `_alert_variables()` in `app/services/notification_service.py`.
3. **Inbound SMS**: get a long code or keyword from the provider and point its
   inbound webhook to `https://<api>/api/v1/webhooks/sms/incoming?token=<SMS_WEBHOOK_SECRET>`.
   Point delivery reports to `/api/v1/webhooks/sms/delivery?token=...`.
4. Set `SMS_PROVIDER=msg91`, `SMS_API_KEY`, `SMS_SENDER_ID`, template IDs,
   `SMS_WEBHOOK_SECRET`, then `SMS_ENABLED=true`.

## Costs and segments

Kannada, Hindi and the ₹ sign use UCS-2 encoding: 70 characters per SMS, 67 per
part when split. English with "Rs." uses GSM-7: 160 / 153. Every log row stores
encoding, segment count and an estimated cost (`SMS_COST_PER_SEGMENT_INR`); the
admin dashboard totals the last 24 hours. A two-crop Kannada alert is typically 3–4
segments.

## Consent and unsubscribe

- Alerts go only to farmers who are verified, ticked consent (`consent_at` set) and
  have not unsubscribed.
- `STOP` by SMS, the dashboard switch, or `/notifications/unsubscribe` set
  `unsubscribed_at` immediately; retries also check consent before resending.
- `START` re-subscribes a verified farmer.

## Two-way commands

| Command | Reply |
|---|---|
| `PRICE TOMATO KOLAR` | Latest official price with its date (labelled when not today) |
| `CHECK TOMATO KOLAR 8` | How the offer compares with the modal price |
| `HELP` | Command list |
| `STOP` / `START` | Unsubscribe / resubscribe |

Crop and market names accept English, Kannada, Hindi and AGMARKNET spellings
(`ಟೊಮೇಟೊ`, `tamatar`, `Cucumbar(Kheera)`). Replies use the farmer's language,
or the script of the message. Inbound commands are rate-limited per number; STOP
is always honoured. Each provider message ID is processed once.
