# WhatsApp Business Cloud API Setup

PDFMate AI uses Meta's official WhatsApp Business Cloud API. You need a
Meta developer account and a WhatsApp Business phone number. A normal
personal WhatsApp account cannot be used as the bot number.

## 1. Create the Meta app

1. Open [Meta for Developers](https://developers.facebook.com/).
2. Create an app and add the **WhatsApp** product.
3. Open **WhatsApp → API Setup**.
4. Copy the temporary access token for testing.
5. Copy the **Phone number ID**.

For production, create a permanent system-user token in Meta Business
Settings with WhatsApp messaging permissions. Never share the token.

## 2. Configure PDFMate environment variables

```env
WHATSAPP_TOKEN=your-meta-access-token
WHATSAPP_PHONE_NUMBER_ID=your-phone-number-id
WHATSAPP_VERIFY_TOKEN=create-a-long-random-secret
WHATSAPP_APP_SECRET=your-meta-app-secret
WHATSAPP_API_VERSION=v21.0
```

Restart PDFMate after changing environment variables.

## 3. Deploy PDFMate with HTTPS

WhatsApp webhooks require a public HTTPS URL. Deploy the project first
using the instructions in [DEPLOYMENT.md](DEPLOYMENT.md), or use a secure
tunnel during local development.

Your webhook URL will be:

```text
https://your-domain.example/webhooks/whatsapp
```

## 4. Configure the webhook in Meta

1. In the Meta app, open **WhatsApp → Configuration**.
2. Set the callback URL to your `/webhooks/whatsapp` URL.
3. Enter the same value as `WHATSAPP_VERIFY_TOKEN`.
4. Verify and save.
5. Subscribe to the **messages** webhook field.

## 5. Test the complete flow

1. Add your personal number as a test recipient in Meta API Setup.
2. Send `help` to the WhatsApp test number.
3. Send a PDF document.
4. Reply: `Summarize this PDF`
5. PDFMate should send back a new summary PDF.
6. Try: `Remove page 2`, `Compress this PDF`, or
   `Replace "Old Name" with "New Name"`.

## Production checklist

- Use a permanent access token, not the temporary test token.
- Set `WHATSAPP_APP_SECRET` so webhook signatures are verified.
- Set a strong `DASHBOARD_API_KEY`.
- Use HTTPS only.
- Add a privacy policy and data-retention policy.
- Tell users not to send passwords or highly sensitive documents unless
  your deployment and legal setup are ready for that use.
- Monitor failed jobs in the dashboard.
- Move file storage to encrypted object storage and the database to
  PostgreSQL before scaling to many users.
