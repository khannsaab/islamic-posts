# Islamic posts

Makes one source-checked Instagram post a day (1080 x 1350, Arabic + Urdu + English) and sends it to you as a GitHub issue with the image, the caption and the source link. You look at it and post it yourself.

## Set up (once)
1. Make a new GitHub repo and push these files to the `main` branch.
2. Settings > Actions > General > Workflow permissions: choose **Read and write**.
3. Actions > Daily post > **Run workflow** to try it. After that it runs every day at about 4:17 am Pakistan time.

No API keys and no paid services. The book photo is the slow one, a few minutes a run. A public repo has free Actions minutes; a private one uses your monthly free minutes.

## Change things
- **Page name on the red posts:** `config.json`
- **Add a post:** `content/queue.json`. Fridays use the `friday` list.
  - Full ayah: `{"type":"ayah","ref":"2:152","style":"book","caption":"..."}`. Styles: `book`, `worn`, `red` (`red` also needs a `title`).
  - Part of an ayah: add `words` (first and last word position, counting from 0) and copy the matching `ur` and `en` parts from the translations. The checker cannot tell if the Arabic part and the translation part cover the same words, so read those yourself.
  - Hadith: `ref` is `bukhari:13` or `muslim:...`, with `ar`, `ur`, `en` copied from the source.
- **Check everything:** `python scripts/make.py --check`

## What the source check does
- **Ayah:** letters and harakat must be the same in two Arabic datasets. Urdu is Fateh Muhammad Jalandhari, English is Abdullah Yusuf Ali.
- **Hadith:** the Arabic must be under that number in one dataset and found again in a second. Urdu and English must match the published translation.
- If anything differs, no image is made and you get an issue saying so.
- It checks the wording. It does not check captions or explain meaning, so keep the last look human.

## Sources
quran-json, fawazahmed0/quran-api, fawazahmed0/hadith-api, AhmedBaset/hadith-json. Fonts: Amiri Quran, Noto Nastaliq Urdu, EB Garamond (all SIL Open Font License).
