# Plan: keeping a sample folder in step between the laptop and the Push

Agreed with the owner on 2026-12-21. Not built yet.

## Why

The library will grow to hundreds of samples. Dragging them to the Push by hand means guessing what changed
since last time. A sync tool does that comparison instead.

## What goes where

- **Samples: laptop → Push only.** The laptop is the master. Digging happens there (sample-pusher decision
  0005), and it has git and backups. A file deleted on the laptop is deleted on the Push.
- **`.asd` files: both ways, the newer one wins.** An `.asd` is Live's analysis of one sample (waveform, and the
  clip settings saved with the **Save** button in the clip's Sample box, warp markers among them). If the same
  `.asd` changed on both sides since the last sync, keep both and tell the owner; never guess. An `.asd` the
  Push made itself is never deleted because the laptop lacks it.
- **Recordings: Push → laptop, on request ("fetch").** Live puts them in the Set's project folder
  (`Samples/Recorded`), not in the library. They come back into a folder of their own, never mixed into the
  library. Moving one into the library is the owner's choice.

## How

- The Push lists a folder with each file's size and arrival time (`docs/notes.md`). Compare that with the
  laptop folder and with a small record, kept on the laptop, of what the last sync sent.
- New or changed file: upload it. The Push never overwrites, so delete the old file first.
- Only folders inside the User Library, as `replace` and `remove` already enforce.

## When

1. Laptop → Push (samples and their `.asd`): when the Sample Pusher device first needs real samples on the Push,
   around the Visual browser tests.
2. `.asd` back and recordings: when they are actually used.

## Still to check on the Push

- Does the standalone offer the Sample box's **Save**, so the Push can change an `.asd` at all?
- Where exactly the standalone puts recordings, and what an `.asd` written there looks like.
