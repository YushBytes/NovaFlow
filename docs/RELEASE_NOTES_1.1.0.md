# NovaFlow v1.1.0

NovaFlow checks video adverts against a brand's own rules with AI models that run
on your computer, applies a correction a person approved, and analyses the new
video again.

> **There is no public live AI hosting yet.** The public page is an interactive
> replay of saved real results. Running the models on your own clip works on your
> own computer. [Hosting options and costs](operations/HOSTING_COMPARISON.md).

**Try it:** [interactive replay](https://yushbytes.github.io/NovaFlow/try.html) ·
[project page](https://yushbytes.github.io/NovaFlow/)

**Run the real models on your own clip**, without an account:

```powershell
python scripts/demo_session.py local --guest   # then http://localhost:8080/demo
```

It needs Docker, Python and [Ollama](https://ollama.com) with `qwen3.5:4b`.

## What is new

- **Local live demo:** a private workspace with 3 analyses and 3 corrections,
  erased after two hours or on request.
- **Fairer limits:** 3 workspaces a day per client, a time limit for each
  analysis, and a switch that ends and erases every guest.
- **About 10% faster first analysis** on the same laptop and clip
  ([measurements](quality/CAPACITY.md#faster-analysis-measured-2026-12-31)).
- **A harder evaluation set**, frozen before its first run.
- **Fixed:** a script renamed `.mp4` could make FFmpeg open another file (D-018),
  and the demo command failed on a computer without the backend's packages.

All changes: [changelog](../CHANGELOG.md).

## Measured with the real models (2026-12-31)

| Check | Result |
| :-- | :-- |
| 27 unseen synthetic clips, 21 violations | 20 found, 1 missed, 3 false alarms: precision 0.87 (95% interval 0.68-0.95), recall 0.95 (0.77-0.99), F1 0.91 |
| 10 adverts used during development, 12 violations | 12 found, 0 false alarms, as in v1.0.0 |
| Verdicts after a correction, this release | 7 of 7 right |
| Local live demo, start to erasure | 0 failures. 12 s advert: analysed in 97 s, corrected and checked again in 97 s; everything erased 12 minutes after leaving, stored file versions included |

All three false alarms are look-alikes: a similar name, logo and claim. The miss is
a wordless logo shown for half a second.
[Method and every miss](quality/PRODUCT_QUALITY_REPORT.md).

Automated tests check the software with a scripted model and are not AI accuracy:
2,344 different tests run on every push.

## Known limitations

- **No public live AI demo.** Nothing has been deployed to a cloud, and Amazon Nova,
  Amazon S3 and the AWS templates have never been run live.
- It assists a reviewer; it certifies nothing.
- Look-alike products, logos and wording can be reported.
- A logo without readable text that shows for under a second can be missed.
- Slow on a laptop, one video at a time. English speech only.
- Corrections conceal with hard edges; they do not repaint.
- Someone with several networks can still use up a day's demo places.
- One open advisory, Pillow CVE-2026-137940: no fix is published and the affected
  part is not used ([assessment](security/DEPENDENCY_SECURITY.md)).

Everything else in the [v1.0.0 notes](RELEASE_NOTES.md#known-limitations) still holds.

## Upgrade and roll back

- Nothing to migrate. Rebuild: `docker compose up --build -d`.
- Rate-limit counters start again once, because their keys changed.
- Guest access stays off unless `GUEST_ACCESS=true`.
- To go back, check out `v1.0.0` and rebuild. End guest sessions first:
  `python scripts/demo_session.py stop --wipe` removes only the demo's data.
