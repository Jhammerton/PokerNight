# Photo-assisted completed-hand entry

On your phone, open the [local Wi-Fi address](live.md#connect-phones) in Safari or Chrome. Choose **Hand analysis → Enter a hand → Read cards from photo → Take photo**. Aim the rear camera straight down at the cards and accept the shot. Tap **Retake photo** to try again. Some browsers show a menu first. Choose the camera option. The phone processes the shot directly.

Open **Hand analysis → Enter a hand → Read cards from photo**. Use **Try sample photo** for a two-card example. Its ground truth, left to right, is J♥ and 7♣. Review each numbered label, correct it if needed, select the destination seat and confirm. The same workflow accepts three to five board cards in deal order. Add missing cards, remove false detections or move cards earlier before confirming. Closing the dialog discards the draft.

For a phone photo, arrange upright, separated white cards in one row on a dark surface. The browser decodes JPEG, PNG or WebP locally. It scales the longest edge to at most 1,200 pixels, finds bright connected regions, estimates each face's orientation and compares normalized corner glyphs against rank and suit templates. Only confirmed card codes enter the hand form. Saving the completed review uses the existing review API. The importer stores no raw images.

## Reproduce the baseline

From the repository root, use Python 3.11 and Node 24.

```sh
python -m pip install -r experiments/requirements.txt
python -m experiments.vision_data
node experiments/vision_benchmark.mjs
```

The generator writes synthetic scenes and annotations to `runs/vision`, plus the reference templates and sample image used by the app. The benchmark runs the browser's recognizer and writes calibration values and [per-card results](../experiments/vision-results.json). Reference, calibration and test sets use distinct font styles as deck proxies. Each seeded capture session belongs to one split. Confidence estimates pool calibration predictions by similarity score with add-one smoothing.

| Synthetic test condition | Correct / visible cards | Label precision | Card recall | Entire row correct |
| --- | ---: | ---: | ---: | ---: |
| Clear | 114 / 149 | 77.6% | 76.5% | 22 / 48 |
| Glare | 43 / 154 | 32.6% | 27.9% | 3 / 48 |
| Occlusion | 41 / 170 | 53.9% | 24.1% | 0 / 48 |
| Overall | 198 / 473 | 55.8% | 41.9% | 25 / 144 |

Precision counts correct labels among the 355 nonempty predictions. Recall includes missed and unlabeled cards. A correct label requires a bounding box containing the annotated center and the correct rank and suit. Each annotation can match once. Expected calibration error across emitted labels was 0.034. The test covers three held-out synthetic deck styles. Performance on photographs of physical decks is unmeasured. A follow-up evaluation needs consented phone photos grouped by physical deck and capture session.
