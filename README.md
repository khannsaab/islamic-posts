# Islamic posts

Makes two source-checked Instagram posts a day (1080 x 1350, Arabic + Urdu + English) and sends it to you as a GitHub issue with the image, the caption and the source link. You look at it and post it yourself.

## Set up (once)
1. Make a new GitHub repo and push these files to the `main` branch.
2. Settings > Actions > General > Workflow permissions: choose **Read and write**.
3. Actions > Daily post > **Run workflow** to try it. After that it runs every day at about 4:17 am and 4:17 pm Pakistan time.

No API keys and no paid services. The book photo is the slow one, a few minutes a run. A public repo has free Actions minutes; a private one uses your monthly free minutes.

## Make a reel
1. Put a video in the `videos` folder (under 100 MB; clouds, sea, rain and slow shots loop best).
2. Actions > **Make a reel** > Run workflow. Give the file name, the ayahs (like `94:1-8`) and pick a reciter: Yasser Al-Dosari, Alafasy, Al-Minshawi, Abdul Basit or Al-Husary.
3. You get an issue with the download link and the caption.

The video plays forward and backward until the recitation ends. If a shot has people walking, put its number in "forward" (first shot = 1). Audio comes one file per ayah from Quran Foundation's host and is deleted after the render. Their terms ask for credit, so the caption includes it. Watch each reel once with sound before you post it.

## It does not run out
`content/queue.json` holds the hand-written posts. When they are finished, the workflow picks from `content/auto.json` by itself: about 720 ayahs chosen for standing on their own, sorted by topic, with the caption written from that topic's lines. Every ayah there goes through the same source check, and none comes back until the whole pool is used. Every 10th post is a hadith.
`python scripts/test_year.py` plays the next 365 days and shows what would repeat.

## Change things
- **Page name on the red posts:** `config.json`
- **Add a post:** `content/queue.json`. Fridays use the `friday` list.
  - Full ayah: `{"type":"ayah","ref":"2:152","style":"book","caption":"..."}`. Styles: `book`, `worn`, `red` (`red` also needs a `title`).
  - Part of an ayah: add `words` (first and last word position, counting from 0) and copy the matching `ur` and `en` parts from the translations. The checker cannot tell if the Arabic part and the translation part cover the same words, so read those yourself.
  - Hadith: `ref` is `bukhari:13`, with `ar`, `ur`, `en` copied from the source.
- `topic` and `tags` (2 tags) build the caption. Every caption gets exactly 5 hashtags, the most Instagram allows.
- **Check everything:** `python scripts/make.py --check`

**Long ayahs** (like 2:284) are shown in parts that change with the recitation. The cuts are saved in `data/long_ayahs.json`; `python scripts/test_long.py` proves that no word is lost. The best-known ones were checked by hand, the rest were cut by matching the words of the three languages, so watch those once.

## What the source check does
- **Ayah:** letters and harakat must be the same in two Arabic datasets. Urdu is Fateh Muhammad Jalandhari, English is Abdullah Yusuf Ali.
- **Hadith:** the Arabic must be under that number in one dataset and found again in a second. Urdu and English must match the published translation.
- Only Sahih al-Bukhari for now. The dataset numbers Sahih Muslim differently from Sunnah.com, so it is switched off.
- If anything differs, no image is made and you get an issue saying so.
- It checks the wording. It does not check captions or explain meaning, so keep the last look human.

## Sources
quran-json, fawazahmed0/quran-api, fawazahmed0/hadith-api, AhmedBaset/hadith-json. Fonts: Amiri Quran, Noto Nastaliq Urdu, EB Garamond (all SIL Open Font License).
- Word timings of four reciters: quran-align by Colin Fair, CC BY 4.0 (https://github.com/cpfair/quran-align), changed: only the times where long ayahs are cut are kept.
- A few joined or doubled lines in the published translation files are corrected in `scripts/verify.py` (see `CUT`).
