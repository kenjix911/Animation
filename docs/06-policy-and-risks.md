# Policy and risks

Things that can cost the channel money or get videos taken down. Check the current
official pages before launch; these rules change.

## YouTube monetization: "inauthentic" / generic content
In July 2026 YouTube clarified that three kinds of content can't be monetized:
generic or repetitive content, unsatisfying or off-putting content, and AI personas on
sensitive topics. Templated storylines and mass-produced-looking AI videos are named
examples. Using AI is allowed; mass-producing near-identical videos is not.
Reviewers judge the channel as a whole.

What the software does about it: variety guard (stage 03), human approval for every
upload, presets that change story shape and look, and a growing asset vocabulary.
Sources: [TechCrunch](https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/),
[Tubefilter](https://www.tubefilter.com/2026/07/13/youtube-inauthentic-content-monetization-policy-update/).

## AI disclosure
Set `status.containsSyntheticMedia` on upload where YouTube's disclosure rules call for it
(the field exists on `videos.insert`). Check YouTube's current guidance on what counts.

## Made for kids (the biggest decision for this channel)
Animated characters, games popular with kids, kid characters and child-friendly language are
all factors YouTube and the FTC use to decide content is "made for kids"
([YouTube](https://support.google.com/youtube/answer/9528076),
[FTC](https://www.ftc.gov/business-guidance/blog/2019/11/youtube-channel-owners-your-content-directed-children)).
This channel will likely meet several of them.

- **If marked made for kids:** comments, personalized ads, end screens, notifications and
  saving to playlists are off ([YouTube](https://support.google.com/youtube/answer/9632097?hl=en)).
  Revenue per view drops and the comment-prompt strategy doesn't work on YouTube.
- **If child-directed but not marked:** the FTC says channel owners can be liable under COPPA,
  with civil penalties per violation (the FTC cited up to $42,530 in 2019). YouTube can also
  override the setting.
- Set `made_for_kids` honestly in `config/channel.json`. Aiming at 10-13 with tween/teen
  tone, rather than young kids, is a reasonable position, but it's a legal question: check
  with someone qualified. I'm not a lawyer.

## Child safety policy (scary content)
YouTube removes content that targets young minors and families but contains violence,
"use of adult horror characters," "other inappropriate themes intended to shock young
audiences," or "simulating parental abuse or abandonment"
([YouTube](https://support.google.com/youtube/answer/2801999)). The safety gate in
`config/scoring.json` enforces this at the idea stage.

## Quality principles for kids' content
YouTube downranks and can demonetize kids' content that's "hard to follow" (often
mass-produced), "sensational or misleading," or makes "strange use of children's
characters," and promotes original stories, imagination, kindness and curiosity
([YouTube](https://support.google.com/youtube/answer/10774223?hl=en)).

## TikTok
TikTok's minimum age is 13; it removes about 6 million underage accounts a month and filters
content unsuitable for teens ([TikTok](https://newsroom.tiktok.com/updates-to-how-we-enforce-age-appropriate-experiences?lang=en-GB)).
Its Content Posting API keeps posts from unaudited apps private until the app passes an
audit ([TikTok](https://developers.tiktok.com/doc/content-posting-api-get-started)).
Plan to upload to TikTok by hand at first.

## Copyright and trademarks
- Music/SFX: licensed or original only. Two reference videos used commercial or meme audio;
  don't copy that.
- Owner decision (2026-11-28): avatars use Roblox starter rigs and Roblox catalog faces
  (`assets/rigs/`, `assets/faces/roblox/`). These are Roblox's artwork, not licensed to us;
  many animation channels use them, but Roblox could object or a video could be claimed.
  Revisit before the channel earns real money. Still no Roblox logos; read Roblox's Name and
  Logo Guidelines before using "Roblox" in titles, thumbnails or the channel name.
- Don't reuse other creators' characters, maps, scripts or skill files. Learn from style only.

## YouTube API limits
The `videos.insert` docs page lists uploads in their own quota bucket with a daily cap,
and notes on privacy status for unverified API projects. Read the current
[videos.insert page](https://developers.google.com/youtube/v3/docs/videos/insert) and
quota page before building stage 09, and plan for an API audit if uploads are restricted.

## Facts accuracy
LLMs invent facts confidently. The facts preset requires a source URL per fact and a
human check on the review page.

## Third-party skills and code
Read any downloaded skill or script before running it, or have an AI review every file.
