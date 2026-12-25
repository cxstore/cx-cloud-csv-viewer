# CX Cloud CSV Viewer

A password-protected aggregate-only CSV analyzer. It does **not** expose records or provide person-level search.

## Deploy on Render
1. Create a private GitHub repository and upload these files.
2. In Render, choose **New + → Blueprint**, select the repository, and deploy `render.yaml`.
3. In Render → Environment, copy the generated `ADMIN_PASSWORD` into a password manager. Do not share it.
4. The included Render disk is 10 GB; the upload limit defaults to 5 GB. Increase disk and `MAX_UPLOAD_GB` only if your plan supports it and you have a lawful need.
5. Open the Render service URL.

## Important source limitation
A public Telegram channel post URL is not a direct file URL. This starter app does not log in to Telegram, scrape channel files, or ask for Telegram account credentials. Telegram-side server import needs a separately configured and authorized MTProto integration. Do not paste Telegram login codes, session strings, bot tokens, or API secrets into chat.

## Privacy and operational notes
- Only process files you own or are authorized to analyze.
- The browser receives aggregate row/column counts, missing-value counts, and limited numeric summaries. No CSV rows are returned.
- Columns whose names resemble personal identifiers are excluded from summaries.
- Uploaded temporary CSV files are deleted after processing, including on handled errors.
- Render's ephemeral filesystem is not suitable for large files; the Blueprint mounts a persistent disk for temporary processing. The disk is billed separately.
- For 1–2 GB CSVs, allow sufficient memory, disk, and request timeout. Free hosting may sleep, run out of memory/disk, or time out.
- This is a starter implementation, not a compliance certification. Review the source and hosting controls before using sensitive data.
